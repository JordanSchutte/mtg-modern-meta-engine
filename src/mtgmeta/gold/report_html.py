"""The weekly brief as one self-contained HTML page ("a page to look at").

Rendered from the same ``BriefInputs`` the markdown brief is rendered from, so
the two can never disagree: there is no markdown-to-HTML step, the numbers are
read from the dataclass and the pure pieces in ``brief.py`` (movers, best
positioned, underplayed, swings, the track record, the model, backtest, paper
status and track record sentences, the paper-dark line, the trust lines and
"what changed") are reused. Under the title sits the trust header (#67): one
compact strip saying when the data was built and by which run, the rules
period, the paper and MTGO data in the current period and how dense the matrix
is, with a "Paper dark — MTGO only" badge when the forecast has no paper in the
period. The "Data as of" stamp is a ``<time datetime="…Z">`` (#75): on load the
behaviour script compares it with the reader's clock and, when the page is
older than ``STALE_AFTER_HOURS`` (36), inserts one "Out of date" line under the
strip naming its age and the weekend the forecast is for; younger, without
JavaScript, or without a clock time (a replayed brief has no ``<time>``), the
page is unchanged. Then "What changed since last week" as the first content block.
Sections follow the brief's order and numbering (1 forecast field, 2 track
record, 3 movers, 4 position); the page adds the matchup heatmap as section 5,
so matrix changes and data notes are 6 and 7 here.

Everything is inline — CSS in a ``<style>`` block, no fonts, no images, no
external reference of any kind, and exactly two inline ``<script>`` tags (the
"Your deck" data blob and its behaviour, see below, which also carries the
out-of-date check; nothing is ever fetched) —
because the file is opened from disk (``file://``) after
``scripts/sync_local.py`` and is served as-is by GitHub Pages from the
``reports`` branch (#66), where nothing else may load. The only other links are
the "Past weeks" list's sibling-relative ones (``report-<week>.html``) and the
footer's three repository links. Written next to the markdown as
``gold/melee/brief/report-<target_week>.html`` and ``report.html`` (always the
latest) by ``brief.write``.

"Your deck" (#68) sits between the position table and the heatmap: a
``<select>`` of every positioned archetype and, for the chosen one, a one-line
summary (forecast share, expected win rate, saturation, coverage), its
matchups sorted by the opponent's forecast share with a plain-words verdict
per row, and, side by side, "What beats you" and "What carries you" (#77) — the
three most negative and the three most positive contributions from
``forecast.drivers`` (forecast share × (win rate − 50%), the same split the
brief and ``recommend()`` print), among matchups with at least
``DECK_MIN_MATCHES`` matches, computed in Python and embedded in the blob.
The default deck (the best positioned with ≥ 90% coverage, else the largest
forecast share) is rendered here in Python, so the section reads
without JavaScript; one inline script (no library) re-renders the same markup
from the JSON blob (``<script type="application/json" id="mtgmeta-data">``:
the position rows with their drivers, the field shares and the period's matchup
rows) when the select changes, and keeps the choice in the URL hash
(``#deck=<name>``) so a link can be shared. The browser computes nothing
statistical — sorting and the verdict thresholds only — and the Python renderer
and the script build the same strings, which the tests compare. The position
table's "Edge from" column names each deck's largest positive driver, from the
same helper.

Layout: single column that reads on a phone, tables scroll horizontally when
they must, light and dark through ``prefers-color-scheme``. Share bars are
plain ``<div>`` widths on one hue and one scale per table, with the value
printed beside each bar in text (never only as a bar).

The matchup matrix is an inline ``<svg>`` (no chart library): the top
``MATRIX_TOP`` archetypes by forecast share, row vs column, cell colour = shrunk
match win rate on a diverging blue (row favoured) / orange (row unfavoured)
scale around a neutral grey 50%, in 5-point bands. Every cell prints its rate
and match count; cells under ``MATRIX_MIN_MATCHES`` are hatched so "no data"
never looks like "even"; the diagonal (mirrors) is neutral. Each cell carries a
``<title>`` with the raw record and the paper / MTGO split.

The bottom of the page (#69) is for a reader who wants to know whether to
trust it: *Method* — six short paragraphs in the brief's voice (sources, deck
naming, the matrix, the forecast, positioning, the track record), built from
the brief's own explainer helpers so the wording cannot drift from the
markdown — then a *Glossary* of every statistical term the page uses, one
sentence each, and the footer. The footer carries the data credit and the
page's only three links out, all to the repository on GitHub (``REPO_URL``):
feedback (an issue form, ``.github/ISSUE_TEMPLATE/feedback.yml``), the code,
and the design record. Nothing else external, no tracking; the tests allow
exactly that one URL prefix and the two inline scripts.
"""

from __future__ import annotations

import json
import re
from datetime import UTC, date, timedelta
from html import escape

from mtgmeta.gold import brief as b
from mtgmeta.gold.brief import BriefInputs
from mtgmeta.gold.forecast import MIN_PAPER_LISTS, drivers, format_saturation
from mtgmeta.silver.impute import DEFAULT_WINDOW_DAYS

REPO_URL = "https://github.com/JordanSchutte/mtg-modern-meta-engine"   # the only host linked
FEEDBACK_URL = f"{REPO_URL}/issues/new?template=feedback.yml"
DESIGN_RECORD_URL = f"{REPO_URL}/blob/main/docs/architecture.md"
TOP_FIELD = 12           # same cut as the markdown brief's forecast table
TOP_SWINGS = 10
MATRIX_TOP = 12          # archetypes on each axis of the heatmap (the matrix() tool's default)
MATRIX_MIN_MATCHES = 20  # under this a cell is "no data", hatched (the matrix() tool's floor)
HEAT_BAND = 0.05         # width of one colour band; the neutral band is 50% ± half of it
HEAT_STEPS = 4           # bands per side: 4 x 5 points, so >= 67.5% / <= 32.5% is the pole
PAST_WEEKS = 8           # dated reports linked from the "Past weeks" list (#66)
DECK_MIN_MATCHES = 10    # "Your deck" (#68): under this a matchup is "too few matches"
DECK_FAVORABLE = 0.55    # shrunk win rate at or above this is "favorable" ...
DECK_UNFAVORABLE = 0.45  # ... at or below this "unfavorable"; between, "even"
DRIVERS_TOP = 3          # opponents named under "What beats you" / "What carries you"
DATA_ID = "mtgmeta-data"  # id of the JSON blob the deck view reads
STALE_AFTER_HOURS = 36   # #75: older than this (three missed twice-daily runs) = out of date

