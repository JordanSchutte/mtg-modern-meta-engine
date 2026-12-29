"""Forecast next weekend's paper field and position each archetype against it.

Two weekly series of archetype shares feed the forecast:

* **paper** — Melee Swiss decklists (published, usable, classified), by the
  Monday of the event's week;
* **mtgo** — MTGO Challenge / League / Prelim lists, by the Monday of the
  publish week. Online players move first, so this is the leading signal. It
  comes in two flavours: every list counting 1 (``lists``), and lists counting
  by finish (``results``: challenge top 8 = 3, 9-16 = 2, other challenge lists
  1, a league 5-0 = 0.5). The second encodes "people copy the list that keeps
  top-8ing challenges, not a random 5-0" — a deck that top-8s three
  challenges in a fortnight weighs nine lists.

Candidate models for the share vector of week T, using weeks < T only:

* ``paper_last``      last paper week (the naive baseline)
* ``paper_ewma(h)``   exponentially weighted paper counts, half-life h weeks
                      (paper memory is long: players test what won the last RC)
* ``mtgo_recent(k)``  MTGO lists from the last k weeks
* ``mtgo_results(k)`` the same, each list weighted by its finish
* ``blend(a,h,k)``    a * paper_ewma(h) + (1-a) * mtgo_recent(k)
* ``blend_r(a,h,k)``  a * paper_ewma(h) + (1-a) * mtgo_results(k)
* ``momentum(h,b)``   paper_ewma(h) nudged by b * (MTGO last week - MTGO weeks 2-4)

``backtest`` scores every candidate on every past week with enough paper
lists (multinomial log-loss per list, plus total-variation distance), and the
best mean log-loss picks the model. ``position`` then weights the current
period's shrunk matchup win rates by the forecast field: an archetype's
expected match win rate against the field it will actually meet, and
``saturation`` the share of that field at which the edge would be gone if
every extra player on the deck were matched by one switching to a deck that
beats it (``saturation_share``; None = still favored at every share).

**Period-aware** (issue #53): a B&R announcement starts a new rules period
(``config/archetypes/modern-<start>.yml``) and is a clean slate for the field
— a banned deck's paper lists must not keep forecasting it. So the *field
forecast* sees only the weeks whose Monday is on or after the current
period's start (``current_period``: the newest rules file dated on or before
today, the classifier's own rule; the paper-derived period is a fallback for
when no rules folder exists). Until paper events of the new period publish,
that is the MTGO field; as paper returns it blends back in under whatever
model the backtest picked. The *backtest* keeps all history: it chooses how to
blend (how much paper memory, how fresh the MTGO signal), a property of player
behaviour rather than of which decks exist, and it has few scored weeks as it
is.

Tables (``gold/melee/forecast/``)
--------------------------
backtest           one row per (model, week): lists, log_loss, tvd
field_forecast     archetype, share (chosen model), paper_recent, mtgo_recent
position_forecast  archetype, expected_wr, matchup_coverage, current share/position,
                   saturation_share
field_forecast/<target_week>.parquet
                   dated copy of field_forecast (+ generated_at), one per target
                   week, overwritten within it — the forecast record
"""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

from mtgmeta.archetypes.rules import UNCLASSIFIED, rules_for_date
from mtgmeta.gold.matrix import _period as period_of_rules_file
from mtgmeta.gold.matrix import gold_root
from mtgmeta.silver.melee import silver_root as melee_root
from mtgmeta.silver.mtgo import silver_root as mtgo_root

MIN_PAPER_LISTS = 150   # a week needs this many paper lists to score a forecast
MIN_HISTORY_WEEKS = 3
EPS = 0.002             # smoothing so an unseen archetype is not an infinite loss
HISTORY_DIR = "field_forecast"   # gold/melee/forecast/field_forecast/<target_week>.parquet
SCORES_FILE = "forecast_scores.parquet"   # each recorded forecast scored against its paper week
RULES_DIR = Path("config/archetypes")     # the rules folder, as the classifier finds it

Series = dict[date, Counter]   # week Monday -> archetype -> lists (or weight)
RESULT_WEIGHTS = {"top8": 3.0, "top16": 2.0, "tournament": 1.0, "league": 0.5}


@dataclass
class MtgoSeries:
    lists: Series        # every published list counts 1
    results: Series      # each list counts RESULT_WEIGHTS[finish]


