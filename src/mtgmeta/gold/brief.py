"""Weekly meta brief: a short written report from the gold tables.

Written to ``gold/melee/brief/brief-<target_week>.md`` (one per forecast target
week, overwritten within that week) and ``brief.md`` (always the latest). The
Melee watcher copies both to the ``reports`` branch and the MCP ``brief()``
tool returns the latest one. ``report_html.py`` renders the same inputs as a
self-contained HTML page written beside them (``report-<week>.html``,
``report.html``).

Sections, in order: the forecast field for the coming weekend and the model
behind it; the track record (how past forecasts scored against the weekends
they were made for, from ``forecast_scores.parquet``); movers against the
previous week's brief; the best-positioned decks and the underplayed ones;
what moved in the matchup matrix this week; and data notes (paper lists, MTGO
events, the last big paper event, coverage flags).

Section 1 also says what the forecast's paper side rests on
(``paper_status_sentence``): nothing while paper is fresh; the newest paper
week the model saw, its list count and its age when that week is more than
``STALE_PAPER_WEEKS`` before the target week; and, when the current rules
period has no paper lists yet, that the field is the MTGO field alone. The
model's own decay cannot say this: ``forecast.paper_ewma`` normalises its
weights, so one stale week carries the paper side's full weight however old
it is.

Two things need "last week": movers compare against the previous brief, whose
forecast field is kept in a machine-readable comment at the end of its own
markdown, so a brief is self-contained and no extra table is required. Matchup
swings are computed by rebuilding the matrix without this week's matches and
comparing it to the full one, which is what last week's matrix was up to any
rule or imputation change since.

Before section 1 come two short blocks a reader who never opens the tables can
trust the rest by (#67): *Data behind this brief* (``trust_lines``: when the
data was built and by which run, the rules period, the paper and MTGO data in
the current period, and how dense the matchup matrix is) and *What changed
since last week* (``what_changed``: movers, a model or period change against
the previous brief's marker, new MTGO bracket matches). Both are pure helpers
the HTML page renders too; the paper-dark badge is the page's styling of the
same fact.
"""

from __future__ import annotations

import json
import os
import re
from collections.abc import Mapping
from dataclasses import dataclass
from dataclasses import field as dc_field
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import duckdb

from mtgmeta.gold import matrix
from mtgmeta.gold.forecast import (
    DRIVERS_NOTE,
    FALLBACK_MODEL,
    RULES_DIR,
    SATURATION_NOTE,
    current_period,
    drivers,
    forecast_root,
    format_saturation,
    load_series,
    next_target_week,
    period_series,
    period_start,
    scores_path,
)
from mtgmeta.gold.matrix import gold_root
from mtgmeta.silver import coverage
from mtgmeta.silver.melee import silver_root as melee_root
from mtgmeta.silver.mtgo import silver_root as mtgo_root

MOVER_POINTS = 1.5          # forecast share change (percentage points) that counts as a mover
MIN_COVERAGE = 0.9          # matchup coverage a deck needs to be called "best positioned"
TOP_POSITIONED = 5
UNDERPLAYED_SHARE = 0.03    # forecast share below this ...
UNDERPLAYED_WR = 0.52       # ... with expected win rate above this = underplayed
SWING_MIN_MATCHES = 30      # a pair needs this many matches for its swing to be reported
SWING_POINTS = 3.0          # shrunk win-rate change (percentage points) that counts as a swing
LOW_KNOWN_SHARE = 0.5       # an event with fewer known-known matches than this is flagged
TRACK_RECORD_ROWS = 8       # scored weekends shown in the track record table (the latest ones)
STALE_PAPER_WEEKS = 2       # paper older than this (weeks before the target week) is called stale:
#                             the "Paper, last 2 wks" column's window, beyond which it reads 0.0%
WEEK_DAYS = 7
BASELINE_MODEL = "paper_last"
MARKER = "mtgmeta-brief"    # the machine-readable comment that carries the forecast field
REPORT_HTML = "report.html"  # the latest HTML page, beside brief.md (report_html.py)
DENSE_MATCHES = SWING_MIN_MATCHES   # a pair with this many matches counts as "dense" (#67)
REFRESH_NOTE = "refreshes twice a day"   # the Melee watcher's schedule, in words (#67)
PERIOD_GLOSS = "the rules deciding each list's archetype"   # six words, for the header
PAPER_DARK_BADGE = "Paper dark — MTGO only"
MOVERS_SHOWN = 4            # movers named in "what changed" before "and N more"
LOCAL_BUILD = "local build"


def brief_root(data_root: Path) -> Path:
    return gold_root(data_root) / "brief"


# -- inputs ------------------------------------------------------------------

@dataclass
class BriefInputs:
    today: date
    target_week: date
    since: date                                   # start of "this week" (today - 7 days)
    model: str | None = None
    period: str | None = None                     # rules period the matrix/forecast are on
    backtest: dict[str, dict] = dc_field(default_factory=dict)   # model -> {weeks, log_loss, tvd}
    field: list[dict] = dc_field(default_factory=list)           # field_forecast rows, by share
    position: list[dict] = dc_field(default_factory=list)       # position_forecast rows
    scores: list[dict] = dc_field(default_factory=list)         # forecast_scores rows, by week
    previous_date: date | None = None
    previous_field: dict[str, float] = dc_field(default_factory=dict)
    matchups_now: list[dict] = dc_field(default_factory=list)   # latest period only
    matchups_before: list[dict] = dc_field(default_factory=list)
    new_mtgo_matches: int = 0
    paper_lists_this: int = 0
    paper_lists_last: int = 0
    paper_events_this: list[dict] = dc_field(default_factory=list)
    mtgo_events_this: int = 0
    mtgo_lists_this: int = 0
    paper_newest_week: date | None = None         # newest paper week the model saw (this period,
    paper_newest_lists: int = 0                   # before the target week) and its lists
    paper_dark: dict | None = None                # coverage.last_big_paper_event row, if any
    # -- the trust header (#67) --
    generated_at: datetime | None = None          # when the build ran (UTC); None = date only
    run: str | None = None                        # run_label(): the Actions run, or local build
    previous_model: str | None = None             # the previous brief's marker: its model ...
    previous_period: str | None = None            # ... and its rules period
    period_paper_events: int = 0                  # Melee events in the current period ...
    period_paper_lists: int = 0                   # ... their usable lists ...
    period_known_matches: int = 0                 # ... Modern Swiss matches with both decks known
    period_last_paper: str | None = None          # date of the period's last event with lists
    mtgo_events_period: int = 0                   # complete MTGO events in the period ...
    mtgo_lists_period: int = 0                    # ... and their lists