# One hue for every bar (the dataviz palette's sequential blue, stepped per mode).
# Heatmap: diverging blue <-> grey <-> orange, four OKLab steps per arm from the
# neutral toward the palette's blue (#257de0) and orange (#f47230); each step keeps
# the text ink at >= 5:1 (light) / >= 4.8:1 (dark), so the value stays readable on
# every cell. Dark mode is its own set of steps against the dark surface, not a flip.
CSS = """
:root {
  color-scheme: light;
  --bg: #ffffff; --surface: #f4f4f4; --text: #191919; --muted: #666666;
  --line: #dddddd; --bar: #257de0; --track: #e6e6e6; --code: #f0f0f0;
  --h0: #efefef; --hatch: #9a9a9a;
  --hp1: #c5d9f4; --hp2: #9ac3f6; --hp3: #6fabf8; --hp4: #3d93f8;
  --hn1: #f2cfc0; --hn2: #f1ae91; --hn3: #ed8b60; --hn4: #e76620;
  --badge: #ed8b60; --badge-ink: #191919;
}
@media (prefers-color-scheme: dark) {
  :root {
    color-scheme: dark;
    --bg: #191919; --surface: #222222; --text: #efefef; --muted: #9c9c9c;
    --line: #3a3a3a; --bar: #338ced; --track: #2e2e2e; --code: #2a2a2a;
    --h0: #383838; --hatch: #6a6a6a;
    --hp1: #34455b; --hp2: #2d517e; --hp3: #205ca2; --hp4: #0067c8;
    --hn1: #583c30; --hn2: #773e24; --hn3: #963d08; --hn4: #b63800;
    --badge: #e76620; --badge-ink: #191919;
  }
}
* { box-sizing: border-box; }
html { -webkit-text-size-adjust: 100%; }
body {
  margin: 0; padding: 16px; background: var(--bg); color: var(--text);
  font: 16px/1.5 system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
}
main { max-width: 56rem; margin: 0 auto; }
h1 { font-size: 1.6rem; line-height: 1.2; margin: 0 0 .25rem; }
h2 { font-size: 1.15rem; margin: 2rem 0 .5rem; padding-top: .75rem;
     border-top: 1px solid var(--line); }
p { margin: .5rem 0; }
.muted { color: var(--muted); }
small, .small { font-size: .875rem; }
code { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: .9em;
       background: var(--code); padding: 0 .3em; border-radius: 3px; }
.scroll { overflow-x: auto; -webkit-overflow-scrolling: touch; margin: .75rem 0; }
table { border-collapse: collapse; width: 100%; font-size: .9375rem;
        font-variant-numeric: tabular-nums; }
th, td { padding: .35rem .6rem; text-align: left; vertical-align: middle; white-space: nowrap;
         border-bottom: 1px solid var(--line); }
th { font-weight: 600; color: var(--muted); font-size: .8125rem; text-transform: uppercase;
     letter-spacing: .02em; }
td.n, th.n { text-align: right; }
td.wrap { white-space: normal; min-width: 12rem; }
tr.low td { color: var(--muted); }
tr.low td.archetype { font-style: italic; }
.share { display: flex; align-items: center; gap: .5rem; justify-content: flex-end;
         min-width: 9rem; }
.share .v { min-width: 3.4em; text-align: right; }
.bar { flex: 0 0 6rem; height: 10px; background: var(--track); border-radius: 0 4px 4px 0;
       overflow: hidden; }
.bar .fill { height: 100%; background: var(--bar); border-radius: 0 4px 4px 0; }
tr.low .bar .fill { opacity: .45; }
ul { padding-left: 1.2rem; }
.past-weeks a { color: var(--bar); }
ul.trust { list-style: none; margin: .75rem 0 0; padding: .6rem .9rem; background: var(--surface);
           border: 1px solid var(--line); border-radius: 6px; font-size: .9375rem; }
ul.trust li { margin: .15rem 0; }
ul.trust li + li { border-top: 1px solid var(--line); padding-top: .15rem; }
ul.trust b { font-weight: 600; }
p.stale { margin: .5rem 0 0; }
p.stale .badge { margin-left: 0; }
.badge { display: inline-block; margin-left: .35em; padding: 0 .55em; border-radius: 999px;
         background: var(--badge); color: var(--badge-ink); font-weight: 600; font-size: .8125rem;
         line-height: 1.5; white-space: nowrap; }
section.changed { margin: 1.25rem 0 0; }
section.changed h2 { margin-top: 0; border-top: 0; padding-top: 0; }
section.changed ul { margin: .25rem 0; }
section.deck h3 { font-size: 1rem; margin: 1.25rem 0 .25rem; }
section.deck p.pick { display: flex; flex-wrap: wrap; align-items: center; gap: .5rem .75rem;
                      margin: .75rem 0; }
section.deck label { font-weight: 600; }
section.deck select { font: inherit; color: var(--text); background: var(--surface);
                      border: 1px solid var(--line); border-radius: 6px; padding: .35rem .6rem;
                      max-width: 100%; }
section.deck p.summary { padding: .6rem .9rem; background: var(--surface);
                         border: 1px solid var(--line); border-radius: 6px; }
section.deck p.summary strong { font-size: 1.1rem; }
section.deck td.verdict .sw { display: inline-block; width: .7em; height: .7em;
                              border-radius: 50%; margin-right: .4em; vertical-align: -0.05em; }
section.deck tr.thin td { color: var(--muted); }
section.deck td small { color: var(--muted); }
section.deck ol.beats { padding-left: 1.4rem; margin: .25rem 0; }
section.deck ol.beats li { margin: .2rem 0; }
section.deck div.drivers { display: grid; gap: 0 1.5rem;
  grid-template-columns: repeat(auto-fit, minmax(16rem, 1fr)); }
footer { margin-top: 2.5rem; padding-top: .75rem; border-top: 1px solid var(--line);
         color: var(--muted); font-size: .875rem; }
footer dl { display: grid; grid-template-columns: max-content 1fr; gap: .15rem 1rem;
            margin: .5rem 0 0; }
footer dt { font-weight: 600; }
footer dd { margin: 0; }
footer ul.links { display: flex; flex-wrap: wrap; gap: .25rem 1.25rem; margin: .75rem 0 .5rem;
                  padding: 0; list-style: none; }
footer a { color: var(--bar); }
section.method p { max-width: 42rem; }
dl.glossary { margin: .5rem 0 0; }
dl.glossary dt { font-weight: 600; margin-top: .6rem; }
dl.glossary dd { margin: .1rem 0 0; max-width: 42rem; }
svg.heat { display: block; font-family: inherit; }
svg.heat text { fill: var(--text); font-size: 12px; }
svg.heat text.n { font-size: 10px; opacity: .8; }
svg.heat text.col { font-size: 11px; }
svg.heat .cell rect { rx: 2px; }
svg.heat .cell:hover rect { stroke: var(--text); stroke-width: 1.5px; }
svg.heat .hatch-bg { fill: var(--track); }
svg.heat .hatch-line { stroke: var(--hatch); stroke-width: 1.5px; }
svg.heat .nodata rect { fill: url(#nodata-hatch); }
svg.heat .mirror rect { fill: var(--h0); }
svg.heat .nodata text, svg.heat .mirror text { fill: var(--muted); }
.sw.nodata { background: repeating-linear-gradient(45deg, var(--track) 0 3px,
             var(--hatch) 3px 4.5px); }
.c-0 { fill: var(--h0); background: var(--h0); }
.c-p1 { fill: var(--hp1); background: var(--hp1); }
.c-p2 { fill: var(--hp2); background: var(--hp2); }
.c-p3 { fill: var(--hp3); background: var(--hp3); }
.c-p4 { fill: var(--hp4); background: var(--hp4); }
.c-n1 { fill: var(--hn1); background: var(--hn1); }
.c-n2 { fill: var(--hn2); background: var(--hn2); }
.c-n3 { fill: var(--hn3); background: var(--hn3); }
.c-n4 { fill: var(--hn4); background: var(--hn4); }
.legend { display: flex; flex-wrap: wrap; gap: .5rem 1rem; align-items: flex-end;
          margin: .5rem 0; font-size: .8125rem; color: var(--muted); }
.legend .scale { display: flex; flex-wrap: wrap; gap: 2px; align-items: flex-end; }
.legend .step { display: flex; flex-direction: column; align-items: center; gap: .15rem;
                min-width: 3.1rem; }
.legend .sw { display: block; width: 100%; height: 14px; border-radius: 2px; }
.legend .one { display: flex; align-items: center; gap: .35rem; }
.legend .one .sw { width: 1.6rem; }
"""


# -- small helpers ---------------------------------------------------------------

def _t(text: str) -> str:
    """Escape a sentence shared with the markdown brief, then turn its `code` and
    *emphasis* spans into <code> and <em> (the only two inline marks those sentences use)."""
    out = re.sub(r"`([^`]+)`", r"<code>\1</code>", escape(text, quote=False))
    return re.sub(r"\*([^*]+)\*", r"<em>\1</em>", out)


def _pct(x: float | None, digits: int = 1) -> str:
    return b._pct(x, digits)


def _share_cell(x: float | None, scale: float) -> str:
    """A right-aligned value with a bar beside it; the bar's width is x / scale."""
    if x is None or scale <= 0:
        return f'<td class="n"><span class="share"><span class="v">{_pct(x)}</span></span></td>'
    width = max(0.0, min(100.0, x / scale * 100))
    return (f'<td class="n"><span class="share"><span class="bar" aria-hidden="true">'
            f'<span class="fill" style="display:block;width:{width:.1f}%"></span></span>'
            f'<span class="v">{_pct(x)}</span></span></td>')


def _table(header: list[tuple[str, str]], rows: list[tuple[list[str], str]],
           summary: str) -> str:
    """header: (label, class); rows: (cells already rendered as <td>, row class)."""
    head = "".join(f'<th class="{cls}" scope="col">{escape(lbl)}</th>' for lbl, cls in header)
    body = "".join(f'<tr class="{cls}">' + "".join(cells) + "</tr>" for cells, cls in rows)
    return (f'<div class="scroll"><table aria-label="{escape(summary)}">'
            f"<thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>")


def _td(text: str, cls: str = "") -> str:
    return f'<td class="{cls}">{escape(text)}</td>' if cls else f"<td>{escape(text)}</td>"


# -- sections ----------------------------------------------------------------------

def _header(inp: BriefInputs) -> list[str]:
    """Title, the one-line provenance, and the trust strip; the rules period lives in the
    strip (it used to be a paragraph of its own here)."""
    return [f"<h1>Modern meta brief — week of {inp.target_week.isoformat()}</h1>",
            f'<p class="muted small">Generated {inp.today.isoformat()} from the gold tables. '
            f'“This week” below is {inp.since.isoformat()} to {inp.today.isoformat()}. The '
            "matchups and positioning below count only matches from the rules period.</p>",
            _trust_strip(inp)]