def _lists(mtgo) -> Series:
    return mtgo.lists if isinstance(mtgo, MtgoSeries) else mtgo


def _results(mtgo) -> Series:
    return mtgo.results if isinstance(mtgo, MtgoSeries) else mtgo


def result_weight(event_type: str | None, rank: int | None) -> float:
    if event_type == "LEAGUE":
        return RESULT_WEIGHTS["league"]
    if rank is not None and rank <= 8:
        return RESULT_WEIGHTS["top8"]
    if rank is not None and rank <= 16:
        return RESULT_WEIGHTS["top16"]
    return RESULT_WEIGHTS["tournament"]


def week_of(day: date) -> date:
    return day - timedelta(days=day.weekday())


def forecast_root(data_root: Path) -> Path:
    return gold_root(data_root) / "forecast"


# -- inputs ------------------------------------------------------------------

def load_series(data_root: Path) -> tuple[Series, MtgoSeries, str | None]:
    """(paper, mtgo, newest rules period any paper list was classified under).

    Unclassified lists are dropped. The period here is the *paper-derived* one;
    ``run`` prefers ``current_period`` (the rules folder) and uses this only as
    its fallback, because paper can be months behind a B&R.
    """
    con = duckdb.connect()
    paper: Series = defaultdict(Counter)
    mroot = melee_root(data_root)
    period = None
    if (mroot / "decklist_archetypes.parquet").exists():
        rows = con.execute(f"""
            select substr(e.start, 1, 10), a.archetype, a.rules_file
            from '{(mroot / "decklist_archetypes.parquet").as_posix()}' a
            join '{(mroot / "decklists.parquet").as_posix()}' d using (decklist_id)
            join '{(mroot / "events.parquet").as_posix()}' e
              on e.tournament_id = d.first_tournament_id
            where d.usable and d.format = 'Modern'
        """).fetchall()
        for day, arch, rules in rows:
            if arch == UNCLASSIFIED or not day:
                continue
            paper[week_of(date.fromisoformat(day))][arch] += 1
            period = max(period or "", rules)
    lists: Series = defaultdict(Counter)
    results: Series = defaultdict(Counter)
    oroot = mtgo_root(data_root)
    if (oroot / "decklist_archetypes.parquet").exists():
        rows = con.execute(f"""
            select d.day, a.archetype, e.type, d.rank
            from '{(oroot / "decklist_archetypes.parquet").as_posix()}' a
            join '{(oroot / "decklists.parquet").as_posix()}' d using (decklist_id)
            left join '{(oroot / "events.parquet").as_posix()}' e using (site_name)
            where d.usable
        """).fetchall()
        for day, arch, etype, rank in rows:
            if arch != UNCLASSIFIED and day:
                wk = week_of(date.fromisoformat(day))
                lists[wk][arch] += 1
                results[wk][arch] += result_weight(etype, rank)
    con.close()
    return dict(paper), MtgoSeries(dict(lists), dict(results)), \
        period_of_rules_file(period) if period else None


# -- the current rules period ------------------------------------------------

def current_period(config_dir: Path | None, today: date,
                   fallback: str | None = None) -> str | None:
    """The rules period in force on ``today`` (``"2026-11-30"``): the newest rules
    file in ``config_dir`` dated on or before today, which is exactly how the
    classifier picks a file for an event (``rules_for_date``). A file dated in the
    future is not the current period. ``fallback`` (the paper-derived period from
    ``load_series``) is returned only when there is no rules folder to read, or no
    file in it is dated on or before today.
    """
    if config_dir is not None and config_dir.is_dir():
        path = rules_for_date(config_dir, today.isoformat())
        if path is not None:
            return period_of_rules_file(path.name)
    return fallback


def period_start(period: str | None) -> date | None:
    """``"2026-11-30"`` -> that date; None for no period or a name that is not a date."""
    if not period:
        return None
    try:
        return date.fromisoformat(period)
    except ValueError:
        return None


def _since(series: Series, start: date) -> Series:
    return {wk: c for wk, c in series.items() if wk >= start}


def period_series(paper: Series, mtgo, start: date | None) -> tuple[Series, MtgoSeries | Series]:
    """The forecast's inputs: only weeks whose Monday is on or after ``start``.

    Week granularity — a week that straddles the start counts as new-period if its
    Monday is on or after the start date. ``start`` None means no filter.
    """
    if start is None:
        return paper, mtgo
    if isinstance(mtgo, MtgoSeries):
        return _since(paper, start), MtgoSeries(_since(mtgo.lists, start),
                                                 _since(mtgo.results, start))
    return _since(paper, start), _since(mtgo, start)