def _exists(*paths: Path) -> bool:
    return all(p.exists() for p in paths)


def _rows(con, sql: str, params: list | None = None) -> list[dict]:
    cur = con.execute(sql, params or [])
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, r, strict=True)) for r in cur.fetchall()]


def load_forecast(data_root: Path, inputs: BriefInputs) -> None:
    root = forecast_root(data_root)
    con = duckdb.connect()
    if _exists(root / "field_forecast.parquet"):
        inputs.field = _rows(con, f"select * from '{(root / 'field_forecast.parquet').as_posix()}' "
                                  "order by share desc")
        if inputs.field:
            inputs.model = inputs.field[0].get("model")
    if _exists(root / "position_forecast.parquet"):
        inputs.position = _rows(con, "select * from "
                                     f"'{(root / 'position_forecast.parquet').as_posix()}' "
                                     "order by expected_wr desc")
    if _exists(root / "backtest.parquet"):
        for r in _rows(con, f"""
            select model, count(*) as weeks, avg(log_loss) as log_loss, avg(tvd) as tvd
            from '{(root / 'backtest.parquet').as_posix()}' group by model"""):
            inputs.backtest[r["model"]] = r
    if _exists(scores_path(data_root)):
        inputs.scores = _rows(con, f"select * from '{scores_path(data_root).as_posix()}' "
                                   "order by target_week")
    con.close()


def load_matrix_change(data_root: Path, inputs: BriefInputs,
                       period: str | None = None) -> None:
    """Matchups of the current rules ``period`` (default: the newest one in the
    matrix) now, and as they were without this week's matches."""
    mroot, oroot = melee_root(data_root), mtgo_root(data_root)
    if not _exists(mroot / "matches.parquet", mroot / "decklists.parquet",
                   mroot / "decklist_archetypes.parquet", mroot / "events.parquet"):
        return
    rows, archetypes = matrix.load_inputs(data_root)
    con = duckdb.connect()
    day: dict = {}
    for tid, start in con.execute(f"""
        select tournament_id, substr(start, 1, 10)
        from '{(mroot / 'events.parquet').as_posix()}'""").fetchall():
        day[tid] = start
    if _exists(oroot / "events.parquet"):
        for site, d in con.execute(f"""
            select site_name, day from '{(oroot / 'events.parquet').as_posix()}'""").fetchall():
            day[site] = d
    con.close()
    since = inputs.since.isoformat()
    before = [m for m in rows if (day.get(m["tournament_id"]) or "") < since]
    now_rows, _ = matrix.build(rows, archetypes)
    before_rows, _ = matrix.build(before, archetypes)
    period = period or max((r["period"] for r in now_rows), default=None)
    inputs.period = period
    inputs.matchups_now = [r for r in now_rows if r["period"] == period]
    inputs.matchups_before = [r for r in before_rows if r["period"] == period]
    inputs.new_mtgo_matches = sum(
        1 for m in rows if m["source"] == "mtgo" and (day.get(m["tournament_id"]) or "") >= since
        and all(archetypes.get(m[k]) for k in ("decklist_a", "decklist_b")))


def latest_rules_period(data_root: Path, today: date | None = None,
                        config_dir: Path | None = RULES_DIR) -> str | None:
    """The rules period the brief is on (``"2026-05-18"``): the one in force today by
    the rules folder (``forecast.current_period``, the same helper the forecast's
    positioning uses, so the header and the positioning agree); without a rules
    folder, the newest period any usable paper list was classified under."""
    path = melee_root(data_root) / "decklist_archetypes.parquet"
    newest = None
    if path.exists():
        con = duckdb.connect()
        (newest,) = con.execute(f"select max(rules_file) from '{path.as_posix()}'").fetchone()
        con.close()
    return current_period(config_dir, today or date.today(),
                          fallback=matrix._period(newest) if newest else None)


def load_data_notes(data_root: Path, inputs: BriefInputs) -> None:
    mroot, oroot = melee_root(data_root), mtgo_root(data_root)
    since, last = inputs.since.isoformat(), (inputs.since - timedelta(days=WEEK_DAYS)).isoformat()
    today = inputs.today.isoformat()
    con = duckdb.connect()
    if _exists(mroot / "decklists.parquet", mroot / "events.parquet"):
        counts = con.execute(f"""
            select sum(case when substr(e.start, 1, 10) >= ? and substr(e.start, 1, 10) < ?
                            then 1 else 0 end),
                   sum(case when substr(e.start, 1, 10) >= ? and substr(e.start, 1, 10) < ?
                            then 1 else 0 end)
            from '{(mroot / 'decklists.parquet').as_posix()}' d
            join '{(mroot / 'events.parquet').as_posix()}' e
              on e.tournament_id = d.first_tournament_id
            where d.usable""", [since, today, last, since]).fetchone()
        inputs.paper_lists_this = int(counts[0] or 0)
        inputs.paper_lists_last = int(counts[1] or 0)
        inputs.paper_events_this = _rows(con, f"""
            select substr(start, 1, 10) as start, tournament_id, name, players_estimate as players,
                   modern_swiss_matches as modern, modern_swiss_known as known,
                   decklist_ids as lists, unusable_decklists as empty_lists,
                   decklists_missing as missing
            from '{(mroot / 'events.parquet').as_posix()}'
            where substr(start, 1, 10) >= ? and substr(start, 1, 10) < ? order by start""",
            [since, today])
    if _exists(oroot / "events.parquet"):
        n, lists = con.execute(f"""
            select count(*), coalesce(sum(decklists), 0)
            from '{(oroot / 'events.parquet').as_posix()}'
            where status = 'complete' and day >= ? and day < ?""", [since, today]).fetchone()
        inputs.mtgo_events_this, inputs.mtgo_lists_this = int(n), int(lists)
    con.close()