def _trust_strip(inp: BriefInputs) -> str:
    """The trust header (#67): the brief's ``trust_lines`` as one compact strip under the
    title, label in bold, one line each; the paper line carries the paper-dark badge
    (page-only styling of ``brief.paper_dark``) when the forecast has no paper in the
    current rules period."""
    items = []
    for key, label, text in b.trust_lines(inp):
        badge = (f'<span class="badge">{escape(b.PAPER_DARK_BADGE)}</span>'
                 if key == "paper" and b.paper_dark(inp) else "")
        body = _t(text)
        if key == "as_of" and inp.generated_at is not None:
            stamp = escape(b.data_as_of(inp), quote=False)
            body = body.replace(stamp, _time_tag(inp, stamp), 1)
        items.append(f'<li class="{key}"><b>{escape(label)}:</b> {body}{badge}</li>')
    return '<ul class="trust" aria-label="Data behind this brief">' + "".join(items) + "</ul>"


def build_time_iso(inp: BriefInputs) -> str | None:
    """``BriefInputs.generated_at`` as ISO-8601 UTC (``2026-12-20T20:17:00Z``), the
    machine-readable build time the staleness check reads (#75); None without a clock time
    (a replayed ``--today`` brief). A naive stamp is UTC, as in ``brief.data_as_of``."""
    if inp.generated_at is None:
        return None
    g = inp.generated_at
    stamp = g.astimezone(UTC) if g.tzinfo else g
    return stamp.strftime("%Y-%m-%dT%H:%M:%SZ")


def _time_tag(inp: BriefInputs, text: str) -> str:
    """The visible "Data as of" stamp wrapped in ``<time>`` (#75); ``data-weekend`` is the
    forecast's Saturday, which the out-of-date notice names."""
    weekend = (inp.target_week + timedelta(days=5)).isoformat()
    return (f'<time datetime="{build_time_iso(inp)}" data-weekend="{weekend}">'
            f"{text}</time>")


def _what_changed(inp: BriefInputs) -> list[str]:
    """The first content block (#67): the brief's ``what_changed`` bullets, or its one
    sentence when nothing moved."""
    changed = b.what_changed(inp)
    body = ("<ul>" + "".join(f"<li>{_t(c)}</li>" for c in changed) + "</ul>" if changed
            else f"<p>{_t(b.nothing_changed(inp))}</p>")
    return ['<section class="changed">', "<h2>What changed since last week</h2>", body,
            "</section>"]


def _forecast_field(inp: BriefInputs, field: list[dict]) -> list[str]:
    saturday = inp.target_week + timedelta(days=5)
    out = [f"<h2>1. Forecast field for the weekend of {saturday.isoformat()}</h2>"]
    if not field:
        out.append("<p>No forecast has been built yet "
                   "(<code>gold/melee/forecast/field_forecast.parquet</code> is missing).</p>")
        return out
    out.append(f"<p>Model: <code>{escape(str(inp.model))}</code> — "
               f"{_t(b.describe_model(inp.model))}. {_t(b._backtest_sentence(inp))}</p>")
    status = b.paper_status_sentence(inp)
    if status:
        out.append(f"<p>{_t(status)}</p>")
    shown = field[:TOP_FIELD]
    scale = max((v for f in shown for v in (f.get("share"), f.get("paper_recent"),
                                              f.get("mtgo_recent")) if v is not None), default=0)
    rows = [([_td(f["archetype"], "archetype"), _share_cell(f.get("share"), scale),
              _share_cell(f.get("paper_recent"), scale), _share_cell(f.get("mtgo_recent"), scale)],
             "") for f in shown]
    out.append(_table([("Archetype", ""), ("Forecast share", "n"), ("Paper, last 2 wks", "n"),
                       ("MTGO, last 2 wks", "n")], rows, "Forecast field"))
    out.append('<p class="muted small">Bars share one scale across the three columns, so a '
               'longer bar is a larger share wherever it sits.</p>')
    return out


def _track_record(scores: list[dict], rows: int = b.TRACK_RECORD_ROWS) -> list[str]:
    """Section 2: the out-of-sample record, from the same scores rows and the same sentences
    as the markdown brief; with nothing scored yet, the brief's one honesty line, no table."""
    out = ["<h2>2. Track record</h2>"]
    if not scores:
        out.append(f"<p>{_t(b.TRACK_RECORD_EMPTY)}</p>")
        return out
    out.append(f"<p>{_t(b.track_record_sentence(b.track_record(scores)))}</p>")
    out.append(f'<p class="muted small">{_t(b.track_record_explainer())}</p>')
    shown = scores[-rows:]
    if len(scores) > rows:
        out.append(f"<p>Last {rows} scored weekends:</p>")
    table_rows = []
    for r in shown:
        model = (f'<td class="archetype"><code>{escape(str(r["model"]))}</code></td>'
                 if r.get("model") else _td("–", "archetype"))
        table_rows.append(([_td(str(r["target_week"])), model,
                            _td(str(r.get("forecast_lists") or 0), "n"),
                            _td(f"{b._num(r['log_loss'])} / {b._num(r.get('baseline_log_loss'))}",
                                "n"),
                            _td(f"{b._num(r['tvd'])} / {b._num(r.get('baseline_tvd'))}", "n")],
                           ""))
    out.append(_table([("Target week", ""), ("Model", ""), ("Paper lists", "n"),
                       ("Log-loss (forecast / naive)", "n"), ("TVD (forecast / naive)", "n")],
                      table_rows, "Track record"))
    return out


def _movers(inp: BriefInputs, field: list[dict]) -> list[str]:
    out = ["<h2>3. Movers</h2>"]
    if not field:
        out.append("<p>Nothing to compare: no forecast.</p>")
    elif inp.previous_date is None:
        out.append("<p>No earlier brief to compare against yet; movers start next week.</p>")
    else:
        mv = b.movers(field, inp.previous_field)
        lead = (f"Compared with the brief for the week of {inp.previous_date.isoformat()}, "
                f"archetypes whose forecast share moved by more than {b.MOVER_POINTS:g} points")
        if not mv:
            out.append(f"<p>{lead}: none.</p>")
        else:
            out.append(f"<p>{lead}:</p>")
            rows = [([_td(m["archetype"], "archetype"), _td(_pct(m["now"]), "n"),
                      _td(_pct(m["before"]), "n"), _td(b._pts(m["delta"]), "n")], "") for m in mv]
            out.append(_table([("Archetype", ""), ("Now", "n"), ("Then", "n"), ("Change", "n")],
                              rows, "Movers"))
    return out


def _edge_from(drv: dict[str, list[dict]]) -> str:
    """The "Edge from" cell (#77): the largest positive driver, ``Energy +1.4``, or a dash."""
    pos = drv["positive"]
    return f'{pos[0]["opponent"]} +{pos[0]["points"]:.1f}' if pos else "—"


def _position(position: list[dict], field: list[dict], matchups: list[dict]) -> list[str]:
    out = ["<h2>4. Position against the forecast field</h2>"]
    if not position:
        out.append("<p>No position table yet.</p>")
        return out
    out.append(f"<p>{_t(b.position_explainer())} {_t(b.SATURATION_NOTE)} Here every deck is "
               f"listed; rows under {b.MIN_COVERAGE:.0%} coverage are greyed rather than left "
               "out, because their expected win rate rests on too little of the field to rank "
               "by.</p>")
    best = {p["archetype"] for p in b.best_positioned(position)}
    rows = []
    for p in sorted(position, key=lambda r: -r["expected_wr"]):
        low = (p.get("matchup_coverage") or 0) < b.MIN_COVERAGE
        name = p["archetype"] + (" ★" if p["archetype"] in best else "")
        drv = deck_drivers(field, matchups, p["archetype"])
        rows.append(([_td(name, "archetype"), _td(_pct(p["expected_wr"]), "n"),
                      _td(_edge_from(drv), "archetype"), _td(b._saturation(p), "n"),
                      _td(_pct(p.get("matchup_coverage"), 0), "n"),
                      _td(_pct(p.get("forecast_share")), "n"),
                      _td(str(p.get("matches") or 0), "n")],
                     "low" if low else ""))
    out.append(_table([("Archetype", ""), ("Expected WR", "n"), ("Edge from", ""),
                       ("Favored up to", "n"),
                       ("Coverage", "n"), ("Forecast share", "n"), ("Matches", "n")], rows,
                      "Position"))
    out.append(f'<p class="muted small">★ = among the {b.TOP_POSITIONED} best-positioned decks '
               f"with at least {b.MIN_COVERAGE:.0%} coverage (the markdown brief's table). "
               "<em>Edge from</em>: the matchup that adds the most to the deck's expected win "
               f"rate, in points, among those with at least {DECK_MIN_MATCHES} matches (see "
               "“What carries you” under Your deck).</p>")
    up = b.underplayed(position)
    if up:
        out.append(f"<p>Underplayed (forecast share under {b.UNDERPLAYED_SHARE:.0%} but expected "
                   f"win rate over {b.UNDERPLAYED_WR:.0%}): "
                   + "; ".join(f"<strong>{escape(p['archetype'])}</strong> "
                               f"({_pct(p['expected_wr'])} on {_pct(p['forecast_share'])} of the "
                               f"field, {p['matches']} matches)" for p in up) + ".</p>")
    else:
        out.append(f"<p>No underplayed deck (forecast share under {b.UNDERPLAYED_SHARE:.0%} "
                   f"with expected win rate over {b.UNDERPLAYED_WR:.0%}).</p>")
    return out