# -- models ------------------------------------------------------------------

def _norm(c: Counter) -> dict[str, float]:
    tot = sum(c.values())
    return {a: n / tot for a, n in c.items()} if tot else {}


def _weighted(series: Series, before: date, weights) -> Counter:
    """Sum counts of weeks < before, each week scaled by weights(weeks_ago)."""
    out: Counter = Counter()
    for wk, c in series.items():
        if wk >= before:
            continue
        ago = (before - wk).days // 7     # 1 = the week just before
        w = weights(ago)
        if w:
            for a, n in c.items():
                out[a] += n * w
    return out


def paper_last(paper: Series, mtgo, t: date) -> dict[str, float]:
    prev = [wk for wk in paper if wk < t]
    return _norm(paper[max(prev)]) if prev else {}


def paper_ewma(h: float):
    def model(paper: Series, mtgo, t: date) -> dict[str, float]:
        return _norm(_weighted(paper, t, lambda ago: 0.5 ** ((ago - 1) / h)))
    model.__name__ = f"paper_ewma({h:g})"
    return model


def mtgo_recent(k: int):
    def model(paper: Series, mtgo, t: date) -> dict[str, float]:
        return _norm(_weighted(_lists(mtgo), t, lambda ago: 1.0 if ago <= k else 0.0))
    model.__name__ = f"mtgo_recent({k})"
    return model


def mtgo_results(k: int):
    def model(paper: Series, mtgo, t: date) -> dict[str, float]:
        return _norm(_weighted(_results(mtgo), t, lambda ago: 1.0 if ago <= k else 0.0))
    model.__name__ = f"mtgo_results({k})"
    return model


def _blend(a: float, pm, mm, name: str):
    def model(paper: Series, mtgo, t: date) -> dict[str, float]:
        p, m = pm(paper, mtgo, t), mm(paper, mtgo, t)
        if not m:
            return p
        if not p:
            return m
        return {x: a * p.get(x, 0) + (1 - a) * m.get(x, 0) for x in set(p) | set(m)}
    model.__name__ = name
    return model


def blend(a: float, h: float, k: int):
    return _blend(a, paper_ewma(h), mtgo_recent(k), f"blend({a:g},{h:g},{k})")


def blend_r(a: float, h: float, k: int):
    return _blend(a, paper_ewma(h), mtgo_results(k), f"blend_r({a:g},{h:g},{k})")


def momentum(h: float, b: float):
    pm = paper_ewma(h)

    def model(paper: Series, mtgo, t: date) -> dict[str, float]:
        p = pm(paper, mtgo, t)
        ml = _lists(mtgo)
        last = _norm(_weighted(ml, t, lambda ago: 1.0 if ago == 1 else 0.0))
        prior = _norm(_weighted(ml, t, lambda ago: 1.0 if 2 <= ago <= 4 else 0.0))
        if not p or not last or not prior:
            return p
        out = {x: max(0.0, p.get(x, 0) + b * (last.get(x, 0) - prior.get(x, 0)))
               for x in set(p) | set(last) | set(prior)}
        tot = sum(out.values())
        return {x: v / tot for x, v in out.items()} if tot else p
    model.__name__ = f"momentum({h:g},{b:g})"
    return model


def candidates() -> list:
    out = [paper_last, paper_ewma(1), paper_ewma(2), paper_ewma(4),
           mtgo_recent(1), mtgo_recent(2), mtgo_recent(3),
           mtgo_results(1), mtgo_results(2), mtgo_results(3)]
    for a in (0.3, 0.5, 0.7):
        for h in (1, 2, 4):
            for k in (1, 2):
                out.append(blend(a, h, k))
                out.append(blend_r(a, h, k))
    for h in (1, 2):
        for b in (0.5, 1.0):
            out.append(momentum(h, b))
    return out


# -- scoring -----------------------------------------------------------------

def score(pred: dict[str, float], actual: Counter) -> tuple[float, float]:
    """(mean log-loss per list, total variation distance) of pred against actual."""
    n = sum(actual.values())
    names = set(pred) | set(actual)
    smooth = {a: (pred.get(a, 0) + EPS) for a in names}
    z = sum(smooth.values())
    ll = -sum(c * math.log(smooth[a] / z) for a, c in actual.items()) / n
    act = {a: c / n for a, c in actual.items()}
    tvd = 0.5 * sum(abs(pred.get(a, 0) - act.get(a, 0)) for a in names)
    return ll, tvd