def load_paper_status(data_root: Path, inputs: BriefInputs) -> None:
    """What the forecast's paper side rests on, from the same series the model consumed
    (``forecast.load_series``, cut to the current rules period as ``forecast_field``
    cuts it): the newest paper week strictly before the target week with any lists,
    and its list count — so the brief reports exactly what the model saw, not what the
    events table holds. Plus coverage's last big paper event for the data notes."""
    paper, _, _ = load_series(data_root)
    paper, _ = period_series(paper, {}, period_start(inputs.period))
    weeks = [(wk, sum(c.values())) for wk, c in paper.items()
             if wk < inputs.target_week and sum(c.values())]
    if weeks:
        inputs.paper_newest_week, inputs.paper_newest_lists = max(weeks)
    inputs.paper_dark = coverage.last_big_paper_event(data_root, inputs.today)


def load_period_counts(data_root: Path, inputs: BriefInputs) -> None:
    """The trust header's counts over the current rules period (#67): Melee events whose
    start is on or after the period's first day, their usable lists and their Modern
    Swiss matches with both decks known (silver's ``modern_swiss_known``, the only
    matches that feed the matrix), the date of the period's last event with a usable
    list, and the complete MTGO events and lists in the period. Without a dated period
    the counts are over everything, as ``period_series`` filters nothing then."""
    mroot, oroot = melee_root(data_root), mtgo_root(data_root)
    start = period_start(inputs.period)
    since = start.isoformat() if start else ""
    con = duckdb.connect()
    if _exists(mroot / "events.parquet"):
        events = (mroot / "events.parquet").as_posix()
        n, known = con.execute(f"""
            select count(*), coalesce(sum(modern_swiss_known), 0) from '{events}'
            where substr(start, 1, 10) >= ?""", [since]).fetchone()
        inputs.period_paper_events, inputs.period_known_matches = int(n), int(known)
        if _exists(mroot / "decklists.parquet"):
            lists, last = con.execute(f"""
                select count(*), max(substr(e.start, 1, 10))
                from '{(mroot / 'decklists.parquet').as_posix()}' d
                join '{events}' e on e.tournament_id = d.first_tournament_id
                where d.usable and substr(e.start, 1, 10) >= ?""", [since]).fetchone()
            inputs.period_paper_lists, inputs.period_last_paper = int(lists), last
    if _exists(oroot / "events.parquet"):
        n, lists = con.execute(f"""
            select count(*), coalesce(sum(decklists), 0)
            from '{(oroot / 'events.parquet').as_posix()}'
            where status = 'complete' and day >= ?""", [since]).fetchone()
        inputs.mtgo_events_period, inputs.mtgo_lists_period = int(n), int(lists)
    con.close()


def run_label(env: Mapping[str, str] | None = None) -> str:
    """Which build made this brief: the GitHub Actions run (``GITHUB_RUN_NUMBER``, the
    short number the Actions page shows, with ``GITHUB_RUN_ID`` for the link) or, with
    neither set, ``"local build"``."""
    env = os.environ if env is None else env
    number, run_id = env.get("GITHUB_RUN_NUMBER"), env.get("GITHUB_RUN_ID")
    if number:
        return f"GitHub Actions run #{number}" + (f", id {run_id}" if run_id else "")
    if run_id:
        return f"GitHub Actions run id {run_id}"
    return LOCAL_BUILD


def previous_marker(root: Path, before: date) -> tuple[date, dict] | None:
    """The newest dated brief for a target week before ``before``, with its marker payload
    (``target_week``, ``generated``, ``model``, ``period``, ``field``; see ``render``)."""
    best: tuple[date, Path] | None = None
    for p in root.glob("brief-*.md") if root.exists() else []:
        m = re.fullmatch(r"brief-(\d{4}-\d{2}-\d{2})\.md", p.name)
        if not m:
            continue
        d = date.fromisoformat(m.group(1))
        if d < before and (best is None or d > best[0]):
            best = (d, p)
    if best is None:
        return None
    return best[0], read_marker(best[1].read_text(encoding="utf-8"))


def previous_brief(root: Path, before: date) -> tuple[date, dict[str, float]] | None:
    """The newest dated brief for a target week before ``before``, with its forecast field."""
    prev = previous_marker(root, before)
    if prev is None:
        return None
    d, payload = prev
    return d, {k: float(v) for k, v in (payload.get("field") or {}).items()}


def read_marker(text: str) -> dict:
    m = re.search(rf"<!-- {MARKER} (.*?) -->", text, re.S)
    return json.loads(m.group(1)) if m else {}


def load_inputs(data_root: Path, today: date | None = None,
                config_dir: Path | None = RULES_DIR, *,
                generated_at: datetime | None = None,
                env: Mapping[str, str] | None = None) -> BriefInputs:
    """``generated_at`` is the build's UTC time stamp for the trust header; left out, it
    is now when ``today`` is also left out (a real run) and None (date only) when
    ``today`` is a pretend date, so a replayed brief never claims a clock time it did
    not have. ``env`` is where ``run_label`` reads the Actions run (default: the
    process environment)."""
    now = datetime.now(UTC)
    if today is None:
        today = now.date()
        generated_at = generated_at or now
    inputs = BriefInputs(today=today, target_week=next_target_week(today),
                         since=today - timedelta(days=WEEK_DAYS),
                         generated_at=generated_at, run=run_label(env))
    load_forecast(data_root, inputs)
    if inputs.field and inputs.field[0].get("target_week"):
        inputs.target_week = date.fromisoformat(inputs.field[0]["target_week"])
    prev = previous_marker(brief_root(data_root), inputs.target_week)
    if prev:
        inputs.previous_date, payload = prev
        inputs.previous_field = {k: float(v) for k, v in (payload.get("field") or {}).items()}
        inputs.previous_model = payload.get("model")
        inputs.previous_period = payload.get("period")
    # the period comes from the rules folder (issue #53), as in forecast.run, so the
    # header, the matrix section and the positioning are all on the same one; the
    # matrix's newest period, then the paper lists' newest, are the fallbacks
    period = current_period(config_dir, today)
    load_matrix_change(data_root, inputs, period)
    if inputs.period is None:
        inputs.period = period or latest_rules_period(data_root, today, config_dir)
    load_data_notes(data_root, inputs)
    load_paper_status(data_root, inputs)          # needs the period and the target week
    load_period_counts(data_root, inputs)         # needs the period
    return inputs