# -- "Your deck" (#68) ---------------------------------------------------------------
#
# Two renderers build the same markup for one deck: ``deck_view`` here (the default deck,
# so the page reads without JavaScript) and ``render`` in DECK_SCRIPT (any deck, from the
# JSON blob). Keep them in step line for line — the tests compare them.

def default_deck(position: list[dict]) -> str | None:
    """The deck shown before anyone picks: the best positioned with ≥ 90% coverage (the
    brief's ★ set, first row), else the largest forecast share; None with no position."""
    best = b.best_positioned(position)
    if best:
        return best[0]["archetype"]
    if not position:
        return None
    return max(position, key=lambda p: (p.get("forecast_share") or 0, p["archetype"]))["archetype"]


def deck_drivers(field: list[dict], matchups: list[dict], deck: str) -> dict[str, list[dict]]:
    """``forecast.drivers`` as the page shows it (#77): the top ``DRIVERS_TOP`` each side
    among matchups with at least ``DECK_MIN_MATCHES`` matches, ``points`` rounded to the
    0.1 the page (and the brief) prints, so the Python renderer, the script and the
    position table all read one set of numbers."""
    drv = drivers(field, matchups, deck, top=DRIVERS_TOP, min_matches=DECK_MIN_MATCHES)
    return {side: [{"opponent": d["opponent"], "share": d["share"], "win_rate": d["win_rate"],
                    "matches": int(d["matches"]), "points": round(d["points"], 1)}
                   for d in drv[side]] for side in ("positive", "negative")}


def deck_data(position: list[dict], field: list[dict], matchups: list[dict]) -> dict:
    """What the blob carries: one entry per positioned archetype (forecast share, expected
    win rate, coverage, saturation, matches, and its ``drivers`` from ``deck_drivers``),
    the field's shares, the period's non-mirror
    matchup rows whose ``a`` is a positioned deck, and the thresholds the verdicts use —
    so the script and the Python renderer judge by the same numbers. With no positioned
    deck the view has nothing to show and the blob is empty but for the rules."""
    rules = {"min_matches": DECK_MIN_MATCHES, "favorable": DECK_FAVORABLE,
             "unfavorable": DECK_UNFAVORABLE, "min_coverage": b.MIN_COVERAGE}
    if not position:
        return {"decks": [], "field": [], "matchups": [], "rules": rules}
    decks = []
    for p in position:
        row = {"archetype": p["archetype"], "forecast_share": p.get("forecast_share") or 0.0,
               "expected_wr": p["expected_wr"],
               "matchup_coverage": p.get("matchup_coverage") or 0.0,
               "matches": int(p.get("matches") or 0)}
        if "saturation_share" in p:                 # absent in a table written before #31
            row["saturation_share"] = p["saturation_share"]
        row["drivers"] = deck_drivers(field, matchups, p["archetype"])
        decks.append(row)
    names = {d["archetype"] for d in decks}
    return {
        "decks": decks,
        "field": [{"archetype": f["archetype"], "share": f["share"]} for f in field],
        "matchups": [{"a": m["archetype"], "b": m["opponent"],
                      "win_rate_shrunk": m["win_rate_shrunk"], "matches": int(m["matches"]),
                      "imputed_matches": int(m.get("imputed_matches") or 0),
                      "mtgo_matches": int(m.get("mtgo_matches") or 0)}
                     for m in matchups
                     if m["archetype"] in names and not m.get("is_mirror")
                     and m["archetype"] != m["opponent"]],
        "rules": rules,
    }


def data_blob(data: dict) -> str:
    """The blob as JSON safe inside a <script>: ``</`` becomes ``<\\/`` and ``<!--``
    becomes ``\\u003c!--`` (both valid JSON, neither can end or confuse the element)."""
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    return text.replace("</", "<\\/").replace("<!--", "\\u003c!--")


def verdict(win_rate: float | None, matches: int) -> str:
    """``thin`` under DECK_MIN_MATCHES, else ``favorable`` / ``even`` / ``unfavorable``."""
    if win_rate is None or matches < DECK_MIN_MATCHES:
        return "thin"
    if win_rate >= DECK_FAVORABLE:
        return "favorable"
    if win_rate <= DECK_UNFAVORABLE:
        return "unfavorable"
    return "even"


def deck_rows(deck: str, data: dict) -> list[dict]:
    """The deck's matchup rows: every opponent in the field plus every opponent it has a
    row against, sorted by the opponent's forecast share (then matches, then name). An
    opponent with no row shows as 0 matches — that is what coverage under 100% is."""
    share = {f["archetype"]: f["share"] for f in data["field"]}
    mine = {m["b"]: m for m in data["matchups"] if m["a"] == deck}
    opponents = {o for o in list(share) + list(mine) if o != deck}
    rows = []
    for o in opponents:
        m = mine.get(o)
        n = m["matches"] if m else 0
        wr = m["win_rate_shrunk"] if m else None
        rows.append({"opponent": o, "share": share.get(o, 0.0), "win_rate": wr, "matches": n,
                     "imputed": m["imputed_matches"] if m else 0,
                     "mtgo": m["mtgo_matches"] if m else 0, "verdict": verdict(wr, n)})
    return sorted(rows, key=lambda r: (-r["share"], -r["matches"], r["opponent"]))


VERDICT_WORDS = {"favorable": "favorable", "even": "even", "unfavorable": "unfavorable",
                 "thin": "too few matches"}
VERDICT_SWATCH = {"favorable": "sw c-p3", "even": "sw c-0", "unfavorable": "sw c-n3",
                  "thin": "sw nodata"}
DECK_TABLE_LABEL = "Your deck matchups"
# (blob side, heading, verb, empty text) for the two driver lists, in page order
DRIVER_SIDES = [
    ("negative", "What beats you", "costs",
     "no deck with {n} or more matches beats {deck} this period."),
    ("positive", "What carries you", "adds",
     "no matchup with {n} or more matches is above 50% for {deck} this period."),
]
DECK_HEAD = [("Opponent", ""), ("Forecast share", "n"), ("Win rate", "n"), ("Matches", "n"),
             ("Verdict", "")]


def deck_view(deck: str, data: dict) -> str:
    """The inner HTML of ``#deck-view`` for ``deck``: summary line, matchup table, what
    beats it and what carries it. Mirrored by ``render`` in DECK_SCRIPT."""
    d = next((x for x in data["decks"] if x["archetype"] == deck), None)
    if d is None:
        return ""
    cov = d["matchup_coverage"]
    low = (f" (under {b.MIN_COVERAGE:.0%}: too little of the field is known to rank by)"
           if cov < b.MIN_COVERAGE else "")
    sat = (format_saturation(d["saturation_share"]) if "saturation_share" in d else "–")
    out = [f'<p class="summary"><strong>{escape(deck)}</strong> — forecast share '
           f'{_pct(d["forecast_share"])} of the field; expected win rate '
           f'{_pct(d["expected_wr"])} against the forecast field; favored up to '
           f'{escape(sat)}; coverage {_pct(cov, 0)}{low}.</p>']
    rows = deck_rows(deck, data)
    out.append("<h3>Matchups, sorted by how much of the field the opponent is</h3>")
    if not rows:
        out.append(f"<p>No matchups recorded for {escape(deck)} this period.</p>")
    else:
        cells = []
        for r in rows:
            parts = ([f'{r["imputed"]} imputed'] if r["imputed"] else []) + (
                [f'{r["mtgo"]} MTGO'] if r["mtgo"] else [])
            small = f'<small> ({", ".join(parts)})</small>' if parts else ""
            cells.append(([_td(r["opponent"], "archetype"), _td(_pct(r["share"]), "n"),
                           _td(_pct(r["win_rate"]), "n"),
                           f'<td class="n">{r["matches"]}{small}</td>',
                           f'<td class="verdict"><span class="{VERDICT_SWATCH[r["verdict"]]}" '
                           f'aria-hidden="true"></span>{VERDICT_WORDS[r["verdict"]]}</td>'],
                          r["verdict"]))
        out.append(_table(DECK_HEAD, cells, DECK_TABLE_LABEL))
    out.append('<div class="drivers">')
    for side, title, verb, none in DRIVER_SIDES:
        items = d["drivers"][side]
        out.append(f"<div><h3>{title}</h3>")
        if not items:
            out.append(f"<p>None yet: {none.format(deck=escape(deck), n=DECK_MIN_MATCHES)}</p>")
        else:
            out.append('<ol class="beats">' + "".join(
                f'<li><strong>{escape(r["opponent"])}</strong>: {_pct(r["win_rate"])} over '
                f'{r["matches"]} matches, on {_pct(r["share"])} of the field — {verb} about '
                f'{abs(r["points"]):.1f} points of expected win rate.</li>' for r in items)
                + "</ol>")
        out.append("</div>")
    out.append("</div>")
    return "".join(out)