@dataclass
class Backtest:
    rows: list[dict]
    means: dict[str, dict]      # model -> {weeks, log_loss, tvd}
    best: str | None


def backtest(paper: Series, mtgo, models=None,
             min_lists: int = MIN_PAPER_LISTS) -> Backtest:
    """Score every candidate on every past paper week with at least ``min_lists``.

    Runs on the *full* history, across rules periods: the backtest chooses how to
    blend (paper half-life, MTGO window), which is about how players behave, not
    about which decks exist, and scored weeks are scarce. Only the forecast's
    inputs are restricted to the current period (``period_series``).
    """
    models = models or candidates()
    weeks = sorted(paper)
    rows = []
    for i, t in enumerate(weeks):
        if i < MIN_HISTORY_WEEKS or sum(paper[t].values()) < min_lists:
            continue
        for m in models:
            pred = m(paper, mtgo, t)
            if not pred:
                continue
            ll, tvd = score(pred, paper[t])
            rows.append({"model": m.__name__, "week": t.isoformat(),
                         "lists": sum(paper[t].values()), "log_loss": ll, "tvd": tvd})
    by: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        by[r["model"]].append(r)
    n_weeks = max((len(v) for v in by.values()), default=0)
    means = {m: {"weeks": len(v),
                 "log_loss": sum(r["log_loss"] for r in v) / len(v),
                 "tvd": sum(r["tvd"] for r in v) / len(v)}
             for m, v in by.items() if len(v) == n_weeks}   # compare on the same weeks
    best = min(means, key=lambda m: means[m]["log_loss"]) if means else None
    return Backtest(rows, means, best)


# -- the forecast ------------------------------------------------------------

def next_target_week(today: date) -> date:
    """Monday of the week holding the next Saturday (this week's if it is still ahead)."""
    sat = today + timedelta(days=(5 - today.weekday()) % 7)
    return week_of(sat)


DEFAULT_MODEL = "paper_ewma(2)"     # no backtest winner yet
FALLBACK_MODEL = "mtgo_recent(2)"   # ... and no paper lists in the period either


def _model(name: str):
    return next(m for m in candidates() if m.__name__ == name)


def choose_model(bt: Backtest, paper: Series):
    """The backtest's winner; without one, ``paper_ewma(2)``, or ``mtgo_recent(2)`` when
    the period has no paper lists (``paper_ewma`` of nothing is an empty field)."""
    if bt.best:
        return _model(bt.best)
    return _model(DEFAULT_MODEL if paper else FALLBACK_MODEL)


def forecast_field(paper: Series, mtgo, bt: Backtest, t: date,
                   start: date | None = None) -> list[dict]:
    """The field for week ``t`` from the current period's lists only.

    ``paper``/``mtgo`` are the full series; weeks before ``start`` (the period's
    first Monday) are dropped before the model sees them. A field is produced
    whenever either source has lists in the period. A paper-only winner
    (``paper_last``, ``paper_ewma``, ``momentum``) has nothing to say while the
    period's paper is empty, so if the chosen model yields no field while MTGO
    has lists the MTGO field (``mtgo_recent(2)``) stands in; the rows' ``model``
    column names what was used.
    """
    paper, mtgo = period_series(paper, mtgo, start)
    if not paper and not _lists(mtgo):
        return []
    field = field_forecast(paper, mtgo, choose_model(bt, paper), t)
    if not field and _lists(mtgo):
        field = field_forecast(paper, mtgo, _model(FALLBACK_MODEL), t)
    return field


def field_forecast(paper: Series, mtgo, model, t: date) -> list[dict]:
    pred = model(paper, mtgo, t)
    def two(ago: int) -> float:
        return 1.0 if ago <= 2 else 0.0
    recent_p = _norm(_weighted(paper, t, two))
    recent_m = _norm(_weighted(_lists(mtgo), t, two))
    recent_r = _norm(_weighted(_results(mtgo), t, two))
    return sorted([{"archetype": a, "share": pred[a], "paper_recent": recent_p.get(a, 0.0),
                    "mtgo_recent": recent_m.get(a, 0.0),
                    "mtgo_results_recent": recent_r.get(a, 0.0), "model": model.__name__,
                    "target_week": t.isoformat()} for a in pred],
                  key=lambda r: -r["share"])