# -- the pieces (pure, tested on their own) -----------------------------------

def movers(now: list[dict], before: dict[str, float], points: float = MOVER_POINTS) -> list[dict]:
    """Archetypes whose forecast share moved by more than ``points`` percentage points."""
    if not before:
        return []
    shares = {f["archetype"]: f["share"] for f in now}
    out = []
    for a in set(shares) | set(before):
        delta = shares.get(a, 0.0) - before.get(a, 0.0)
        if abs(delta) * 100 > points:
            out.append({"archetype": a, "now": shares.get(a, 0.0), "before": before.get(a, 0.0),
                        "delta": delta})
    return sorted(out, key=lambda r: (-abs(r["delta"]), r["archetype"]))   # ties: by name


def best_positioned(position: list[dict], min_coverage: float = MIN_COVERAGE,
                    top: int = TOP_POSITIONED) -> list[dict]:
    rows = [p for p in position if (p.get("matchup_coverage") or 0) >= min_coverage]
    return sorted(rows, key=lambda p: -p["expected_wr"])[:top]


def underplayed(position: list[dict], max_share: float = UNDERPLAYED_SHARE,
                min_wr: float = UNDERPLAYED_WR, min_coverage: float = MIN_COVERAGE) -> list[dict]:
    rows = [p for p in position if (p.get("forecast_share") or 0) < max_share
            and p["expected_wr"] > min_wr and (p.get("matchup_coverage") or 0) >= min_coverage]
    return sorted(rows, key=lambda p: -p["expected_wr"])


def swings(now: list[dict], before: list[dict], min_matches: int = SWING_MIN_MATCHES,
           points: float = SWING_POINTS) -> list[dict]:
    """Pairs (one row per unordered pair) whose shrunk win rate moved by ``points`` or more."""
    prev = {(r["archetype"], r["opponent"]): r for r in before}
    out = []
    for r in now:
        a, b = r["archetype"], r["opponent"]
        if r.get("is_mirror") or a > b or r["matches"] < min_matches:
            continue
        p = prev.get((a, b))
        if p is None:
            continue
        delta = r["win_rate_shrunk"] - p["win_rate_shrunk"]
        if abs(delta) * 100 >= points:
            out.append({"archetype": a, "opponent": b, "now": r["win_rate_shrunk"],
                        "before": p["win_rate_shrunk"], "delta": delta,
                        "matches": r["matches"], "new_matches": r["matches"] - p["matches"]})
    return sorted(out, key=lambda r: -abs(r["delta"]))


def describe_model(name: str | None) -> str:
    """A model's name in words, for readers who don't want to open forecast.py."""
    if not name:
        return "no model (no forecast yet)"
    fam, _, rest = name.partition("(")
    args = [x for x in rest.rstrip(")").split(",") if x]
    if fam == "paper_last":
        return "last week's paper field, unchanged"
    if fam == "paper_ewma":
        return f"paper lists weighted toward recent weeks ({_half_life(args[0])})"
    if fam == "mtgo_recent":
        return f"MTGO lists from the last {args[0]} week(s)"
    if fam == "mtgo_results":
        return f"MTGO lists from the last {args[0]} week(s), each weighted by its finish"
    if fam in ("blend", "blend_r") and len(args) == 3:
        a = float(args[0])
        online = ("recent MTGO lists" if fam == "blend"
                  else "recent MTGO lists weighted by finish")
        return (f"{a:.0%} paper (recent weeks weighted more, {_half_life(args[1])}) "
                f"+ {1 - a:.0%} {online} (last {args[2]} week(s))")
    if fam == "momentum":
        return "recent paper, nudged toward where MTGO is heading"
    return name


def _half_life(h: str) -> str:
    """"half-life" explained where it first appears: the age at which a week's weight
    has halved (so with a one-week half-life last week counts 1, the week before ½)."""
    return f"half-life {h} week(s): the age at which a week's weight has halved"


def online_component(name: str | None) -> str:
    """The MTGO model a blend falls back to when its paper side is empty: ``_blend``
    returns the online part alone, so ``blend(0.5,1,1)`` is ``mtgo_recent(1)`` and
    ``blend_r(0.5,1,2)`` is ``mtgo_results(2)``; an MTGO-only model is itself; anything
    else is the forecast's stand-in ``mtgo_recent(2)`` (``forecast.FALLBACK_MODEL``)."""
    fam, _, rest = (name or "").partition("(")
    args = [x for x in rest.rstrip(")").split(",") if x]
    if fam in ("mtgo_recent", "mtgo_results"):
        return name
    if fam in ("blend", "blend_r") and len(args) == 3:
        return f"{'mtgo_recent' if fam == 'blend' else 'mtgo_results'}({args[2]})"
    return FALLBACK_MODEL