# The out-of-date notice (#75), the first half of the behaviour script: the page is
# static, so only the reader's clock knows its age. Its own IIFE, so it runs on a page
# with no position table too (the deck half returns early there). Under the threshold,
# or with no <time> (a replayed brief), it touches nothing.
STALE_NOTICE = "this page was built {age} ago and should refresh twice a day; the " \
    "pipeline may have stopped. The forecast below is for the weekend of {weekend}, not the " \
    "coming one."
STALE_SCRIPT = r"""
(function () {
  "use strict";
  var t = document.querySelector("ul.trust time[datetime]");
  if (!t) { return; }
  var built = Date.parse(t.getAttribute("datetime"));
  var hours = (Date.now() - built) / 36e5;
  if (!(hours >= __STALE_AFTER_HOURS__)) { return; }
  var age = hours < 48 ? Math.round(hours) + " hours" : Math.round(hours / 24) + " days";
  var p = document.createElement("p");
  p.className = "stale";
  p.setAttribute("role", "status");
  var badge = document.createElement("span");
  badge.className = "badge";
  badge.textContent = "Out of date";
  p.appendChild(badge);
  p.appendChild(document.createTextNode(" \u2014 " + __STALE_NOTICE__
    .replace("{age}", age).replace("{weekend}", t.getAttribute("data-weekend"))));
  var strip = t.closest("ul.trust");
  strip.parentNode.insertBefore(p, strip.nextSibling);
})();
"""


# The behaviour: parse the blob, render the chosen deck with the same strings as
# ``deck_view`` (``pct`` reproduces Python's ``f"{x*100:.1f}%"`` — a correctly rounded
# decimal with an exact half going to even), keep the choice in the URL hash. Nothing
# external, no library; the JSON escaping above keeps "<\/" out of it.
DECK_SCRIPT = r"""
(function () {
  "use strict";
  var blob = document.getElementById("__DATA_ID__");
  var sel = document.getElementById("deck-select");
  var view = document.getElementById("deck-view");
  if (!blob || !sel || !view) { return; }
  var data = JSON.parse(blob.textContent);
  var rules = data.rules;
  var decks = {};
  data.decks.forEach(function (d) { decks[d.archetype] = d; });
  var share = {};
  data.field.forEach(function (f) { share[f.archetype] = f.share; });
  var WORDS = {favorable: "favorable", even: "even", unfavorable: "unfavorable",
               thin: "too few matches"};
  var SWATCH = {favorable: "sw c-p3", even: "sw c-0", unfavorable: "sw c-n3", thin: "sw nodata"};
  var SIDES = __DRIVER_SIDES__;

  function esc(s) {
    return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#x27;");
  }
  function num(x, d) {
    var y = x * 100, m = Math.pow(10, d), v = y * m, s = y.toFixed(d);
    if (v * 2 === Math.floor(v * 2) && v !== Math.floor(v)) {   // an exact half: to even
      var n = Math.floor(v); if (n % 2) { n += 1; }
      s = (n / m).toFixed(d);
    }
    return s;
  }
  function pct(x, d) { return x == null ? "\u2013" : num(x, d == null ? 1 : d) + "%"; }
  function saturation(d) {
    if (!("saturation_share" in d)) { return "\u2013"; }
    return d.saturation_share == null ? "&gt; 100%" : "~" + num(d.saturation_share, 0) + "%";
  }
  function verdict(wr, n) {
    if (wr == null || n < rules.min_matches) { return "thin"; }
    if (wr >= rules.favorable) { return "favorable"; }
    if (wr <= rules.unfavorable) { return "unfavorable"; }
    return "even";
  }
  function rows(deck) {
    var mine = {}, seen = {}, out = [];
    data.matchups.forEach(function (m) { if (m.a === deck) { mine[m.b] = m; } });
    Object.keys(share).concat(Object.keys(mine)).forEach(function (o) {
      if (o === deck || seen[o]) { return; }
      seen[o] = true;
      var m = mine[o], n = m ? m.matches : 0, wr = m ? m.win_rate_shrunk : null;
      var s = share[o] || 0;
      out.push({opponent: o, share: s, win_rate: wr, matches: n,
                imputed: m ? m.imputed_matches : 0, mtgo: m ? m.mtgo_matches : 0,
                verdict: verdict(wr, n)});
    });
    out.sort(function (p, q) {
      return (q.share - p.share) || (q.matches - p.matches) || byName(p, q);
    });
    return out;
  }
  function byName(p, q) { return p.opponent < q.opponent ? -1 : p.opponent > q.opponent ? 1 : 0; }
  function td(text, cls) {
    return cls ? '<td class="' + cls + '">' + esc(text) + "</td>" : "<td>" + esc(text) + "</td>";
  }
  function render(deck) {
    var d = decks[deck];
    if (!d) { return ""; }
    var cov = d.matchup_coverage;
    var low = cov < rules.min_coverage ? " (under " + num(rules.min_coverage, 0) +
      "%: too little of the field is known to rank by)" : "";
    var out = ['<p class="summary"><strong>' + esc(deck) + "</strong> \u2014 forecast share " +
      pct(d.forecast_share) + " of the field; expected win rate " + pct(d.expected_wr) +
      " against the forecast field; favored up to " + saturation(d) + "; coverage " +
      pct(cov, 0) + low + ".</p>"];
    var rs = rows(deck);
    out.push("<h3>Matchups, sorted by how much of the field the opponent is</h3>");
    if (!rs.length) {
      out.push("<p>No matchups recorded for " + esc(deck) + " this period.</p>");
    } else {
      var head = [["Opponent", ""], ["Forecast share", "n"], ["Win rate", "n"], ["Matches", "n"],
                  ["Verdict", ""]].map(function (h) {
        return '<th class="' + h[1] + '" scope="col">' + esc(h[0]) + "</th>";
      }).join("");
      var body = rs.map(function (r) {
        var parts = [];
        if (r.imputed) { parts.push(r.imputed + " imputed"); }
        if (r.mtgo) { parts.push(r.mtgo + " MTGO"); }
        var small = parts.length ? "<small> (" + parts.join(", ") + ")</small>" : "";
        return '<tr class="' + r.verdict + '">' + td(r.opponent, "archetype") +
          td(pct(r.share), "n") + td(pct(r.win_rate), "n") +
          '<td class="n">' + r.matches + small + "</td>" +
          '<td class="verdict"><span class="' + SWATCH[r.verdict] + '" aria-hidden="true"></span>' +
          WORDS[r.verdict] + "</td></tr>";
      }).join("");
      out.push('<div class="scroll"><table aria-label="__TABLE_LABEL__"><thead><tr>' + head +
        "</tr></thead><tbody>" + body + "</tbody></table></div>");
    }
    out.push('<div class="drivers">');
    SIDES.forEach(function (side) {
      var items = d.drivers[side[0]];
      out.push("<div><h3>" + side[1] + "</h3>");
      if (!items.length) {
        out.push("<p>None yet: " + side[3].replace("{n}", rules.min_matches)
          .replace("{deck}", esc(deck)) + "</p>");
      } else {
        out.push('<ol class="beats">' + items.map(function (r) {
          return "<li><strong>" + esc(r.opponent) + "</strong>: " + pct(r.win_rate) + " over " +
            r.matches + " matches, on " + pct(r.share) + " of the field \u2014 " + side[2] +
            " about " + Math.abs(r.points).toFixed(1) + " points of expected win rate.</li>";
        }).join("") + "</ol>");
      }
      out.push("</div>");
    });
    out.push("</div>");
    return out.join("");
  }
  function fromHash() {
    var m = /(?:^#|&)deck=([^&]*)/.exec(location.hash);
    if (!m) { return null; }
    try { return decodeURIComponent(m[1]); } catch (e) { return null; }
  }
  function setHash(deck) {
    var h = "#deck=" + encodeURIComponent(deck);
    try { history.replaceState(null, "", h); } catch (e) { location.hash = h; }
  }
  function show(deck) {
    if (!decks[deck] || (sel.value === deck && view.getAttribute("data-deck") === deck)) { return; }
    sel.value = deck;
    view.innerHTML = render(deck);
    view.setAttribute("data-deck", deck);
  }
  sel.addEventListener("change", function () { show(sel.value); setHash(sel.value); });
  window.addEventListener("hashchange", function () {
    var deck = fromHash();
    if (deck && decks[deck]) { show(deck); }
  });
  var initial = fromHash();
  if (initial && decks[initial]) {
    show(initial);
    var section = document.getElementById("your-deck");
    if (section && section.scrollIntoView) { section.scrollIntoView(); }
  }
  window.mtgmetaDeck = {render: render, pct: pct, show: show};   // for the tests
})();
"""