def position(data_root: Path, field: list[dict], period: str | None) -> list[dict]:
    """Expected match win rate against the forecast field, from the shrunk matrix."""
    path = gold_root(data_root) / "matchups.parquet"
    if not path.exists() or not field:
        return []
    con = duckdb.connect()
    rows = con.execute(f"""
        select archetype, opponent, win_rate_shrunk, matches from '{path.as_posix()}'
        {"where period = ?" if period else ""}
    """, [period] if period else []).fetchall()
    summ_path = gold_root(data_root) / "archetype_summary.parquet"
    summary = {}
    if summ_path.exists():
        summary = {r[0]: (r[1], r[2]) for r in con.execute(f"""
            select archetype, share, position from '{summ_path.as_posix()}'
            {"where period = ?" if period else ""}""", [period] if period else []).fetchall()}
    con.close()
    wr: dict[str, dict[str, tuple[float, int]]] = defaultdict(dict)
    for a, b, w, n in rows:
        wr[a][b] = (w, n)
    share = {f["archetype"]: f["share"] for f in field}
    out = []
    for a in wr:
        num = cov = 0.0
        for b, s in share.items():
            if b == a:
                num += s * 0.5
                cov += s
            elif b in wr[a]:
                num += s * wr[a][b][0]
                cov += s
        if cov <= 0:
            continue
        cur = summary.get(a, (None, None))
        out.append({"archetype": a, "expected_wr": num / cov, "matchup_coverage": cov,
                    "forecast_share": share.get(a, 0.0), "current_share": cur[0],
                    "current_position": cur[1],
                    "matches": sum(n for _, n in wr[a].values()),
                    "saturation_share": saturation({b: w for b, (w, _) in wr[a].items()},
                                                   share, a)})
    return sorted(out, key=lambda r: -r["expected_wr"])


DRIVERS_NOTE = ("Each deck's edge comes from its matchups: a matchup's *contribution* is "
                "how many points of the deck's edge it supplies — that opponent's forecast "
                "share times how far above or below 50% the matchup is.")


def drivers(field: list[dict], matrix_rows: list[dict], archetype: str, top: int = 3,
            min_matches: int = 0) -> dict[str, list[dict]]:
    """Why ``archetype`` is (or is not) well positioned (issue #40): the matchups that
    supply its edge over 50% against the forecast ``field``.

    For each opponent in the field (share > 0) with a known matchup in ``matrix_rows``
    (matchups-table rows of one period: ``archetype, opponent, win_rate_shrunk,
    matches``) and at least ``min_matches`` matches, its contribution is
    ``points = 100 × share × (win_rate_shrunk − 0.5)``, in percentage points. Over all
    known opponents these sum to ``100 × matchup_coverage × (expected_wr − 0.5)`` of
    ``position`` — an exact decomposition of the number already shown, nothing new
    fitted. The mirror is skipped (50% by definition, it contributes 0).

    Returns ``{"positive": [...], "negative": [...]}``: the ``top`` largest positive
    contributions and the ``top`` most negative, each a dict ``opponent, share,
    win_rate, matches, points``; ties by opponent name. The negative side uses the
    page's sign convention (#68's ``cost`` = share × (0.5 − win rate) = −points / 100),
    and ``min_matches`` is the caller's floor (the page uses ``DECK_MIN_MATCHES``)."""
    share = {f["archetype"]: f["share"] for f in field}
    out = []
    for r in matrix_rows:
        b, wr, n = r["opponent"], r["win_rate_shrunk"], r["matches"] or 0
        if r["archetype"] != archetype or b == archetype or wr is None:
            continue
        if share.get(b, 0.0) <= 0 or n < min_matches:
            continue
        out.append({"opponent": b, "share": share[b], "win_rate": wr, "matches": n,
                    "points": 100 * share[b] * (wr - 0.5)})
    pos = sorted((d for d in out if d["points"] > 0), key=lambda d: (-d["points"], d["opponent"]))
    neg = sorted((d for d in out if d["points"] < 0), key=lambda d: (d["points"], d["opponent"]))
    return {"positive": pos[:top], "negative": neg[:top]}


SATURATION_GRID = 100   # saturation is reported on a 1-point grid of field share
SATURATION_NOTE = ("Favored up to ~X% of the field: the share at which the deck's expected "
                   "win rate falls to 50% if every extra player on it is matched by one "
                   "switching to a deck that beats it.")