def paper_status_sentence(inp: BriefInputs, stale_weeks: int = STALE_PAPER_WEEKS) -> str | None:
    """Section 1's sentence on what the forecast's paper side rests on (brief and HTML
    report), or None when there is nothing to warn about.

    Three states. (a) The current rules period has no paper week before the target
    week (``paper_newest_week`` is None): the field is the MTGO field alone, whatever the
    rows' ``model`` says (``_blend`` returns its online part when paper is empty, and a
    paper-only winner is replaced by ``mtgo_recent(2)``). (b) The newest paper week is
    more than ``stale_weeks`` weeks before the target week: name it, its list count and
    its age, and say the paper side does not move until a paper event publishes —
    ``paper_ewma`` normalises its weights, so that lone week carries the paper side's
    full weight however old it is. (c) Fresh paper, or a model that never reads paper:
    None.
    """
    if not inp.model:
        return None
    fam = inp.model.partition("(")[0]
    if inp.paper_newest_week is None:
        start = period_start(inp.period)
        where = f" of the current rules period (from {start.isoformat()})" if start else ""
        return (f"No paper event{where} has published lists yet, so this forecast is the MTGO "
                f"field alone (`{online_component(inp.model)}`); paper blends back in as "
                "events publish.")
    ago = (inp.target_week - inp.paper_newest_week).days // WEEK_DAYS
    if ago <= stale_weeks or fam in ("mtgo_recent", "mtgo_results"):
        return None
    anchor = (f"anchored on the week of {inp.paper_newest_week.isoformat()} "
              f"({inp.paper_newest_lists} lists), the newest paper week with published lists, "
              f"{ago} weeks before the target weekend; it does not move until a paper event "
              f"publishes, so the forecast is")
    month = inp.paper_newest_week.strftime("%B")
    if fam in ("blend", "blend_r"):
        return (f"The paper side of this blend is {anchor} effectively today's MTGO field plus "
                f"{month}'s paper field.")
    if fam == "momentum":
        return (f"The paper side of this model is {anchor} effectively {month}'s paper field "
                "nudged by today's MTGO.")
    return f"This paper-only forecast is {anchor} effectively {month}'s paper field."


def paper_dark_line(row: dict | None) -> str | None:
    """The data-notes line from ``coverage.last_big_paper_event`` (brief and HTML report):
    the most recent Melee event with enough classified lists for a scorable paper week,
    and how many days ago it was. None when no event qualifies yet."""
    if not row:
        return None
    return (f"Most recent Melee event with ≥ {row['min_classified']} classified lists (the "
            f"forecast's bar for a paper week it can score): {row['start']} ({row['name']}), "
            f"{row['days_ago']} days ago.")


# -- the trust header and "what changed" (#67; brief and HTML report) -----------

def matrix_density(matchups: list[dict], min_matches: int = DENSE_MATCHES) -> tuple[int, int]:
    """``(dense, any)``: unordered non-mirror archetype pairs with at least ``min_matches``
    matches, and with any match at all, in the current period's matrix rows."""
    pairs = {frozenset((r["archetype"], r["opponent"])): r["matches"] for r in matchups
             if not r.get("is_mirror") and r["matches"] > 0}
    return sum(1 for n in pairs.values() if n >= min_matches), len(pairs)


def covered_share(position: list[dict], min_coverage: float = MIN_COVERAGE) -> float | None:
    """The share of the forecast field held by decks whose matchup coverage is at least
    ``min_coverage`` — how much of the field the position table can rank at all. None
    without a position table."""
    if not position:
        return None
    return sum(p.get("forecast_share") or 0.0 for p in position
               if (p.get("matchup_coverage") or 0) >= min_coverage)


def data_as_of(inp: BriefInputs) -> str:
    """``2026-12-20 14:05 UTC`` when the build has a clock time, else the date."""
    if inp.generated_at is None:
        return inp.today.isoformat()
    stamp = inp.generated_at.astimezone(UTC) if inp.generated_at.tzinfo else inp.generated_at
    return stamp.strftime("%Y-%m-%d %H:%M UTC")


def paper_dark(inp: BriefInputs) -> bool:
    """True when the forecast has no paper week in the current rules period — state (a)
    of ``paper_status_sentence``: the field is the MTGO field alone."""
    return bool(inp.field) and inp.paper_newest_week is None


def trust_lines(inp: BriefInputs) -> list[tuple[str, str, str]]:
    """The trust header, one ``(key, label, text)`` per line, plain words: when the data
    was built and by which run; the rules period; the paper data in the current period
    (events, usable lists, Modern Swiss matches with both decks known, the last event
    with lists); the MTGO events and lists this week and in the period; and how dense
    the matchup matrix is. The renderers attach the paper-dark badge to the ``paper``
    line when ``paper_dark(inp)``."""
    scope = "this period" if period_start(inp.period) else "on record"
    lines = [("as_of", "Data as of",
              f"{data_as_of(inp)} ({inp.run or LOCAL_BUILD}); {REFRESH_NOTE}.")]
    lines.append(("period", "Rules period",
                  f"{inp.period} — {PERIOD_GLOSS}." if inp.period
                  else "none yet — no classified paper lists to pool."))
    if inp.period_paper_events:
        last = (f"last paper event {inp.period_last_paper}" if inp.period_last_paper
                else "no event has published lists yet")
        paper = (f"{inp.period_paper_events} Melee event{_s(inp.period_paper_events)}, "
                 f"{inp.period_paper_lists} usable list{_s(inp.period_paper_lists)}, "
                 f"{inp.period_known_matches} Modern Swiss match{_es(inp.period_known_matches)} "
                 f"with both decks known; {last}.")
    else:
        paper = f"no Melee events {scope} yet."
    lines.append(("paper", f"Paper data {scope}", paper))
    lines.append(("mtgo", "MTGO data",
                  f"{inp.mtgo_events_this} event{_s(inp.mtgo_events_this)} with "
                  f"{inp.mtgo_lists_this} lists this week; {inp.mtgo_events_period} "
                  f"event{_s(inp.mtgo_events_period)} with {inp.mtgo_lists_period} lists "
                  f"{scope}."))
    dense, any_ = matrix_density(inp.matchups_now)
    if any_:
        matrix_text = (f"{dense} of {any_} archetype pair{_s(any_)} "
                       f"{'have' if any_ != 1 else 'has'} {DENSE_MATCHES}+ matches")
        share = covered_share(inp.position)
        if share is not None:
            matrix_text += (f"; decks with {MIN_COVERAGE:.0%}+ coverage hold "
                            f"{_pct(share, 0)} of the forecast field")
        matrix_text += "."
    else:
        matrix_text = f"no matchup matrix {scope} yet."
    lines.append(("matrix", "Matchup matrix", matrix_text))
    return lines


def _s(n: int) -> str:
    return "" if n == 1 else "s"


def _es(n: int) -> str:
    return "" if n == 1 else "es"