def _your_deck(position: list[dict], field: list[dict], matchups: list[dict]) -> list[str]:
    """The section plus the blob and the script (the page's only two script tags; the
    behaviour script also carries the out-of-date check, #75): the intro, the select,
    the default deck pre-rendered into ``#deck-view``."""
    data = deck_data(position, field, matchups)
    deck = default_deck(position)
    out = ['<section class="deck" id="your-deck">', "<h2>Your deck</h2>"]
    if deck is None:
        out.append("<p>No position table yet, so no deck to pick.</p>")
    else:
        out.append(
            "<p>Pick a deck to see how it is positioned and what beats it. Opponents are "
            "sorted by how much of the forecast field they are, so the top rows are the "
            "matchups you will play most.</p>")
        options = "".join(
            f'<option value="{escape(n, quote=True)}"{" selected" if n == deck else ""}>'
            f"{escape(n)}</option>" for n in sorted(d["archetype"] for d in data["decks"]))
        out.append('<p class="pick"><label for="deck-select">Deck</label>'
                   f'<select id="deck-select" name="deck">{options}</select>'
                   f"<noscript><span class=\"muted small\">Choosing another deck needs "
                   f"JavaScript; this shows {escape(deck)}.</span></noscript></p>")
        out.append(f'<div id="deck-view" data-deck="{escape(deck, quote=True)}">'
                   f"{deck_view(deck, data)}</div>")
        out.append(
            f'<p class="muted small">{_t(b.SHRINKAGE)} Verdicts: <em>favorable</em> at '
            f"{DECK_FAVORABLE:.0%} or better, <em>unfavorable</em> at {DECK_UNFAVORABLE:.0%} or "
            f"worse, <em>even</em> between; under {DECK_MIN_MATCHES} matches the rate is printed "
            "but not judged. “What beats you” and “What carries you” list the matchups with "
            f"at least {DECK_MIN_MATCHES} matches that cost and add the most expected win rate; "
            "contribution = that deck's forecast share × how far the matchup sits from 50%. "
            "Choosing a deck puts <code>#deck=…</code> in the "
            "address, so the link can be shared.</p>")
    out.append("</section>")
    out.append(f'<script type="application/json" id="{DATA_ID}">{data_blob(data)}</script>')
    stale = STALE_SCRIPT.replace("__STALE_AFTER_HOURS__", str(STALE_AFTER_HOURS)).replace(
        "__STALE_NOTICE__", json.dumps(STALE_NOTICE))
    script = DECK_SCRIPT.replace("__DATA_ID__", DATA_ID).replace(
        "__TABLE_LABEL__", DECK_TABLE_LABEL).replace(
        "__DRIVER_SIDES__", json.dumps(DRIVER_SIDES, ensure_ascii=False))
    out.append(f"<script>{stale}{script}</script>")
    return out


# -- the matchup heatmap -----------------------------------------------------------