def saturation(matchups: dict[str, float], share: dict[str, float], deck: str,
               grid: int = SATURATION_GRID) -> float | None:
    """The share of the field at which ``deck`` stops being favored, if the field adapts
    one for one (issue #31, option A).

    ``matchups`` is the deck's shrunk win rate against each opponent, ``share`` the
    forecast field. Hold the deck at share *s*. Below its forecast share *s0* the rest of
    the field is today's forecast scaled to 1 - s. Every point of share above *s0* comes
    out of that proportional slice and goes to the decks that beat it (its *predators*:
    opponents it is under 50% against), split among them by share x margin over 50%;
    once the proportional slice is used up the rest of the field is all predators. The
    mirror counts 50% as in ``position``. Returns the smallest *s* on a 1-point grid
    (0%, 1%, ... up to but not including 100%, where the field is only mirrors and 50% by
    definition) at which expected win rate <= 50%, as a share (``0.34``), or None when
    the deck is still favored at every share — a deck nobody beats has nowhere for the
    switchers to go, so it never saturates.

    Opponents in the field without a known matchup are left out, as in ``position``.
    """
    rest = {b: s for b, s in share.items() if b != deck and b in matchups and s > 0}
    total = sum(rest.values())
    if total <= 0:
        return None
    s0 = share.get(deck, 0.0) / (share.get(deck, 0.0) + total)
    w = sum(s * matchups[b] for b, s in rest.items()) / total        # vs the proportional rest
    pred = {b: s * (0.5 - matchups[b]) for b, s in rest.items() if matchups[b] < 0.5}
    pred_total = sum(pred.values())
    p = sum(wt * matchups[b] for b, wt in pred.items()) / pred_total if pred_total else 0.0
    for k in range(grid):
        s = k / grid
        others = 1 - s
        # share that has switched to predators: the deck's growth above s0, capped by the
        # rest of the field; nothing switches when there is no predator to switch to
        switched = min(max(0.0, s - s0), others) if pred_total else 0.0
        expected = 0.5 * s + (others - switched) * w + switched * p
        if expected <= 0.5 + 1e-9:
            return s
    return None


def format_saturation(x: float | None) -> str:
    """``saturation_share`` for people: ``~34%``, or ``> 100%`` when the deck never
    saturates (None)."""
    return "> 100%" if x is None else f"~{x:.0%}"


def history_root(data_root: Path) -> Path:
    """Dated copies of the field forecast, one file per target week."""
    return forecast_root(data_root) / HISTORY_DIR


def history_path(data_root: Path, target_week: str) -> Path:
    return history_root(data_root) / f"{target_week}.parquet"


def scores_path(data_root: Path) -> Path:
    """The out-of-sample track record (``gold/scoring.py``): one row per recorded forecast
    scored against the paper week it was made for — ``target_week, generated_at, model,
    forecast_lists, log_loss, tvd, baseline_log_loss, baseline_tvd, events``."""
    return forecast_root(data_root) / SCORES_FILE


def _write_parquet(rows: list[dict], path: Path) -> Path:
    tmp = path.with_suffix(path.suffix + ".tmp")
    table = pa.Table.from_pylist(rows)
    # A column that is None in every row (saturation_share when nothing saturates,
    # current_share without a summary) would be written as the null type; keep it a
    # double so readers see one schema whatever this week's values are.
    for i, f in enumerate(table.schema):
        if pa.types.is_null(f.type):
            table = table.set_column(i, f.name, table.column(i).cast(pa.float64()))
    pq.write_table(table, tmp)
    tmp.replace(path)
    return path


def write(bt: Backtest, field: list[dict], pos: list[dict], data_root: Path,
          generated_at: datetime | None = None) -> dict[str, Path]:
    """Write the three forecast tables, plus a dated copy of the field forecast.

    ``field_forecast.parquet`` is overwritten on every run, so the dated copy
    ``field_forecast/<target_week>.parquet`` (the same rows plus ``generated_at``,
    overwritten within one target week) is the only record of what was forecast
    for a week once it has passed. Gold is pushed to R2 with ``rclone copy``,
    which never deletes, so the copies accumulate there even though each
    watcher run rebuilds gold from scratch.
    """
    out_dir = forecast_root(data_root)
    out_dir.mkdir(parents=True, exist_ok=True)
    written = {}
    for name, rows in (("backtest", bt.rows), ("field_forecast", field),
                       ("position_forecast", pos)):
        if not rows:
            continue
        written[name] = _write_parquet(rows, out_dir / f"{name}.parquet")
    target_week = field[0].get("target_week") if field else None
    if target_week:
        stamp = (generated_at or datetime.now(UTC)).strftime("%Y-%m-%dT%H:%M:%SZ")
        history_root(data_root).mkdir(parents=True, exist_ok=True)
        written["forecast_history"] = _write_parquet(
            [{**f, "generated_at": stamp} for f in field],
            history_path(data_root, target_week))
    return written