def what_changed(inp: BriefInputs, shown: int = MOVERS_SHOWN) -> list[str]:
    """The bullets of "What changed since last week", empty ones left out: the movers
    against the previous brief (the first ``shown`` by size, then "and N more"); a model
    change against the previous brief's marker; a rules-period change against it; and
    this week's new MTGO bracket matches. With a forecast but no earlier brief, a first
    bullet says so (only when there is something else to list). An empty list means
    nothing moved (``nothing_changed`` says so in one sentence)."""
    out = []
    if inp.field and inp.previous_date is not None:
        mv = movers(inp.field, inp.previous_field)
        if mv:
            named = "; ".join(f"{m['archetype']} {_pts(m['delta'])} (now {_pct(m['now'])})"
                              for m in mv[:shown])
            more = f"; and {len(mv) - shown} more in the movers section" if len(mv) > shown else ""
            out.append(f"Movers since the brief for the week of {inp.previous_date.isoformat()} "
                       f"(forecast share, more than {MOVER_POINTS:g} points): {named}{more}.")
    if inp.model and inp.previous_model and inp.model != inp.previous_model:
        out.append(f"Model changed: `{inp.previous_model}` → `{inp.model}` "
                   f"({describe_model(inp.model)}); the backtest picks the model each run.")
    if inp.period and inp.previous_period and inp.period != inp.previous_period:
        out.append(f"Rules period changed: {inp.previous_period} → {inp.period}; the matchups "
                   "and positioning now count only this period's matches, so they start thin.")
    if inp.matchups_now and inp.new_mtgo_matches:
        out.append(f"{inp.new_mtgo_matches} new MTGO top-8 bracket match"
                   f"{_es(inp.new_mtgo_matches)} joined the matrix this week (win rates only, "
                   "never meta share).")
    if out and inp.field and inp.previous_date is None:
        out.insert(0, "No earlier brief to compare against yet; movers start next week.")
    return out


def nothing_changed(inp: BriefInputs) -> str:
    """The one sentence for an empty ``what_changed``."""
    if inp.previous_date is None:
        return "No earlier brief to compare against yet; changes start next week."
    return (f"Nothing moved since the brief for the week of {inp.previous_date.isoformat()}: "
            f"same model, same rules period, no archetype's forecast share moved more than "
            f"{MOVER_POINTS:g} points, and no new MTGO bracket matches.")


def track_record(scores: list[dict]) -> dict:
    """The running record over the scored weekends: how many were scored, how many of
    those had a baseline to compare against (an earlier paper week known when the forecast
    was written), and in how many the forecast beat that baseline on log-loss."""
    with_baseline = [r for r in scores if r.get("baseline_log_loss") is not None]
    beat = sum(1 for r in with_baseline if r["log_loss"] < r["baseline_log_loss"])
    return {"scored": len(scores), "with_baseline": len(with_baseline), "beat": beat}


# -- rendering ---------------------------------------------------------------

def _pct(x: float | None, digits: int = 1) -> str:
    return "–" if x is None else f"{x * 100:.{digits}f}%"


def _pts(x: float) -> str:
    return f"{x * 100:+.1f} pts"


def _saturation(p: dict) -> str:
    """``~34%`` / ``> 100%`` from a position row; a dash when the row predates the column
    (a ``position_forecast.parquet`` written before #31)."""
    return format_saturation(p["saturation_share"]) if "saturation_share" in p else "–"


def _driver(d: dict, unit: str = "") -> str:
    sign = "+" if d["points"] > 0 else "\u2212"
    return (f"{sign}{abs(d['points']):.1f}{unit} from {d['opponent']} ({_pct(d['share'])} of "
            f"the field, {_pct(d['win_rate'], 0)} matchup, {d['matches']} matches)")


def driver_line(deck: str, drv: dict[str, list[dict]]) -> str | None:
    """``Deck: +1.4 pts from X (12.2% of the field, 58% matchup, 212 matches), +0.6 from
    Y (…); −0.5 from Z (…)`` — or None when the deck has no known matchup to name."""
    pos, neg = drv.get("positive", []), drv.get("negative", [])
    if not pos and not neg:
        return None
    parts = []
    for side in (pos, neg):
        if side:
            unit = "" if parts else " pts"
            parts.append(", ".join(_driver(d, unit if i == 0 else "")
                                   for i, d in enumerate(side)))
    return f"{deck}: " + "; ".join(parts)


def _table(header: list[str], rows: list[list[str]], align: str | None = None) -> list[str]:
    align = align or "l" * len(header)
    sep = ["---:" if a == "r" else "---" for a in align]
    return ["| " + " | ".join(header) + " |", "| " + " | ".join(sep) + " |",
            *("| " + " | ".join(r) + " |" for r in rows)]