def heat_class(win_rate: float | None, matches: int, *, mirror: bool = False,
               min_matches: int = MATRIX_MIN_MATCHES) -> str:
    """The cell's class: ``mirror``, ``nodata`` (under ``min_matches``), or a colour band
    ``c-0`` (within half a band of 50%), ``c-p1``..``c-p4`` (row favoured) or
    ``c-n1``..``c-n4`` (row unfavoured), 5 points per band, the last band open-ended."""
    if mirror:
        return "mirror"
    if win_rate is None or matches < min_matches:
        return "nodata"
    d = win_rate - 0.5
    band = min(HEAT_STEPS, int((abs(d) + HEAT_BAND / 2) // HEAT_BAND))
    if band == 0:
        return "c-0"
    return f"c-{'p' if d > 0 else 'n'}{band}"


def matrix_order(matchups: list[dict], field: list[dict], top: int = MATRIX_TOP) -> list[str]:
    """Archetypes on the heatmap's axes: the top ``top`` by forecast share, or — with no
    forecast — the top by matches played in the period, so the page still has a matrix."""
    if field:
        return [f["archetype"] for f in field[:top]]
    played: dict[str, int] = {}
    for m in matchups:
        if not m.get("is_mirror"):
            played[m["archetype"]] = played.get(m["archetype"], 0) + m["matches"]
    return sorted(played, key=lambda a: (-played[a], a))[:top]


def _ellipsis(text: str, n: int) -> str:
    return text if len(text) <= n else text[: n - 1] + "…"


def _cell_title(a: str, o: str, m: dict | None, mirror: bool,
                min_matches: int = MATRIX_MIN_MATCHES) -> str:
    n, mtgo = (m["matches"], m.get("mtgo_matches") or 0) if m else (0, 0)
    split = (f"{n} matches: {n - mtgo} paper, {mtgo} MTGO" if m
             else "no matches recorded this period")
    if mirror:
        return f"{a} mirror: counts 50% by definition; {split}"
    if m is None:
        return f"{a} vs {o}: {split}"
    raw = m.get("win_rate")
    wins = m.get("wins")
    record = (f" ({wins:g} of {n} raw{', ' + _pct(raw) if raw is not None else ''})"
              if wins is not None else "")
    head = f"{a} vs {o}: {_pct(m['win_rate_shrunk'])} shrunk{record}; {split}"
    return head + (f"; under {min_matches} matches, not enough to read" if n < min_matches
                   else "")


def _heatmap_svg(names: list[str], cell: dict[tuple[str, str], dict]) -> str:
    """The grid as one <svg>: row labels left, rotated column labels on top, one <g
    class="cell ..."> per pair with a <title>, a <rect> and the rate / match-count text."""
    lw, cw, ch, pad = 170, 54, 38, 56               # label column, cell, right pad
    longest = max((len(_ellipsis(x, 20)) for x in names), default=1)
    th = 24 + int(longest * 6 * 0.82)               # header: 11px text rotated 55 degrees
    n = len(names)
    width, height = lw + cw * n + pad, th + ch * n + 4
    parts = [f'<svg class="heat" viewBox="0 0 {width} {height}" width="{width}" '
             f'height="{height}" role="img" aria-label="Matchup matrix: shrunk match win rate '
             'of the row archetype against the column archetype">',
             '<defs><pattern id="nodata-hatch" width="6" height="6" patternUnits="userSpaceOnUse"'
             ' patternTransform="rotate(45)"><rect class="hatch-bg" width="6" height="6"/>'
             '<line class="hatch-line" x1="0" y1="0" x2="0" y2="6"/></pattern></defs>']
    for j, name in enumerate(names):
        x = lw + cw * j + cw / 2 + 4
        parts.append(f'<text class="col" x="{x:.0f}" y="{th - 8}" text-anchor="start" '
                     f'transform="rotate(-55 {x:.0f} {th - 8})"><title>{escape(name)}</title>'
                     f"{escape(_ellipsis(name, 20))}</text>")
    for i, a in enumerate(names):
        y = th + ch * i
        parts.append(f'<text x="{lw - 10}" y="{y + ch / 2 + 4:.0f}" text-anchor="end">'
                     f"<title>{escape(a)}</title>{escape(_ellipsis(a, 22))}</text>")
        for j, o in enumerate(names):
            x = lw + cw * j
            m = cell.get((a, o))
            mirror = a == o
            cls = heat_class(m["win_rate_shrunk"] if m else None, m["matches"] if m else 0,
                             mirror=mirror)
            rate = ("—" if mirror else "–" if m is None else f"{m['win_rate_shrunk']:.0%}")
            count = str(m["matches"]) if m else "0"
            parts.append(
                f'<g class="cell {cls}"><title>{escape(_cell_title(a, o, m, mirror))}</title>'
                f'<rect x="{x + 1}" y="{y + 1}" width="{cw - 2}" height="{ch - 2}"/>'
                f'<text x="{x + cw / 2:.0f}" y="{y + 17}" text-anchor="middle">{rate}</text>'
                f'<text class="n" x="{x + cw / 2:.0f}" y="{y + 30}" text-anchor="middle">'
                f"{count}</text></g>")
    parts.append("</svg>")
    return "".join(parts)


def _heat_legend() -> str:
    def step(cls: str, label: str) -> str:
        return f'<span class="step"><span class="sw {cls}"></span><span>{label}</span></span>'
    half = HEAT_BAND / 2
    steps = []
    for k in range(HEAT_STEPS, 0, -1):             # unfavoured pole -> neutral -> favoured
        lo, hi = 0.5 - half - HEAT_BAND * k, 0.5 - half - HEAT_BAND * (k - 1)
        steps.append(step(f"c-n{k}", f"≤{_pct(hi)}" if k == HEAT_STEPS
                          else f"{_pct(lo)}–{_pct(hi)}"))
    steps.append(step("c-0", f"{_pct(0.5 - half)}–{_pct(0.5 + half)}"))
    for k in range(1, HEAT_STEPS + 1):
        lo, hi = 0.5 + half + HEAT_BAND * (k - 1), 0.5 + half + HEAT_BAND * k
        steps.append(step(f"c-p{k}", f"≥{_pct(lo)}" if k == HEAT_STEPS
                          else f"{_pct(lo)}–{_pct(hi)}"))
    return ('<div class="legend"><span class="scale">' + "".join(steps) + "</span>"
            '<span class="one"><span class="sw nodata"></span>'
            f"no data (under {MATRIX_MIN_MATCHES} matches; the number is still printed)</span>"
            '<span class="one"><span class="sw c-0"></span>mirror (the diagonal)</span></div>')


def _matchups(inp: BriefInputs, field: list[dict]) -> list[str]:
    out = ["<h2>5. Matchups</h2>"]
    if not inp.matchups_now:
        out.append("<p>No matchup matrix available.</p>")
        return out
    names = matrix_order(inp.matchups_now, field)
    if not names:
        out.append("<p>No matchup matrix available.</p>")
        return out
    cell = {(m["archetype"], m["opponent"]): m for m in inp.matchups_now}
    order = ("by forecast share, so a deck's row reads against the field it will meet"
             if field else "by matches played this period (no forecast to order by)")
    out.append(f"<p>Shrunk match win rate of the <strong>row</strong> archetype against the "
               f"<strong>column</strong> archetype, rules period <code>{escape(inp.period or '')}"
               f"</code>, paper Swiss and MTGO top-8 matches together. The {len(names)} "
               f"archetypes shown are ordered {order}; each cell prints the rate and the number "
               "of matches behind it, and hovering a cell shows the raw record and how many of "
               "its matches are paper and how many MTGO.</p>")
    out.append(f'<div class="scroll">{_heatmap_svg(names, cell)}</div>')
    out.append(_heat_legend())
    out.append('<p class="muted small">Win rates are <em>shrunk</em>: pulled toward 50% by ten '
               "imaginary even matches, so a 3–0 record doesn't read as 100%. Blue is the row "
               "favoured, orange the row unfavoured, grey within 2.5 points of even; hatched "
               f"cells have fewer than {MATRIX_MIN_MATCHES} matches and should not be read as "
               "a rate at all.</p>")
    return out


def _matrix_changes(inp: BriefInputs) -> list[str]:
    out = ["<h2>6. Matrix changes</h2>"]
    if not inp.matchups_now:
        out.append("<p>No matchup matrix available.</p>")
        return out
    out.append(f"<p>{inp.new_mtgo_matches} new MTGO top-8 bracket matches this week "
               "(they count toward win rates, never toward meta share).</p>")
    sw = b.swings(inp.matchups_now, inp.matchups_before)
    lead = (f"Matchups with at least {b.SWING_MIN_MATCHES} matches whose shrunk win rate moved "
            f"{b.SWING_POINTS:g} points or more once this week's matches were added")
    if not sw:
        out.append(f"<p>{lead}: none.</p>")
        return out
    out.append(f"<p>{lead}:</p>")
    rows = [([_td(f"{s['archetype']} vs {s['opponent']}", "archetype"), _td(_pct(s["now"]), "n"),
              _td(_pct(s["before"]), "n"), _td(b._pts(s["delta"]), "n"),
              _td(f"{s['matches']} (+{s['new_matches']})", "n")], "") for s in sw[:TOP_SWINGS]]
    out.append(_table([("Matchup", ""), ("Now", "n"), ("Before", "n"), ("Change", "n"),
                       ("Matches (new)", "n")], rows, "Matchup swings"))
    return out


def _data_notes(inp: BriefInputs) -> list[str]:
    out = ["<h2>7. Data notes</h2>"]
    delta = inp.paper_lists_this - inp.paper_lists_last
    out.append(f"<p>Paper: {inp.paper_lists_this} usable Melee lists from "
               f"{len(inp.paper_events_this)} event(s) this week, against "
               f"{inp.paper_lists_last} last week ({delta:+d}). "
               f"MTGO: {inp.mtgo_events_this} event(s) fetched with "
               f"{inp.mtgo_lists_this} lists.</p>")
    dark = b.paper_dark_line(inp.paper_dark)
    if dark:
        out.append(f"<p>{_t(dark)}</p>")
    if not inp.paper_events_this:
        return out
    rows = []
    for e in inp.paper_events_this:
        modern, known = e.get("modern") or 0, e.get("known") or 0
        share = known / modern if modern else None
        flags = []
        if share is not None and share < b.LOW_KNOWN_SHARE:
            flags.append("lists mostly unpublished")
        if e.get("missing"):
            flags.append(f"{e['missing']} decklist page(s) missing from bronze")
        if e.get("empty_lists"):
            flags.append(f"{e['empty_lists']} empty list(s)")
        rows.append(([_td(str(e["start"])), _td(str(e["name"])[:48], "wrap"),
                      _td(str(e.get("players") or ""), "n"), _td(str(e.get("lists") or 0), "n"),
                      _td(_pct(share, 0), "n"), _td("; ".join(flags), "wrap")], ""))
    out.append(_table([("Date", ""), ("Event", ""), ("Players", "n"), ("Lists", "n"),
                       ("Both decks known", "n"), ("Flags", "")], rows, "Paper events this week"))
    out.append(f'<p class="muted small">“Both decks known” is the share of Modern Swiss matches '
               f"where both decklists are published; under {b.LOW_KNOWN_SHARE:.0%} is flagged.</p>")
    return out


def _past_weeks(inp: BriefInputs, weeks: list[date] | None) -> list[str]:
    """The "Past weeks" list (#66): the newest ``PAST_WEEKS`` dated reports other than this
    page's own week, as sibling-relative links (``report-<week>.html``). Relative because
    the page lives in three places — the brief directory on disk, ``reports/`` on the
    ``reports`` branch, and the branch root as ``index.html``, where the watcher rewrites
    the prefix to ``reports/report-`` — and must never reference anything over the network."""
    shown = [w for w in sorted(weeks or [], reverse=True) if w != inp.target_week][:PAST_WEEKS]
    if not shown:
        return []
    items = "".join(f'<li><a href="report-{w.isoformat()}.html">Week of {w.isoformat()}</a></li>'
                    for w in shown)
    return ["<h2>Past weeks</h2>", f'<ul class="past-weeks">{items}</ul>']


def _footer(inp: BriefInputs) -> str:
    """The run's facts, the data credit, and the page's only three links out (#69)."""
    links = [("Feedback", FEEDBACK_URL, "opens a short form on GitHub; no account needed to read "
                                       "it, one to send it"),
             ("Method and code", REPO_URL, "the repository"),
             ("Design record", DESIGN_RECORD_URL, "docs/architecture.md")]
    nav = "".join(f'<li><a href="{escape(url, quote=True)}" title="{escape(tip, quote=True)}">'
                  f"{escape(label)}</a></li>" for label, url, tip in links)
    return ("<footer><dl>"
            f"<dt>Generated</dt><dd>{inp.today.isoformat()}</dd>"
            f"<dt>Target week</dt><dd>{inp.target_week.isoformat()}</dd>"
            f"<dt>Model</dt><dd><code>{escape(str(inp.model or 'none'))}</code></dd>"
            f"<dt>Rules period</dt><dd>{escape(inp.period or 'none')}</dd>"
            "</dl>"
            f'<ul class="links" aria-label="Links">{nav}</ul>'
            "<p>Paper data from Melee.gg (published decklists and Swiss pairings), online data "
            "from mtgo.com (published decklists and top-8 brackets); the decks, the rules and "
            "the mistakes are ours. Built from the gold tables by "
            "<code>scripts/build_brief.py</code>; the same numbers as <code>brief.md</code>."
            "</p></footer>")


# -- method and glossary (#69) ------------------------------------------------------

def _method(inp: BriefInputs) -> list[str]:
    """Six short paragraphs on how the page is made, in the brief's voice. Every sentence
    the markdown brief already has comes from its helper (``describe_model``,
    ``_backtest_sentence``, ``SHRINKAGE``, ``position_explainer``, ``SATURATION_NOTE``,
    ``track_record_explainer``, ``track_record_sentence``), never retyped."""
    model = (f"This week's model is <code>{escape(str(inp.model))}</code> — "
             f"{_t(b.describe_model(inp.model))}. {_t(b._backtest_sentence(inp))}"
             if inp.model else
             "No forecast has been built yet, so no model is named above "
             f"({_t(b.describe_model(None))}).")
    record = (f" {_t(b.track_record_sentence(b.track_record(inp.scores)))}" if inp.scores
              else f" {_t(b.TRACK_RECORD_EMPTY)}")
    paragraphs = [
        # 1. sources
        "<strong>Where the data comes from.</strong> Paper is Melee.gg: every published "
        "decklist and every Swiss pairing of the Modern events the watcher finds, which it "
        f"{_t(b.REFRESH_NOTE)}. Online is mtgo.com: the lists it publishes for Challenges, "
        "Preliminaries and Leagues, and the top-8 bracket of each Challenge. MTGO lists never "
        "count toward meta share — a top 8 is not the field — only toward win rates, and only "
        "paper defines what the field looks like.",
        # 2. naming
        "<strong>How decks are named.</strong> By hand-written rules, not by clustering: one "
        f"rules file per <em>rules period</em> ({_t(b.PERIOD_GLOSS)}) names each archetype's "
        "signature cards — the engine, not the whole list — a decklist is scored by how many of "
        "those it holds, and the rule with the most hits wins. A ban announcement starts a new "
        "period with its own file; the old file keeps naming the old events, so history never "
        "silently changes, and the matchups and positioning on this page count only the current "
        "period's matches. A list no rule fits stays <em>Unclassified</em>.",
        # 3. matrix
        "<strong>How the matchup matrix is built.</strong> One row per pair of archetypes per "
        "rules period, from paper Swiss matches with both decks known plus the MTGO bracket "
        f"matches; a draw counts half a win. {_t(b.SHRINKAGE)} A mirror is 50% by definition. "
        "Melee lets a player reuse an exact 75 at the next event, so an unpublished list is "
        "filled in from the same player's published list at another event within "
        f"{DEFAULT_WINDOW_DAYS} days (an <em>imputed</em> list); those matches count like any "
        "other, and every matchup row says how many of its matches used one.",
        # 4. forecast
        "<strong>How the forecast is chosen.</strong> Two weekly series feed it: paper lists by "
        "event week and MTGO lists by publish week (online players move first). A fixed set of "
        "candidate models — last paper week unchanged, paper weighted toward recent weeks, "
        "recent MTGO lists plain or weighted by finish, blends of the two, and paper nudged by "
        "where MTGO is heading — is backtested on every past paper week with at least "
        f"{MIN_PAPER_LISTS} lists, each model seeing only the weeks before it, and the best "
        "mean log-loss picks the model; nothing is hand-picked. Only weeks from the current "
        f"rules period feed the field, so a banned deck does not linger. {model}",
        # 5. positioning
        "<strong>How positioning and saturation are computed.</strong> "
        f"{_t(b.position_explainer())} {_t(b.SATURATION_NOTE)} On this page the low-coverage "
        "rows are greyed rather than left "
        f"out. A deck is <em>underplayed</em> when its forecast share is under "
        f"{b.UNDERPLAYED_SHARE:.0%} but its expected win rate is over {b.UNDERPLAYED_WR:.0%}.",
        # 6. track record
        "<strong>What the track record shows.</strong> The backtest is in-sample — "
        "pretend-forecasts for past weeks, made today with the candidates that were chosen on "
        "those same weeks — so every forecast is also kept on record and scored once its "
        f"weekend's paper lists land; section 2 is that record. "
        f"{_t(b.track_record_explainer())}{record}",
    ]
    return ['<section class="method">', '<h2 id="method">Method</h2>',
            *(f"<p>{p}</p>" for p in paragraphs), "</section>"]


def glossary() -> list[tuple[str, str]]:
    """Every statistical term the page uses, one sentence each, in the brief's words."""
    return [
        ("Log-loss", "How surprised a forecast was by the lists that actually showed up: lower "
                     "is better, and 0 would mean it called every list."),
        ("TVD (total variation distance)", "The share of the field the forecast put on the wrong "
                                           "decks: 0 = every share exactly right, 1 = nothing "
                                           "right."),
        ("Shrunk win rate", "A matchup win rate pulled toward 50% by ten imaginary even matches, "
                            "so a 3–0 record doesn't read as 100%; the pull fades as real "
                            "matches accumulate."),
        ("Expected win rate", "A deck's matchup win rates weighted by the forecast field, a "
                              "mirror counting 50%: how it should do against the field it will "
                              "actually meet."),
        ("Coverage", "How much of the forecast field a deck has a known matchup against; under "
                     f"{b.MIN_COVERAGE:.0%} its expected win rate rests on too little of the "
                     "field to rank by."),
        ("Half-life", "In a model that weights paper toward recent weeks, the age at which a "
                      "week's weight has halved: with a one-week half-life last week counts 1, "
                      "the week before ½, the week before that ¼."),
        ("Saturation share (“Favored up to”)", f"{b.SATURATION_NOTE} “> 100%” means the deck "
                                               "stays favored at every share."),
        ("Naive", "The baseline every forecast is scored against: the last paper week known "
                  "when the forecast was written, carried forward unchanged."),
        ("Rules period", "The span of events one archetype rules file governs, from a ban "
                         "announcement to the next; matchups and positioning never pool across "
                         "periods."),
        ("Paper-dark", "The current rules period has no paper event with published lists yet, "
                       "so the forecast is the MTGO field alone; the paper line at the top says "
                       f"“{b.PAPER_DARK_BADGE}” until paper returns."),
        ("Imputed", "A match side whose unpublished decklist was filled in from the same "
                    f"player's published list at another event within {DEFAULT_WINDOW_DAYS} "
                    "days; every matchup row counts how many of its matches used one."),
    ]


def _glossary() -> list[str]:
    items = "".join(f"<dt>{escape(term)}</dt><dd>{_t(text)}</dd>" for term, text in glossary())
    return ['<section class="glossary">', '<h2 id="glossary">Glossary</h2>',
            f'<dl class="glossary">{items}</dl>', "</section>"]


def _about(inp: BriefInputs) -> list[str]:
    """Method and glossary, the last sections before the footer."""
    return _method(inp) + _glossary()


# -- the page ----------------------------------------------------------------------

def render(inputs: BriefInputs, position: list[dict], field: list[dict], *,
           past_weeks: list[date] | None = None) -> str:
    """One self-contained HTML document for ``inputs``.

    ``field`` and ``position`` are the forecast tables to show (normally
    ``inputs.field`` and ``inputs.position``); they are parameters so a caller
    can hand in a cut of either without touching the inputs. ``past_weeks`` is
    the target weeks of the dated reports already on disk (``brief.past_weeks``);
    the newest ``PAST_WEEKS`` of them, minus this page's own week, become the
    "Past weeks" list near the bottom. None or empty: no list.
    """
    body = (_header(inputs) + _what_changed(inputs)
            + _forecast_field(inputs, field) + _track_record(inputs.scores)
            + _movers(inputs, field)
            + _position(position, field, inputs.matchups_now)
            + _your_deck(position, field, inputs.matchups_now)
            + _matchups(inputs, field) + _matrix_changes(inputs)
            + _data_notes(inputs) + _past_weeks(inputs, past_weeks))
    title = f"Modern meta brief — week of {inputs.target_week.isoformat()}"
    return ("<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
            "<meta name=\"color-scheme\" content=\"light dark\">\n"
            f"<title>{escape(title)}</title>\n<style>{CSS}</style>\n</head>\n<body>\n<main>\n"
            + "\n".join(body + _about(inputs)) + "\n" + _footer(inputs)
            + "\n</main>\n</body>\n</html>\n")