def report(bt: Backtest, field: list[dict], pos: list[dict], top: int = 15) -> str:
    lines = ["Field forecast"]
    if bt.means:
        lines.append(f"  backtest over {max(v['weeks'] for v in bt.means.values())} paper weeks "
                     "(lower is better; log-loss per list, TVD = share mass misplaced):")
        lines.append(f"  {'model':<22}{'log-loss':>10}{'TVD':>8}")
        for m, v in sorted(bt.means.items(), key=lambda kv: kv[1]["log_loss"])[:10]:
            mark = "  <- chosen" if m == bt.best else ""
            lines.append(f"  {m:<22}{v['log_loss']:>10.4f}{v['tvd']:>8.3f}{mark}")
        lines.append("  best of each family (is the blend really beating its parts?):")
        fams: dict[str, tuple[str, dict]] = {}
        for m, v in bt.means.items():
            fam = m.split("(")[0]
            if fam not in fams or v["log_loss"] < fams[fam][1]["log_loss"]:
                fams[fam] = (m, v)
        for _, (m, v) in sorted(fams.items(), key=lambda kv: kv[1][1]["log_loss"]):
            lines.append(f"  {m:<22}{v['log_loss']:>10.4f}{v['tvd']:>8.3f}")
    else:
        used = field[0]["model"] if field else DEFAULT_MODEL
        why = (" (no paper lists in this rules period yet, so the MTGO field)"
               if used == FALLBACK_MODEL else "")
        lines.append(f"  not enough history to backtest; using {used}{why}")
    if bt.best and field and field[0]["model"] != bt.best:
        lines.append(f"  {bt.best} has no paper lists in this rules period to work from; "
                     f"using {field[0]['model']} until paper returns")
    if field:
        lines.append(f"\n  forecast field for week of {field[0]['target_week']} "
                     f"({field[0]['model']}):")
        lines.append(f"  {'archetype':<24}{'share':>7}{'paper 2w':>10}{'mtgo 2w':>9}"
                     f"{'results 2w':>12}")
        for f in field[:top]:
            lines.append(f"  {f['archetype']:<24}{f['share']:>7.1%}{f['paper_recent']:>10.1%}"
                         f"{f['mtgo_recent']:>9.1%}{f.get('mtgo_results_recent', 0.0):>12.1%}")
    if pos:
        lines.append("\n  position against that field (expected match win rate, shrunk matrix;"
                     "\n  'favored to' = share of the field at which the edge is gone if every"
                     " extra player on the deck is matched by one switching to a deck that"
                     " beats it):")
        lines.append(f"  {'archetype':<24}{'exp WR':>7}{'cover':>7}{'fcst sh':>8}{'matches':>8}"
                     f"{'favored to':>12}")
        for p in pos[:top]:
            lines.append(f"  {p['archetype']:<24}{p['expected_wr']:>7.1%}"
                         f"{p['matchup_coverage']:>7.0%}{p['forecast_share']:>8.1%}"
                         f"{p['matches']:>8}{format_saturation(p.get('saturation_share')):>12}")
    return "\n".join(lines)


def run(data_root: Path, today: date | None = None, min_lists: int = MIN_PAPER_LISTS,
        config_dir: Path | None = RULES_DIR) -> tuple[Backtest, list[dict], list[dict]]:
    """Backtest on all history, forecast from the current rules period, position
    against that period's matrix. ``config_dir`` is the rules folder the period
    comes from (``current_period``); the paper-derived period is the fallback."""
    today = today or date.today()
    paper, mtgo, paper_period = load_series(data_root)
    period = current_period(config_dir, today, fallback=paper_period)
    bt = backtest(paper, mtgo, min_lists=min_lists)
    field = forecast_field(paper, mtgo, bt, next_target_week(today), period_start(period))
    pos = position(data_root, field, period)
    return bt, field, pos