def render(inp: BriefInputs, top: int = 12) -> str:
    saturday = inp.target_week + timedelta(days=5)
    lines = [f"# Modern meta brief — week of {inp.target_week.isoformat()}", "",
             f"_Generated {inp.today.isoformat()} from the gold tables. \"This week\" below is "
             f"{inp.since.isoformat()} to {inp.today.isoformat()}._", "",
             _period_line(inp.period), ""]

    # Data behind this brief, and what changed (#67)
    lines += ["**Data behind this brief**", ""]
    for key, label, text in trust_lines(inp):
        badge = f" **{PAPER_DARK_BADGE}.**" if key == "paper" and paper_dark(inp) else ""
        lines.append(f"- {label}: {text}{badge}")
    lines += ["", "**What changed since last week**", ""]
    changed = what_changed(inp)
    lines += [f"- {c}" for c in changed] if changed else [nothing_changed(inp)]
    lines.append("")

    # 1. Forecast field
    lines += [f"## 1. Forecast field for the weekend of {saturday.isoformat()}", ""]
    if not inp.field:
        lines += ["No forecast has been built yet (`gold/melee/forecast/field_forecast.parquet` "
                  "is missing).", ""]
    else:
        lines.append(f"Model: `{inp.model}` — {describe_model(inp.model)}. "
                     + _backtest_sentence(inp))
        status = paper_status_sentence(inp)
        if status:
            lines += ["", status]
        lines.append("")
        lines += _table(["Archetype", "Forecast share", "Paper, last 2 wks", "MTGO, last 2 wks"],
                        [[f["archetype"], _pct(f["share"]), _pct(f.get("paper_recent")),
                          _pct(f.get("mtgo_recent"))] for f in inp.field[:top]], "lrrr")
        lines.append("")

    # 2. Track record
    lines += ["## 2. Track record", ""]
    lines += _track_record_lines(inp.scores)

    # 3. Movers
    lines += ["## 3. Movers", ""]
    if not inp.field:
        lines += ["Nothing to compare: no forecast.", ""]
    elif inp.previous_date is None:
        lines += ["No earlier brief to compare against yet; movers start next week.", ""]
    else:
        mv = movers(inp.field, inp.previous_field)
        lead = (f"Compared with the brief for the week of {inp.previous_date.isoformat()}, "
                f"archetypes whose forecast share moved by more than {MOVER_POINTS:g} points")
        if not mv:
            lines += [f"{lead}: none.", ""]
        else:
            lines += [f"{lead}:", ""]
            lines += _table(["Archetype", "Now", "Then", "Change"],
                            [[m["archetype"], _pct(m["now"]), _pct(m["before"]),
                              _pts(m["delta"])] for m in mv], "lrrr")
            lines.append("")

    # 4. Best positioned
    lines += ["## 4. Best-positioned decks", ""]
    if not inp.position:
        lines += ["No position table yet.", ""]
    else:
        best = best_positioned(inp.position)
        lines.append(f"{position_explainer()} {SATURATION_NOTE}")
        lines.append("")
        if best:
            lines += _table(["Archetype", "Expected WR", "Favored up to", "Forecast share",
                             "Coverage", "Matches"],
                            [[p["archetype"], _pct(p["expected_wr"]), _saturation(p),
                              _pct(p["forecast_share"]), _pct(p["matchup_coverage"], 0),
                              str(p["matches"])] for p in best], "lrrrrr")
        else:
            lines.append(f"No deck reaches {MIN_COVERAGE:.0%} coverage.")
        lines.append("")
        why = [w for w in (driver_line(p["archetype"],
                                       drivers(inp.field, inp.matchups_now, p["archetype"]))
                           for p in best) if w]
        if why:
            lines += [DRIVERS_NOTE, "", *(f"- {w}" for w in why), ""]
        up = underplayed(inp.position)
        if up:
            lines.append(f"Underplayed (forecast share under {UNDERPLAYED_SHARE:.0%} but expected "
                         f"win rate over {UNDERPLAYED_WR:.0%}): "
                         + "; ".join(f"**{p['archetype']}** ({_pct(p['expected_wr'])} on "
                                     f"{_pct(p['forecast_share'])} of the field, "
                                     f"{p['matches']} matches)" for p in up) + ".")
        else:
            lines.append(f"No underplayed deck (forecast share under {UNDERPLAYED_SHARE:.0%} "
                         f"with expected win rate over {UNDERPLAYED_WR:.0%}).")
        lines.append("")

    # 5. Matrix changes
    lines += ["## 5. Matrix changes", ""]
    if not inp.matchups_now:
        lines += ["No matchup matrix available.", ""]
    else:
        lines.append(f"{inp.new_mtgo_matches} new MTGO top-8 bracket matches this week "
                     "(they count toward win rates, never toward meta share).")
        lines.append("")
        sw = swings(inp.matchups_now, inp.matchups_before)
        lead = (f"Matchups with at least {SWING_MIN_MATCHES} matches whose shrunk win rate moved "
                f"{SWING_POINTS:g} points or more once this week's matches were added")
        if not sw:
            lines += [f"{lead}: none.", ""]
        else:
            lines += [f"{lead}:", ""]
            lines += _table(["Matchup", "Now", "Before", "Change", "Matches (new)"],
                            [[f"{s['archetype']} vs {s['opponent']}", _pct(s["now"]),
                              _pct(s["before"]), _pts(s["delta"]),
                              f"{s['matches']} (+{s['new_matches']})"] for s in sw[:10]],
                            "lrrrr")
            lines.append("")

    # 6. Data notes
    lines += ["## 6. Data notes", ""]
    delta = inp.paper_lists_this - inp.paper_lists_last
    lines.append(f"Paper: {inp.paper_lists_this} usable Melee lists from "
                 f"{len(inp.paper_events_this)} event(s) this week, against "
                 f"{inp.paper_lists_last} last week ({delta:+d}). "
                 f"MTGO: {inp.mtgo_events_this} event(s) fetched with {inp.mtgo_lists_this} lists.")
    lines.append("")
    dark = paper_dark_line(inp.paper_dark)
    if dark:
        lines += [dark, ""]
    if inp.paper_events_this:
        rows = []
        for e in inp.paper_events_this:
            modern, known = e.get("modern") or 0, e.get("known") or 0
            share = known / modern if modern else None
            flags = []
            if share is not None and share < LOW_KNOWN_SHARE:
                flags.append("lists mostly unpublished")
            if e.get("missing"):
                flags.append(f"{e['missing']} decklist page(s) missing from bronze")
            if e.get("empty_lists"):
                flags.append(f"{e['empty_lists']} empty list(s)")
            rows.append([e["start"], str(e["name"])[:48], str(e.get("players") or ""),
                         str(e.get("lists") or 0), _pct(share, 0), "; ".join(flags)])
        lines += _table(["Date", "Event", "Players", "Lists", "Both decks known", "Flags"],
                        rows, "llrrrl")
        lines.append("")
        lines.append(f"\"Both decks known\" is the share of Modern Swiss matches where both "
                     f"decklists are published; under {LOW_KNOWN_SHARE:.0%} is flagged.")
        lines.append("")

    payload = {"target_week": inp.target_week.isoformat(), "generated": inp.today.isoformat(),
               "model": inp.model, "period": inp.period,
               "field": {f["archetype"]: round(f["share"], 6) for f in inp.field}}
    lines.append(f"<!-- {MARKER} {json.dumps(payload, sort_keys=True)} -->")
    return "\n".join(lines) + "\n"


def _period_line(period: str | None) -> str:
    """Which rules file the matrix and the forecast's positioning are pooled under."""
    if not period:
        return ("_Rules period: none yet (no classified paper lists; the matrix and forecast "
                "have nothing to pool)._")
    return (f"_Rules period: **{period}** (`config/archetypes/modern-{period}.yml`) — the "
            f"matchups and positioning below count only matches from this period._")


SHRINKAGE = ("Matchup win rates are *shrunk*: pulled toward 50% by ten imaginary even matches, "
             "so a 3–0 record doesn't read as 100%.")   # the one shrinkage sentence (brief, page)


def position_explainer() -> str:
    """Expected win rate, shrinkage and coverage in one paragraph (brief and HTML report)."""
    return ("Expected win rate = the deck's matchup win rates weighted by the forecast field "
            f"(a mirror counts 50%). {SHRINKAGE} Coverage is how much "
            f"of the forecast field the deck has a known matchup against; decks below "
            f"{MIN_COVERAGE:.0%} coverage are left out.")


def _backtest_sentence(inp: BriefInputs) -> str:
    bt = inp.backtest
    if not bt or inp.model not in bt:
        return "It was not chosen by backtest (not enough paper history yet)."
    chosen, base = bt[inp.model], bt.get(BASELINE_MODEL)
    s = (f"Chosen by backtest over {chosen['weeks']} past paper week(s): its log-loss was "
         f"{chosen['log_loss']:.3f}")
    if base and BASELINE_MODEL != inp.model:
        s += f" against {base['log_loss']:.3f} for the paper-only baseline (`{BASELINE_MODEL}`)"
    s += (". Log-loss measures how surprised the model was by the lists that actually showed up "
          "(lower is better; 0 would mean it called every list).")
    return s


def _num(x: float | None, digits: int = 3) -> str:
    return "–" if x is None else f"{x:.{digits}f}"


TRACK_RECORD_EMPTY = ("No real weekend has been forecast and scored yet; the backtest numbers "
                      "above are the only evidence.")   # the honesty line (brief and HTML report)


def track_record_sentence(rec: dict) -> str:
    """The one-sentence record from ``track_record(scores)`` (brief and HTML report)."""
    n, m, k = rec["scored"], rec["with_baseline"], rec["beat"]
    s = (f"{n} real weekend{'s' if n != 1 else ''} forecast and scored so far; the forecast "
         f"beat the naive \"same as last paper week\" guess in {k} of ")
    return s + ("them." if m == n
                else f"the {m} that had an earlier paper week to compare against.")


def track_record_explainer() -> str:
    """Log-loss, TVD and "naive" in one paragraph (brief and HTML report)."""
    return ("Each forecast here was written before its weekend and scored once that weekend's "
            "paper lists were in. Log-loss is how surprised the forecast was by the lists that "
            "showed up (lower is better); TVD (total variation distance) is the share of the "
            "field the forecast put on the wrong decks (0 = every share exactly right, 1 = "
            "nothing right). \"Naive\" is the last paper week known when the forecast was "
            "written, carried forward unchanged.")


def _track_record_lines(scores: list[dict], rows: int = TRACK_RECORD_ROWS) -> list[str]:
    """Section 2: how the forecasts written before past weekends did against them.

    The backtest in section 1 is in-sample (pretend-forecasts for past weeks, made today);
    this is the out-of-sample record, and until a real weekend has been scored it says so
    in one line rather than dressing the backtest up as evidence."""
    if not scores:
        return [TRACK_RECORD_EMPTY, ""]
    lines = [track_record_sentence(track_record(scores)), "", track_record_explainer(), ""]
    shown = scores[-rows:]
    if len(scores) > rows:
        lines += [f"Last {rows} scored weekends:", ""]
    lines += _table(["Target week", "Model", "Paper lists", "Log-loss (forecast / naive)",
                     "TVD (forecast / naive)"],
                    [[str(r["target_week"]), f"`{r['model']}`" if r.get("model") else "–",
                      str(r.get("forecast_lists") or 0),
                      f"{_num(r['log_loss'])} / {_num(r.get('baseline_log_loss'))}",
                      f"{_num(r['tvd'])} / {_num(r.get('baseline_tvd'))}"] for r in shown],
                    "llrrr")
    lines.append("")
    return lines


# -- output ------------------------------------------------------------------

def write(text: str, target_week: date, data_root: Path,
          html: str | None = None) -> dict[str, Path]:
    """Write ``brief-<week>.md`` + ``brief.md`` and, when ``html`` is given, the same pair
    as ``report-<week>.html`` + ``report.html`` (see ``report_html.py``), all atomically."""
    out = brief_root(data_root)
    out.mkdir(parents=True, exist_ok=True)
    dated = out / f"brief-{target_week.isoformat()}.md"
    latest = out / "brief.md"
    written = {"dated": dated, "latest": latest}
    if html is not None:
        written["html_dated"] = out / f"report-{target_week.isoformat()}.html"
        written["html_latest"] = out / REPORT_HTML
    for key, p in written.items():
        tmp = p.with_name(p.name + ".tmp")
        tmp.write_text(html if key.startswith("html") else text, encoding="utf-8")
        tmp.replace(p)
    return written


def latest(data_root: Path) -> str | None:
    p = brief_root(data_root) / "brief.md"
    return p.read_text(encoding="utf-8") if p.exists() else None


def latest_report_path(data_root: Path) -> Path | None:
    """The latest HTML report's local path, or None when none has been written or synced."""
    p = brief_root(data_root) / REPORT_HTML
    return p if p.exists() else None


def past_weeks(data_root: Path) -> list[date]:
    """The target weeks of the dated HTML reports present in the brief directory
    (``report-<week>.html``), newest first; the page's "Past weeks" list (#66)."""
    out = brief_root(data_root)
    if not out.is_dir():
        return []
    weeks = []
    for p in out.glob("report-*.html"):
        try:
            weeks.append(date.fromisoformat(p.name[len("report-"):-len(".html")]))
        except ValueError:
            continue
    return sorted(weeks, reverse=True)


def run(data_root: Path, today: date | None = None,
        config_dir: Path | None = RULES_DIR, *,
        generated_at: datetime | None = None,
        env: Mapping[str, str] | None = None) -> tuple[str, BriefInputs]:
    inp = load_inputs(data_root, today, config_dir, generated_at=generated_at, env=env)
    return render(inp), inp
