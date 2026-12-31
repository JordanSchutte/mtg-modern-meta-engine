"""The HTML report: rendered from the brief's own fixtures, self-contained, its tables
(forecast field, track record, position, swings, data notes), the matchup heatmap and
the "Your deck" view (#68: the JSON blob, the pre-rendered default deck, the script)."""

import json
import re
from datetime import UTC, date, datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path

import pytest
from test_brief import (
    DARK_TODAY,
    PAPER_DARK,
    PAPER_NONE,
    PAPER_STALE,
    SCORES,
    TODAY,
    _paper_dark,
    _rules,
    _synthetic,
    _write,
)

from mtgmeta import local_sync as ls
from mtgmeta.gold import brief as b
from mtgmeta.gold import report_html as rh
from mtgmeta.gold.forecast import drivers, scores_path
from mtgmeta.mcp import queries as q

VOID = {"meta", "br", "hr", "img", "input", "link"}


class _Tables(HTMLParser):
    """Round-trip the page: track open tags (unbalanced = fail), collect each table's
    labelled name, header cells, body row count and the row classes."""

    def __init__(self):
        super().__init__()
        self.stack: list[str] = []
        self.tables: list[dict] = []
        self.unbalanced: list[tuple[str, str]] = []
        self.external: list[str] = []
        self.srcs: list[str] = []
        self.scripts: list[dict] = []          # the attributes of every <script>

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        for k in ("src", "href"):
            if k in a:
                self.external.append(a[k])
        if "src" in a:
            self.srcs.append(a["src"])
        if tag == "script":
            self.scripts.append(a)
        if tag in VOID:
            return
        self.stack.append(tag)
        if tag == "table":
            self.tables.append({"name": a.get("aria-label"), "head": [], "rows": 0,
                                "classes": [], "in_body": False})
        elif tag == "tbody":
            self.tables[-1]["in_body"] = True
        elif tag == "tr" and self.tables and self.tables[-1]["in_body"]:
            self.tables[-1]["rows"] += 1
            self.tables[-1]["classes"].append(a.get("class", ""))
        elif tag == "th":
            self.tables[-1]["head"].append("")

    def handle_data(self, data):
        if self.stack and self.stack[-1] == "th":
            self.tables[-1]["head"][-1] += data

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        if not self.stack or self.stack[-1] != tag:
            self.unbalanced.append((self.stack[-1] if self.stack else "", tag))
        else:
            self.stack.pop()


def _parse(html: str) -> _Tables:
    p = _Tables()
    p.feed(html)
    p.close()
    assert not p.unbalanced, p.unbalanced
    assert not p.stack, p.stack
    return p


ALLOWED = "https://github.com/JordanSchutte/mtg-modern-meta-engine"   # the one prefix (#69)
URL = re.compile(r"https?://[^\s\"'<>)]+")
FOOTER_LINKS = [rh.FEEDBACK_URL, rh.REPO_URL, rh.DESIGN_RECORD_URL]


def _inline_only(html: str, page: _Tables | None = None) -> None:
    """The inline rule, as a test: nothing is fetched from anywhere, and the only URLs on
    the page are the footer's three links to the repository (#69) — every `http(s)://`
    must start with the allowed prefix, and every src/href is one of them. Exactly two
    inline script tags (#68): the JSON data blob and the one behaviour script, neither
    with a `src`; no `src=` anywhere on the page."""
    assert all(u.startswith(ALLOWED) for u in URL.findall(html)), URL.findall(html)
    assert html.count("<script") == 2
    page = page or _parse(html)
    assert page.external == FOOTER_LINKS and page.srcs == []
    assert page.scripts == [{"type": "application/json", "id": rh.DATA_ID}, {}]


def test_report_renders_the_fixture_with_three_tables_and_only_the_repo_links(tmp_path):
    _synthetic(tmp_path, TODAY, a_share=0.6)
    text, inp = b.run(tmp_path, today=TODAY)
    # a low-coverage deck, to check it is greyed and not dropped
    inp.position.append({"archetype": "C", "expected_wr": 0.58, "matchup_coverage": 0.4,
                         "forecast_share": 0.0, "matches": 7})
    html = rh.render(inp, inp.position, inp.field)

    assert html.startswith("<!DOCTYPE html>")
    assert "<title>Modern meta brief — week of 2026-11-16" in html
    page = _parse(html)
    _inline_only(html, page)

    tables = {t["name"]: t for t in page.tables}
    assert set(tables) == {"Forecast field", "Position", rh.DECK_TABLE_LABEL, "Matchup swings",
                           "Paper events this week"}
    assert tables["Forecast field"]["rows"] == 2                      # A and B
    assert tables["Forecast field"]["head"] == ["Archetype", "Forecast share",
                                                 "Paper, last 2 wks", "MTGO, last 2 wks"]
    assert tables["Position"]["rows"] == 3                            # A, B and the added C
    assert tables["Position"]["classes"] == ["low", "", ""]           # C first by WR, greyed
    # #31: the saturation column, rendered as in the markdown (A never saturates, B is
    # already under 50%, C predates the column), explained in the paragraph above the table
    assert tables["Position"]["head"] == ["Archetype", "Expected WR", "Edge from",
                                          "Favored up to", "Coverage", "Forecast share",
                                          "Matches"]
    # #77: "Edge from" names the largest positive driver; C has no matchup rows, B is
    # beaten by A and favored against nobody, so both show a dash
    pos_table = html.split('aria-label="Position"')[1].split("</table>")[0]
    edge = re.findall(r'<td class="archetype">([^<]*)</td><td class="n">[^<]*</td>'
                      r'<td class="archetype">([^<]*)</td>', pos_table)
    assert edge == [("C", "—"), ("A ★", "B +3.6"), ("B ★", "—")]
    assert '<td class="n">&gt; 100%</td>' in html and '<td class="n">~0%</td>' in html
    assert '<td class="n">–</td>' in html
    assert html.index("Favored up to ~X% of the field: the share at which") < html.index(
        'aria-label="Position"')
    assert tables["Matchup swings"]["rows"] == 1
    assert tables["Paper events this week"]["rows"] == 1

    # share bars: plain divs/spans with a width, one scale (the 60% bar fills the track)
    assert 'style="display:block;width:100.0%"' in html                # A's 60% forecast share
    assert 'style="display:block;width:83.3%"' in html                 # the 50% columns
    assert html.count('class="fill"') == 6
    # the same numbers as the markdown brief, and the same wording for the model
    assert "59.0%" in html and "+9.0 pts" in html and "51 (+11)" in html
    # the brief's order and numbering, the heatmap between the position table and the changes
    for heading in ("<h2>2. Track record</h2>", "<h2>3. Movers</h2>",
                    "<h2>4. Position against the forecast field</h2>", "<h2>5. Matchups</h2>",
                    "<h2>6. Matrix changes</h2>", "<h2>7. Data notes</h2>"):
        assert heading in html
    assert html.index("5. Matchups") < html.index("<svg") < html.index("6. Matrix changes")
    # no forecast_scores.parquet in this fixture -> the brief's one honesty line, no table
    assert "No real weekend has been forecast and scored yet" in html
    assert "<code>blend(0.5,1,1)</code> — 50% paper" in html
    assert "3.100 against 3.200 for the paper-only baseline (<code>paper_last</code>)" in html
    assert "<em>shrunk</em>" in html and "*shrunk*" not in html
    # the footer names the run
    for item in ("<dt>Generated</dt><dd>2026-11-16</dd>", "<dt>Target week</dt><dd>2026-11-16</dd>",
                 "<dt>Rules period</dt><dd>2026-05-18</dd>", "<code>blend(0.5,1,1)</code></dd>"):
        assert item in html
    # phone + dark mode plumbing
    assert 'name="viewport"' in html and "prefers-color-scheme: dark" in html


def test_position_rows_are_ordered_by_expected_wr_and_low_coverage_is_greyed_not_hidden():
    inp = b.BriefInputs(today=TODAY, target_week=date(2026, 11, 16), since=date(2026, 11, 9))
    position = [{"archetype": "Weak", "expected_wr": 0.45, "matchup_coverage": 0.95,
                 "forecast_share": 0.1, "matches": 100},
                {"archetype": "Thin", "expected_wr": 0.60, "matchup_coverage": 0.5,
                 "forecast_share": 0.01, "matches": 9},
                {"archetype": "Solid", "expected_wr": 0.55, "matchup_coverage": 1.0,
                 "forecast_share": 0.2, "matches": 300}]
    html = rh.render(inp, position, field=[])
    page = _parse(html)
    tables = {t["name"]: t for t in page.tables}
    assert list(tables) == ["Position"]                 # no forecast: only the position table
    assert tables["Position"]["classes"] == ["low", "", ""]          # Thin first (by WR), greyed
    assert html.index("Thin") < html.index("Solid ★") < html.index("Weak ★")
    assert "No forecast has been built yet" in html
    assert "Nothing to compare: no forecast." in html


def test_report_without_any_tables_still_renders(tmp_path):
    (tmp_path / "gold").mkdir()
    text, inp = b.run(tmp_path, today=TODAY)
    html = rh.render(inp, inp.position, inp.field)
    page = _parse(html)
    assert page.tables == []
    assert "No position table yet." in html and "No matchup matrix available." in html
    assert "<dt>Model</dt><dd><code>none</code></dd>" in html
    _inline_only(html, page)


def test_write_puts_the_html_beside_the_markdown_and_the_tools_find_it(tmp_path):
    _synthetic(tmp_path, TODAY, a_share=0.6)
    text, inp = b.run(tmp_path, today=TODAY)
    assert q.brief(tmp_path / "nowhere").get("html_path") is None
    written = b.write(text, inp.target_week, tmp_path)                 # markdown only, as before
    assert set(written) == {"dated", "latest"}
    assert b.latest_report_path(tmp_path) is None
    assert q.brief(tmp_path)["html_path"] is None                      # key present, nothing yet

    html = rh.render(inp, inp.position, inp.field)
    written = b.write(text, inp.target_week, tmp_path, html=html)
    assert written["html_dated"].name == "report-2026-11-16.html"
    assert written["html_latest"].name == "report.html"
    assert written["html_latest"].read_text(encoding="utf-8") == html
    assert written["latest"].read_text(encoding="utf-8") == text
    assert sorted(p.name for p in b.brief_root(tmp_path).iterdir()) == [
        "brief-2026-11-16.md", "brief.md", "report-2026-11-16.html", "report.html"]
    assert b.latest_report_path(tmp_path) == written["html_latest"]
    assert q.brief(tmp_path)["html_path"] == str(written["html_latest"])

    # the sync summary tells Jordan what to open
    snap = ls.snapshot(tmp_path / "gold")
    out = ls.report({"gold": snap}, {"gold": snap}, "x", "x", report_path=tmp_path / ls.REPORT_FILE)
    assert f"report: open {written['html_latest'].resolve()} in a browser" in out
    out = ls.report({"gold": snap}, {"gold": snap}, "x", "x",
                    report_path=tmp_path / "elsewhere" / ls.REPORT_FILE)
    assert "report: none locally (gold/melee/brief/report.html missing)" in out
    assert "report:" not in ls.report({"gold": snap}, {"gold": snap}, "x", "x")  # as before


# -- past weeks (#66) ---------------------------------------------------------------

HREF = re.compile(r'<a href="([^"]*)">')


def test_past_weeks_list_is_relative_only_newest_first_and_cut_to_eight():
    inp = b.BriefInputs(today=TODAY, target_week=date(2026, 11, 16), since=date(2026, 11, 9))
    weeks = [date(2026, 11, 16) - timedelta(days=7 * i) for i in range(rh.PAST_WEEKS + 3)]
    html = rh.render(inp, [], [], past_weeks=list(reversed(weeks)))   # oldest first on purpose
    page = _parse(html)
    hrefs = HREF.findall(html)
    # the page's own week is not listed; the rest newest first, cut to PAST_WEEKS
    assert len(hrefs) == rh.PAST_WEEKS == 8
    assert hrefs == [f"report-{w.isoformat()}.html" for w in weeks[1:1 + rh.PAST_WEEKS]]
    assert hrefs[0] == "report-2026-11-09.html" and "report-2026-11-16.html" not in hrefs
    # relative only: no scheme, no leading slash, no directory (the watcher adds reports/
    # for the root index.html); the parser sees the same hrefs and nothing else external
    assert all(re.fullmatch(r"report-\d{4}-\d{2}-\d{2}\.html", h) for h in hrefs)
    # the parser sees the same hrefs plus the footer's three repository links (#69), nothing else
    assert page.external == hrefs + FOOTER_LINKS and len(page.scripts) == 2
    assert all(u.startswith(ALLOWED) for u in URL.findall(html))
    # placement: after the data notes, before the footer, as an unnumbered section
    assert html.index("<h2>7. Data notes</h2>") < html.index("<h2>Past weeks</h2>") \
        < html.index("<footer>")
    assert "<h2>8." not in html
    assert ">Week of 2026-11-09</a>" in html


def test_past_weeks_list_is_absent_without_dated_reports():
    inp = b.BriefInputs(today=TODAY, target_week=date(2026, 11, 16), since=date(2026, 11, 9))
    for weeks in (None, [], [date(2026, 11, 16)]):          # none, empty, only this page's week
        html = rh.render(inp, [], [], past_weeks=weeks)
        assert "Past weeks" not in html and "report-" not in html
        _inline_only(html)                      # only the footer's repository links remain


def test_past_weeks_reads_the_dated_reports_on_disk(tmp_path):
    assert b.past_weeks(tmp_path) == []                       # no brief directory yet
    _synthetic(tmp_path, TODAY, a_share=0.6)
    text, inp = b.run(tmp_path, today=TODAY)
    html = rh.render(inp, inp.position, inp.field)
    b.write(text, inp.target_week, tmp_path, html=html)
    root = b.brief_root(tmp_path)
    (root / "report-2026-11-09.html").write_text("old", encoding="utf-8")
    (root / "report-2026-11-02.html").write_text("older", encoding="utf-8")
    (root / "report-draft.html").write_text("not a week", encoding="utf-8")   # ignored
    assert b.past_weeks(tmp_path) == [date(2026, 11, 16), date(2026, 11, 9), date(2026, 11, 2)]
    # what build_brief.py does: the list from disk into the page; this week's own entry drops
    html = rh.render(inp, inp.position, inp.field, past_weeks=b.past_weeks(tmp_path))
    assert [h for h in HREF.findall(html) if h.startswith("report-")] == \
        ["report-2026-11-09.html", "report-2026-11-02.html"]
    assert all(u.startswith(ALLOWED) for u in URL.findall(html))


# -- the trust header and "what changed" (#67) --------------------------------------

def _before_section_one(html: str) -> str:
    return html.split("<main>")[1].split("<h2>1. ")[0]


def test_trust_header_renders_the_fixture_counts_and_what_changed_leads(tmp_path):
    """The strip under the title carries the brief's trust lines (same helper, same
    numbers: 2 events, 4 lists, 50 known matches, 1 of 1 pair dense, 100% covered),
    then "What changed" is the first h2, before section 1; no badge while the period has
    paper. The page's own period paragraph is gone (the strip names the period)."""
    _synthetic(tmp_path, TODAY, a_share=0.6)
    text, inp = b.run(tmp_path, today=TODAY, env={})
    html = rh.render(inp, inp.position, inp.field)
    page = _parse(html)
    _inline_only(html, page)
    top = _before_section_one(html)
    assert top.index("<h1>") < top.index('<ul class="trust"') \
        < top.index("<h2>What changed since last week</h2>")
    assert '<li class="as_of"><b>Data as of:</b> 2026-11-16 (local build); refreshes twice a ' \
        "day.</li>" in top
    assert ("<li class=\"period\"><b>Rules period:</b> 2026-05-18 — the rules deciding each list's "
            "archetype.</li>") in top
    assert ('<li class="paper"><b>Paper data this period:</b> 2 Melee events, 4 usable lists, '
            "50 Modern Swiss matches with both decks known; last paper event 2026-11-13.</li>"
            ) in top
    assert ('<li class="mtgo"><b>MTGO data:</b> 1 event with 32 lists this week; 1 event with '
            "32 lists this period.</li>") in top
    assert ('<li class="matrix"><b>Matchup matrix:</b> 1 of 1 archetype pair has 30+ matches; '
            "decks with 90%+ coverage hold 100% of the forecast field.</li>") in top
    assert 'class="badge"' not in html and b.PAPER_DARK_BADGE not in top   # the glossary defines it
    # the same facts as the markdown, label for label
    for _key, label, line in b.trust_lines(inp):
        assert f"- {label}: {line}" in text and f"<b>{label}:</b> {rh._t(line)}" in html
    # first brief: the two bullets the markdown has, as a list
    changed = top.split("<h2>What changed since last week</h2>")[1]
    assert changed.count("<li>") == 2
    assert "<li>No earlier brief to compare against yet; movers start next week.</li>" in changed
    assert "<li>1 new MTGO top-8 bracket match joined the matrix this week" in changed
    assert "<p>" not in changed.split("</section>")[0]
    # tables and sections after it are what they were
    assert {t["name"] for t in page.tables} == {"Forecast field", "Position", rh.DECK_TABLE_LABEL,
                                                "Matchup swings", "Paper events this week"}
    assert html.count('class="fill"') == 6
    assert "<dt>Rules period</dt><dd>2026-05-18</dd>" in html         # the footer still names it

    # the following week: movers lead, the run stamp from the Actions env, code spans
    # in a model-flip bullet become <code>
    b.write(text, inp.target_week, tmp_path)
    next_monday = TODAY + timedelta(days=7)
    _synthetic(tmp_path, next_monday, a_share=0.75)
    text2, inp2 = b.run(tmp_path, today=next_monday,
                        generated_at=datetime(2026, 11, 23, 14, 5, tzinfo=UTC),
                        env={"GITHUB_RUN_NUMBER": "412"})
    inp2.previous_model = "paper_last"                                 # pretend a flip
    html2 = rh.render(inp2, inp2.position, inp2.field)
    _parse(html2)
    top2 = _before_section_one(html2)
    assert ('<b>Data as of:</b> <time datetime="2026-11-23T14:05:00Z" data-weekend="2026-11-28">'
            "2026-11-23 14:05 UTC</time> (GitHub Actions run #412); refreshes") in top2
    changed2 = top2.split("<h2>What changed since last week</h2>")[1]
    assert changed2.index("<li>Movers since the brief for the week of 2026-11-16") \
        < changed2.index("<li>Model changed: <code>paper_last</code> → <code>blend(0.5,1,1)</code>")
    assert "A +15.0 pts (now 75.0%); B -15.0 pts (now 25.0%)" in changed2
    assert changed2.count("<li>") == 3                                 # + the MTGO match


def test_paper_dark_badge_is_on_the_page_only_when_the_period_has_no_paper(tmp_path):
    _paper_dark(tmp_path, DARK_TODAY, "mtgo_recent(2)")
    rules = _rules(tmp_path / "rules", "2026-05-18", "2026-11-30")
    text, inp = b.run(tmp_path, today=DARK_TODAY, config_dir=rules, env={})
    html = rh.render(inp, inp.position, inp.field)
    _parse(html)
    top = _before_section_one(html)
    assert ('<li class="paper"><b>Paper data this period:</b> no Melee events this period yet.'
            f'<span class="badge">{b.PAPER_DARK_BADGE}</span></li>') in top
    assert html.count('class="badge"') == 1 and "--badge:" in html   # styled in both modes
    assert f"**{b.PAPER_DARK_BADGE}.**" in text                       # the markdown's version
    # one sentence, no list, when there is nothing to compare against
    changed = top.split("<h2>What changed since last week</h2>")[1].split("</section>")[0]
    assert changed.strip() == "<p>No earlier brief to compare against yet; changes start next "\
        "week.</p>"
    # the same data under the old rules: paper (stale) exists, so no badge
    text, inp = b.run(tmp_path, today=DARK_TODAY, env={},
                      config_dir=_rules(tmp_path / "rules-old", "2026-05-18"))
    html = rh.render(inp, inp.position, inp.field)
    assert 'class="badge"' not in html and "1 Melee event, 181 usable lists" in html


def test_what_changed_is_one_sentence_when_nothing_moved():
    inp = b.BriefInputs(today=TODAY, target_week=date(2026, 11, 16), since=date(2026, 11, 9),
                        model="blend(0.5,1,1)", period="2026-05-18",
                        field=[{"archetype": "A", "share": 0.6}], previous_date=date(2026, 11, 9),
                        previous_field={"A": 0.6}, previous_model="blend(0.5,1,1)",
                        previous_period="2026-05-18")
    html = rh.render(inp, [], inp.field)
    _parse(html)
    top = _before_section_one(html)
    assert f"<p>{b.nothing_changed(inp)}</p>" in top and "<li>" not in top.split('</ul>')[-1]
    assert "Nothing moved since the brief for the week of 2026-11-09" in top
    # a period change alone makes it a list again
    inp.previous_period = "2026-05-11"
    top = _before_section_one(rh.render(inp, [], inp.field))
    assert "<li>Rules period changed: 2026-05-11 → 2026-05-18;" in top
    assert "Nothing moved" not in top


# -- the track record ---------------------------------------------------------------

def _section(html: str, n: int) -> str:
    return html.split(f"<h2>{n}. ")[1].split(f"<h2>{n + 1}. ")[0]


def test_track_record_section_renders_the_scores_table_like_the_brief(tmp_path):
    _synthetic(tmp_path, TODAY, a_share=0.6)
    _write(scores_path(tmp_path), SCORES)
    text, inp = b.run(tmp_path, today=TODAY)
    html = rh.render(inp, inp.position, inp.field)
    page = _parse(html)                                   # every tag balances
    _inline_only(html, page)
    tables = {t["name"]: t for t in page.tables}
    assert tables["Track record"]["rows"] == 2
    assert tables["Track record"]["head"] == ["Target week", "Model", "Paper lists",
                                              "Log-loss (forecast / naive)",
                                              "TVD (forecast / naive)"]
    section = _section(html, 2)
    assert section.startswith("Track record</h2>")
    # the brief's own sentences, verbatim (quotes are not escaped, the markdown has none to lose)
    assert ("<p>2 real weekends forecast and scored so far; the forecast beat the naive "
            "\"same as last paper week\" guess in 1 of the 1 that had an earlier paper week "
            "to compare against.</p>") in section
    assert "TVD (total variation distance)" in section and "Log-loss is" in section
    assert b.track_record_explainer() in text and b.track_record_explainer() in section
    assert "No real weekend has been forecast and scored yet" not in section
    # the rows carry the same numbers as the markdown, the model in <code>
    assert "<td>2026-11-02</td>" in section and "<code>blend(0.5,1,1)</code>" in section
    assert '<td class="n">3.050 / 3.200</td>' in section
    assert '<td class="n">0.140 / 0.180</td>' in section
    assert '<td class="n">3.300 / –</td>' in section and '<td class="n">0.210 / –</td>' in section
    assert "Last 8 scored weekends" not in section       # two rows: nothing cut
    # the sections around it are untouched
    assert "<h2>1. Forecast field" in html and _section(html, 3).startswith("Movers</h2>")


def test_track_record_table_is_cut_to_the_latest_weekends():
    inp = b.BriefInputs(today=TODAY, target_week=date(2026, 11, 16), since=date(2026, 11, 9))
    weeks = [date(2026, 8, 3) + timedelta(days=7 * i) for i in range(b.TRACK_RECORD_ROWS + 2)]
    inp.scores = [dict(SCORES[0], target_week=w.isoformat()) for w in weeks]
    html = rh.render(inp, [], [])
    tables = {t["name"]: t for t in _parse(html).tables}
    assert tables["Track record"]["rows"] == b.TRACK_RECORD_ROWS
    section = _section(html, 2)
    assert f"{len(weeks)} real weekends forecast and scored so far" in section
    assert f"in {len(weeks)} of them." in section
    assert f"<p>Last {b.TRACK_RECORD_ROWS} scored weekends:</p>" in section
    assert "<td>2026-08-03</td>" not in section and "<td>2026-08-10</td>" not in section
    assert "<td>2026-08-17</td>" in section and f"<td>{weeks[-1].isoformat()}</td>" in section


def test_track_record_without_scores_is_the_honesty_line_and_no_table(tmp_path):
    inp = b.BriefInputs(today=TODAY, target_week=date(2026, 11, 16), since=date(2026, 11, 9))
    html = rh.render(inp, [], [])
    assert _parse(html).tables == []
    section = _section(html, 2)
    assert section.strip() == f"Track record</h2>\n<p>{b.TRACK_RECORD_EMPTY}</p>"
    assert "<table" not in section and "Log-loss is" not in section
    # the same line the markdown prints, from the same constant
    text = b.render(inp)
    md = text.split("## 2. Track record")[1].split("## 3. Movers")[0]
    assert md.strip() == b.TRACK_RECORD_EMPTY


# -- paper staleness (#49) ---------------------------------------------------------

def test_fresh_paper_adds_nothing_to_the_page(tmp_path):
    _synthetic(tmp_path, TODAY, a_share=0.6)
    text, inp = b.run(tmp_path, today=TODAY)
    html = rh.render(inp, inp.position, inp.field)
    assert "anchored on the week of" not in html and "No paper event" not in html
    assert "Most recent Melee event with" not in html
    assert "half-life 1 week(s): the age at which a week's weight has halved" in html


def test_stale_paper_sentence_and_paper_dark_line_render_like_the_brief(tmp_path):
    _paper_dark(tmp_path, DARK_TODAY, "blend(0.5,1,1)")
    text, inp = b.run(tmp_path, today=DARK_TODAY, config_dir=_rules(tmp_path / "rules",
                                                                     "2026-05-18"))
    html = rh.render(inp, inp.position, inp.field)
    _parse(html)
    one = _section(html, 1)
    assert f"<p>{PAPER_STALE}</p>" in one                 # no code or emphasis spans in it
    assert one.index("<code>blend(0.5,1,1)</code>") < one.index(PAPER_STALE) \
        < one.index('aria-label="Forecast field"')
    assert f"<p>{PAPER_DARK}</p>" in html.split("<h2>7. Data notes</h2>")[1]
    assert PAPER_STALE in text and PAPER_DARK in text     # the same sentences as the markdown


def test_period_without_paper_renders_the_mtgo_only_sentence(tmp_path):
    _paper_dark(tmp_path, DARK_TODAY, "mtgo_recent(2)")
    rules = _rules(tmp_path / "rules", "2026-05-18", "2026-11-30")
    text, inp = b.run(tmp_path, today=DARK_TODAY, config_dir=rules)
    html = rh.render(inp, inp.position, inp.field)
    _parse(html)
    one = _section(html, 1)
    assert "<p>" + PAPER_NONE.replace("`mtgo_recent(2)`", "<code>mtgo_recent(2)</code>") + "</p>" \
        in one
    assert "anchored on" not in one
    assert f"<p>{PAPER_DARK}</p>" in html.split("<h2>7. Data notes</h2>")[1]


# -- the matchup heatmap -----------------------------------------------------------

CELL = re.compile(r'<g class="cell ([^"]+)"><title>([^<]*)</title>.*?</g>')


def _cells(html: str) -> list[tuple[str, str, str]]:
    """(class, title, inner svg) for every cell, in document order."""
    return [(m.group(1), m.group(2), m.group(0)) for m in CELL.finditer(html)]


def test_heat_class_bands_are_five_points_wide_and_thin_cells_are_nodata():
    assert rh.heat_class(0.5, 100) == "c-0"
    assert rh.heat_class(0.524, 100) == "c-0" and rh.heat_class(0.476, 100) == "c-0"
    assert rh.heat_class(0.526, 100) == "c-p1" and rh.heat_class(0.474, 100) == "c-n1"
    assert rh.heat_class(0.59, 51) == "c-p2" and rh.heat_class(0.41, 51) == "c-n2"
    assert rh.heat_class(0.66, 30) == "c-p3" and rh.heat_class(0.70, 30) == "c-p4"
    assert rh.heat_class(0.95, 500) == "c-p4" and rh.heat_class(0.05, 500) == "c-n4"
    assert rh.heat_class(0.9, 19) == "nodata"          # one short of the floor
    assert rh.heat_class(0.9, 20) == "c-p4"
    assert rh.heat_class(None, 0) == "nodata"
    assert rh.heat_class(0.5, 1000, mirror=True) == "mirror"


def test_heatmap_from_the_fixture_has_two_by_two_cells_with_the_matrix_numbers(tmp_path):
    _synthetic(tmp_path, TODAY, a_share=0.6)
    text, inp = b.run(tmp_path, today=TODAY)
    html = rh.render(inp, inp.position, inp.field)
    _parse(html)                                          # the svg tags balance too
    cells = _cells(html)
    assert len(cells) == 4                                # 2 archetypes -> 2 x 2
    assert [c[0] for c in cells] == ["mirror", "c-p2", "c-n2", "mirror"]
    # A vs B: (31 + 5) / 61 = 59%, 51 matches of which one is the MTGO bracket match
    cls, title, svg = cells[1]
    assert title == "A vs B: 59.0% shrunk (31 of 51 raw, 60.8%); 51 matches: 50 paper, 1 MTGO"
    assert ">59%</text>" in svg and ">51</text>" in svg
    assert "B vs A: 41.0% shrunk (20 of 51 raw, 39.2%); 51 matches: 50 paper, 1 MTGO" in html
    # the diagonal: neutral, a dash, and the title says why
    assert cells[0][1] == "A mirror: counts 50% by definition; no matches recorded this period"
    assert ">—</text>" in cells[0][2]
    # legend and the shrinkage sentence the brief uses
    assert "pulled toward 50% by ten imaginary even matches" in html
    assert "≤32.5%" in html and "47.5%–52.5%" in html and "≥67.5%" in html
    assert 'id="nodata-hatch"' in html and "no data (under 20 matches" in html
    _inline_only(html)                                    # still nothing external


def _pair(a, o, n, wins, mtgo=0):
    wr = (wins + 5) / (n + 10)
    return [{"period": "p", "archetype": a, "opponent": o, "is_mirror": False, "matches": n,
             "mtgo_matches": mtgo, "wins": wins, "win_rate": wins / n, "win_rate_shrunk": wr},
            {"period": "p", "archetype": o, "opponent": a, "is_mirror": False, "matches": n,
             "mtgo_matches": mtgo, "wins": n - wins, "win_rate": 1 - wins / n,
             "win_rate_shrunk": 1 - wr}]


def test_heatmap_shows_the_top_twelve_by_forecast_share_and_hatches_thin_cells():
    names = [f"Deck {i:02d}" for i in range(14)]
    field = [{"archetype": n, "share": 0.14 - 0.01 * i} for i, n in enumerate(names)]
    rows = []
    for i, a in enumerate(names):
        rows.append({"period": "p", "archetype": a, "opponent": a, "is_mirror": True,
                     "matches": 10, "mtgo_matches": 0, "wins": 5, "win_rate": 0.5,
                     "win_rate_shrunk": 0.5})
        for o in names[i + 1:]:
            rows += _pair(a, o, 40, 30, mtgo=7)            # 35/50 = 70% -> c-p4
    # Deck 00 vs Deck 01 is thin: 5 matches, replace the 40-match pair
    rows = [r for r in rows if {r["archetype"], r["opponent"]} != {"Deck 00", "Deck 01"}]
    rows += _pair("Deck 00", "Deck 01", 5, 5)
    # Deck 13 (the 14th by share) never met Deck 12: no row at all
    rows = [r for r in rows if {r["archetype"], r["opponent"]} != {"Deck 12", "Deck 13"}]

    inp = b.BriefInputs(today=TODAY, target_week=date(2026, 11, 16), since=date(2026, 11, 9),
                        period="p", matchups_now=rows)
    # order: forecast share, cut at 12 -> Deck 12 and Deck 13 are not shown
    assert rh.matrix_order(rows, field) == names[:12]
    html = rh.render(inp, [], field)
    _parse(html)
    cells = _cells(html)
    assert len(cells) == 144
    assert "Deck 12" not in html and "Deck 13" not in html
    # the diagonal is every 13th cell, neutral
    assert all(cells[k][0] == "mirror" for k in range(0, 144, 13))
    assert sum(c[0] == "mirror" for c in cells) == 12
    # Deck 00 vs Deck 01 (second cell of the first row) is thin: hatched, still numbered
    cls, title, svg = cells[1]
    assert cls == "nodata" and ">67%</text>" in svg and ">5</text>" in svg
    assert title.endswith("; 5 matches: 5 paper, 0 MTGO; under 20 matches, not enough to read")
    assert cells[12][0] == "nodata"                        # and its transpose
    # every other off-diagonal cell is a strong favourite one way or the other
    others = [c for k, c in enumerate(cells) if k % 13 and k not in (1, 12)]
    assert {c[0] for c in others} == {"c-p4", "c-n4"}
    assert "40 matches: 33 paper, 7 MTGO" in others[0][1]
    assert "ordered by forecast share" in html

    # Without a forecast the axes fall back to matches played, and a pair that never met
    # is a cell too ("no matches recorded"), never a hole in the grid.
    thin = [r for r in rows if r["archetype"] in ("Deck 12", "Deck 13", "Deck 00")
            and r["opponent"] in ("Deck 12", "Deck 13", "Deck 00")]
    assert rh.matrix_order(thin, []) == ["Deck 00", "Deck 12", "Deck 13"]   # 80, 40, 40 matches
    inp.matchups_now = thin
    html = rh.render(inp, [], [])
    cells = _cells(html)
    assert len(cells) == 9 and "ordered by matches played" in html
    assert cells[5][1] == "Deck 12 vs Deck 13: no matches recorded this period"
    assert cells[5][0] == "nodata" and ">–</text>" in cells[5][2] and ">0</text>" in cells[5][2]
    assert rh.matrix_order([], []) == []


# -- method, glossary, footer links and the feedback template (#69) -----------------

GLOSSARY_TERMS = ["log-loss", "tvd", "shrunk win rate", "coverage", "half-life",
                  "saturation share", "paper-dark", "imputed"]   # what the issue lists


def _tail(html: str) -> str:
    return html.split("<h2>7. Data notes</h2>")[1]


def test_method_has_six_paragraphs_from_the_brief_helpers_and_sits_before_the_glossary(tmp_path):
    _synthetic(tmp_path, TODAY, a_share=0.6)
    text, inp = b.run(tmp_path, today=TODAY)
    html = rh.render(inp, inp.position, inp.field)
    _parse(html)
    tail = _tail(html)
    assert tail.index('<h2 id="method">Method</h2>') \
        < tail.index('<h2 id="glossary">Glossary</h2>') < tail.index("<footer>")
    method = tail.split('<section class="method">')[1].split("</section>")[0]
    assert method.count("<p>") == 6
    for lead in ("Where the data comes from", "How decks are named", "How the matchup matrix is "
                 "built", "How the forecast is chosen", "How positioning and saturation are "
                 "computed", "What the track record shows"):
        assert f"<strong>{lead}.</strong>" in method
    # the shared sentences, from the helpers (and therefore in the markdown too)
    for sentence in (b.position_explainer(), b.SATURATION_NOTE, b.TRACK_RECORD_EMPTY,
                     b.SHRINKAGE, b._backtest_sentence(inp)):
        assert sentence in text and rh._t(sentence) in method, sentence
    assert b.track_record_explainer() in method          # the markdown prints it once scored
    assert "<code>blend(0.5,1,1)</code> — 50% paper" in method
    assert "MTGO lists never count toward meta share" in method
    assert "within 7 days" in method and "at least 150 lists" in method
    assert "refreshes twice a day" in method and "the rules deciding each list" in method
    # the shrinkage sentence is one constant, used by the explainer and the method alike
    assert b.SHRINKAGE in b.position_explainer()
    assert "<em>shrunk</em>" in method and "*shrunk*" not in html


def test_method_without_a_forecast_or_scores_says_so(tmp_path):
    inp = b.BriefInputs(today=TODAY, target_week=date(2026, 11, 16), since=date(2026, 11, 9))
    html = rh.render(inp, [], [])
    _parse(html)
    method = _tail(html).split('<section class="method">')[1].split("</section>")[0]
    assert method.count("<p>") == 6
    assert "no model (no forecast yet)" in method and "<code>" not in method.split("</p>")[3]
    assert rh._t(b.TRACK_RECORD_EMPTY) in method
    # with scores, the record sentence joins the sixth paragraph
    inp.scores = SCORES
    method = _tail(rh.render(inp, [], [])).split('<section class="method">')[1]
    assert rh._t(b.track_record_sentence(b.track_record(SCORES))) in method
    assert b.TRACK_RECORD_EMPTY not in method


def test_glossary_defines_every_term_in_one_sentence_each():
    inp = b.BriefInputs(today=TODAY, target_week=date(2026, 11, 16), since=date(2026, 11, 9))
    html = rh.render(inp, [], [])
    _parse(html)
    dl = _tail(html).split('<dl class="glossary">')[1].split("</dl>")[0]
    terms = re.findall(r"<dt>(.*?)</dt>", dl)
    defs = re.findall(r"<dd>(.*?)</dd>", dl)
    assert len(terms) == len(defs) == len(rh.glossary()) >= len(GLOSSARY_TERMS)
    lowered = [t.lower() for t in terms]
    for want in GLOSSARY_TERMS:
        assert any(want in t for t in lowered), want
    for term, text in zip(terms, defs, strict=True):
        assert text.strip().endswith("."), term
        assert len(text) < 320, term                       # one sentence, not a paragraph
    # the brief's own words where it has them
    assert rh._t(b.SATURATION_NOTE) in dl and "&gt; 100%" in dl
    assert "pulled toward 50% by ten imaginary even matches" in dl
    assert "0 = every share exactly right, 1 = nothing right" in dl
    assert b.PAPER_DARK_BADGE in dl and 'class="badge"' not in dl
    assert "under 90%" in dl and "within 7 days" in dl


def test_footer_links_are_exactly_the_three_repo_urls_and_the_data_credit(tmp_path):
    _synthetic(tmp_path, TODAY, a_share=0.6)
    text, inp = b.run(tmp_path, today=TODAY)
    html = rh.render(inp, inp.position, inp.field)
    page = _parse(html)
    _inline_only(html, page)
    footer = html.split("<footer>")[1].split("</footer>")[0]
    hrefs = re.findall(r'<a href="([^"]*)"', footer)
    assert hrefs == FOOTER_LINKS == [
        ALLOWED + "/issues/new?template=feedback.yml", ALLOWED,
        ALLOWED + "/blob/main/docs/architecture.md"]
    assert re.findall(r'<a href="[^"]*"', html) == re.findall(r'<a href="[^"]*"', footer)
    assert ">Feedback</a>" in footer and ">Method and code</a>" in footer \
        and ">Design record</a>" in footer
    assert "Paper data from Melee.gg" in footer and "online data from mtgo.com" in footer
    assert "<dt>Rules period</dt><dd>2026-05-18</dd>" in footer   # the run facts stayed
    # the markdown brief did not change: no links, no method, no glossary
    assert "http" not in text and "Glossary" not in text and "## Method" not in text


def test_feedback_issue_template_is_valid_yaml_with_the_three_fields():
    import yaml
    path = Path(__file__).resolve().parents[1] / ".github" / "ISSUE_TEMPLATE" / "feedback.yml"
    form = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert form["name"] and form["title"] == "Feedback: " and form["labels"] == ["feedback"]
    fields = [f for f in form["body"] if f["type"] != "markdown"]
    assert [(f["id"], f["type"]) for f in fields] == [
        ("where", "input"), ("expected", "textarea"), ("saw", "textarea"), ("more", "textarea")]
    assert [f["validations"]["required"] for f in fields] == [True, True, True, False]
    for f in fields:
        assert f["attributes"]["label"].endswith("?")
    # the page's feedback link opens this very template
    assert rh.FEEDBACK_URL.endswith("?template=" + path.name)


# -- "Your deck" (#68) ---------------------------------------------------------------

def _blob(html: str) -> dict:
    raw = html.split(f'<script type="application/json" id="{rh.DATA_ID}">')[1].split("</script>")[0]
    assert "</" not in raw and "<!--" not in raw
    return json.loads(raw)


def _deck_view(html: str) -> str:
    return html.split('<div id="deck-view"')[1].split('<p class="muted small">Matchup win rates')[0]


def _inner(view: str) -> str:
    return view.split(">", 1)[1].rsplit("</div>", 1)[0]


def _fixture_page(tmp_path):
    _synthetic(tmp_path, TODAY, a_share=0.6)
    text, inp = b.run(tmp_path, today=TODAY)
    inp.position.append({"archetype": "C", "expected_wr": 0.58, "matchup_coverage": 0.4,
                         "forecast_share": 0.0, "matches": 7})
    return inp, rh.render(inp, inp.position, inp.field)


def test_your_deck_blob_has_one_entry_per_positioned_archetype_and_the_matchup_rows(tmp_path):
    inp, html = _fixture_page(tmp_path)
    _inline_only(html)
    data = _blob(html)
    assert set(data) == {"decks", "field", "matchups", "rules"}
    assert [d["archetype"] for d in data["decks"]] == [p["archetype"] for p in inp.position]
    a, b_, c = data["decks"]
    drv_a = a.pop("drivers")
    assert a == {"archetype": "A", "forecast_share": 0.6, "expected_wr": 0.54,
                 "matchup_coverage": 1.0, "matches": 50, "saturation_share": None}
    # #77: each deck carries forecast.drivers with the page's 10-match floor, points at 0.1
    assert drv_a == {"positive": [{"opponent": "B", "share": 0.4, "win_rate": 36 / 61,
                                   "matches": 51, "points": 3.6}], "negative": []}
    assert b_["drivers"] == {"positive": [], "negative": [
        {"opponent": "A", "share": 0.6, "win_rate": 25 / 61, "matches": 51, "points": -5.4}]}
    assert c["drivers"] == {"positive": [], "negative": []}
    assert "saturation_share" not in c                       # C predates the column: no key
    assert data["field"] == [{"archetype": "A", "share": 0.6}, {"archetype": "B", "share": 0.4}]
    assert [set(m) for m in data["matchups"]] == [{"a", "b", "win_rate_shrunk", "matches",
                                                   "imputed_matches", "mtgo_matches"}] * 2
    assert data["matchups"][0] == {"a": "A", "b": "B", "win_rate_shrunk": 36 / 61, "matches": 51,
                                   "imputed_matches": 0, "mtgo_matches": 1}
    assert data["rules"] == {"min_matches": 10, "favorable": 0.55, "unfavorable": 0.45,
                             "min_coverage": 0.9}
    # the same rows the heatmap drew, nothing else: mirrors are not shipped
    assert all(m["a"] != m["b"] for m in data["matchups"])
    # small: the fixture's blob is under 2 KB, and a 60-deck period with every pair met is
    # well under the 1 MB the issue allows (it is served inline, from Pages or a local file)
    assert len(rh.data_blob(data).encode()) < 2_000
    names = [f"Some Long Archetype Name {i:02d}" for i in range(60)]
    big_pos = [{"archetype": n, "expected_wr": 0.5, "matchup_coverage": 1.0,
                "forecast_share": 1 / 60, "matches": 1000, "saturation_share": 0.2} for n in names]
    big_field = [{"archetype": n, "share": 1 / 60} for n in names]
    big_rows = [r for i, a in enumerate(names) for o in names[i + 1:] for r in _pair(a, o, 40, 21)]
    big = rh.data_blob(rh.deck_data(big_pos, big_field, big_rows))
    assert len(big_rows) == 60 * 59 and 100_000 < len(big.encode()) < 600_000


def test_your_deck_blob_escapes_script_closers_and_comment_openers():
    pos = [{"archetype": "</script><!--x", "expected_wr": 0.5, "matchup_coverage": 1.0,
            "forecast_share": 1.0, "matches": 1, "saturation_share": None}]
    data = rh.deck_data(pos, [{"archetype": "</script><!--x", "share": 1.0}], [])
    blob = rh.data_blob(data)
    assert "</" not in blob and "<!--" not in blob and "<\\/script>" in blob
    assert json.loads(blob) == data
    html = rh.render(b.BriefInputs(today=TODAY, target_week=date(2026, 11, 16),
                                   since=date(2026, 11, 9)), pos, data["field"])
    page = _parse(html)                                      # the parser sees two scripts only
    _inline_only(html, page)
    assert '<option value="&lt;/script&gt;&lt;!--x" selected>' in html


def test_default_deck_is_the_best_positioned_with_coverage_else_the_largest_share():
    assert rh.default_deck([]) is None
    pos = [{"archetype": "Thin", "expected_wr": 0.6, "matchup_coverage": 0.5, "forecast_share": .3},
           {"archetype": "Solid", "expected_wr": 0.55, "matchup_coverage": 0.9,
            "forecast_share": 0.1},
           {"archetype": "Weak", "expected_wr": 0.45, "matchup_coverage": 1.0,
            "forecast_share": 0.2}]
    assert rh.default_deck(pos) == "Solid"                   # best WR among coverage >= 90%
    assert rh.default_deck(pos[:1]) == "Thin"                # nobody covered: the top share
    pos[1]["matchup_coverage"] = pos[2]["matchup_coverage"] = 0.8
    assert rh.default_deck(pos) == "Thin"


def test_verdicts_rows_and_the_two_driver_lists_come_from_forecast_drivers_over_ten_matches():
    assert rh.verdict(0.55, 10) == "favorable" and rh.verdict(0.549, 10) == "even"
    assert rh.verdict(0.45, 10) == "unfavorable" and rh.verdict(0.451, 10) == "even"
    assert rh.verdict(0.9, 9) == "thin" and rh.verdict(None, 0) == "thin"
    field = [{"archetype": n, "share": s} for n, s in
             (("Me", 0.10), ("Big", 0.30), ("Mid", 0.20), ("Small", 0.05), ("Unmet", 0.08),
              ("Tiny", 0.02))]
    rows = (_pair("Me", "Big", 50, 20, mtgo=4)        # 25/60 = 41.7%: costs .30 x .083 = 2.5 pts
            + _pair("Me", "Mid", 30, 11)              # 16/40 = 40%:   costs .20 x .10 = 2.0 pts
            + _pair("Me", "Small", 20, 2)             # 7/30 = 23.3%:  costs .05 x .267 = 1.3 pts
            + _pair("Me", "Tiny", 100, 10)            # 15/110 = 13.6%: costs .02 x .364 = 0.7 pts
            + _pair("Me", "Fringe", 9, 0)             # 5/19 = 26%, 9 matches: thin, left out
            + _pair("Me", "Prey", 40, 30)             # 35/50 = 70%: favorable, not in the field
            + _pair("Big", "Mid", 10, 5))             # not Me's row
    for r in rows:
        if r["archetype"] == "Me" and r["opponent"] == "Big":
            r["imputed_matches"] = 3
    pos = [{"archetype": a, "expected_wr": 0.5, "matchup_coverage": 0.92, "forecast_share": s,
            "matches": 1, "saturation_share": 0.34} for a, s in (("Me", 0.1), ("Big", 0.3))]
    data = rh.deck_data(pos, field, rows)
    assert {(m["a"], m["b"]) for m in data["matchups"]} == {
        ("Me", "Big"), ("Me", "Mid"), ("Me", "Small"), ("Me", "Tiny"), ("Me", "Fringe"),
        ("Me", "Prey"), ("Big", "Me"), ("Big", "Mid")}           # rows of positioned decks only
    me = rh.deck_rows("Me", data)
    # by the opponent's forecast share, then matches, then name; an unmet field deck is a
    # 0-match row, decks outside the field (share 0) come last
    assert [r["opponent"] for r in me] == ["Big", "Mid", "Unmet", "Small", "Tiny", "Prey",
                                           "Fringe"]
    assert [r["verdict"] for r in me] == ["unfavorable", "unfavorable", "thin", "unfavorable",
                                          "unfavorable", "favorable", "thin"]
    assert me[0]["imputed"] == 3 and me[0]["mtgo"] == 4 and me[2]["matches"] == 0
    assert me[2]["win_rate"] is None and "cost" not in me[2]    # no share x margin here (#77)
    # #77: the lists are forecast.drivers itself, top 3 each side with >= 10 matches (Fringe's
    # 9 are out, Tiny is fourth), points rounded to the 0.1 the page prints
    drv = data["decks"][0]["drivers"]
    assert drv == rh.deck_drivers(field, rows, "Me")
    assert [(d["opponent"], d["points"]) for d in drv["negative"]] == [
        ("Big", -2.5), ("Mid", -2.0), ("Small", -1.3)]
    full = drivers(field, rows, "Me", top=3, min_matches=rh.DECK_MIN_MATCHES)
    assert [d["opponent"] for d in full["negative"]] == [d["opponent"] for d in drv["negative"]]
    assert drv["positive"] == []                              # Prey is outside the field
    # the rendered view carries exactly those, in that order, with the words a player reads
    view = rh.deck_view("Me", data)
    assert view.startswith('<p class="summary"><strong>Me</strong> — forecast share 10.0% of the '
                           "field; expected win rate 50.0% against the forecast field; favored "
                           "up to ~34%; coverage 92%.</p>")
    assert re.findall(r'<tr class="(\w+)">', view) == [r["verdict"] for r in me]
    assert '<td class="n">50<small> (3 imputed, 4 MTGO)</small></td>' in view
    assert '<td class="n">30</td>' in view and '<td class="n">0</td>' in view
    assert '<td class="n">–</td><td class="n">0</td><td class="verdict"><span class="sw nodata" ' \
        'aria-hidden="true"></span>too few matches</td>' in view
    assert re.findall(r"<li><strong>(\w+)</strong>", view) == ["Big", "Mid", "Small"]
    assert ("<li><strong>Big</strong>: 41.7% over 50 matches, on 30.0% of the field — costs about "
            "2.5 points of expected win rate.</li>") in view
    # both headings, side by side; an empty side says "None yet" instead of an empty list
    assert ('<div class="drivers"><div><h3>What beats you</h3><ol class="beats">') in view
    assert ("<div><h3>What carries you</h3><p>None yet: no matchup with 10 or more matches is "
            "above 50% for Me this period.</p></div></div>") in view
    assert "What beats you most" not in view
    assert rh.deck_view("Nobody", data) == ""
    # low coverage says so in the summary
    pos[0]["matchup_coverage"] = 0.4
    assert "coverage 40% (under 90%: too little of the field is known to rank by).</p>" in \
        rh.deck_view("Me", rh.deck_data(pos, field, rows))


def test_your_deck_section_pre_renders_the_default_deck_from_the_blob(tmp_path):
    """The default deck's view is server-rendered between the position table and the
    heatmap; re-rendering it in Python from the parsed blob gives the identical markup, so
    the blob carries everything the script needs (the JS-free half of the comparison)."""
    inp, html = _fixture_page(tmp_path)
    data = _blob(html)
    assert html.index('aria-label="Position"') \
        < html.index('<section class="deck" id="your-deck">') < html.index("<h2>Your deck</h2>") \
        < html.index(f'id="{rh.DATA_ID}"') < html.index("<h2>5. Matchups</h2>")
    assert "<h2>8." not in html                              # unnumbered, like "What changed"
    assert rh.default_deck(inp.position) == "A"
    view = _deck_view(html)
    assert view.startswith(' data-deck="A">')
    assert _inner(view) == rh.deck_view("A", data)
    # the select: every positioned deck, alphabetical, the default selected; a noscript note
    assert ('<select id="deck-select" name="deck"><option value="A" selected>A</option>'
            '<option value="B">B</option><option value="C">C</option></select>') in html
    assert "<noscript>" in html and "this shows A." in html
    assert '<label for="deck-select">Deck</label>' in html
    # the fixture's numbers: A is favored against B on 51 matches, one of them MTGO
    assert ('<tr class="favorable"><td class="archetype">B</td><td class="n">40.0%</td>'
            '<td class="n">59.0%</td><td class="n">51<small> (1 MTGO)</small></td>') in view
    assert "None yet: no deck with 10 or more matches beats A this period." in view
    assert ("<h3>What carries you</h3><ol class=\"beats\"><li><strong>B</strong>: 59.0% over 51 "
            "matches, on 40.0% of the field — adds about 3.6 points of expected win rate.</li>"
            "</ol>") in view
    # B's view, the one the script renders on change, loses to A by 5.4 points
    assert ("<li><strong>A</strong>: 41.0% over 51 matches, on 60.0% of the field — costs about "
            "5.4 points of expected win rate.</li>") in rh.deck_view("B", data)
    assert "contribution = that deck's forecast share × how far the matchup sits from 50%" in html
    # the note under the view and the script tags
    assert "Choosing a deck puts <code>#deck=…</code> in the address" in html
    assert html.count("<script>") == 1 and 'window.mtgmetaDeck' in html
    assert "</script" not in rh.DECK_SCRIPT
    # the markdown brief did not change
    assert "Your deck" not in b.render(inp) and "deck-select" not in b.render(inp)


def test_your_deck_without_a_position_table_is_one_sentence_and_an_empty_blob():
    inp = b.BriefInputs(today=TODAY, target_week=date(2026, 11, 16), since=date(2026, 11, 9),
                        matchups_now=_pair("A", "B", 40, 20),
                        period="p")
    html = rh.render(inp, [], [{"archetype": "A", "share": 1.0}])
    _inline_only(html)
    section = html.split('<section class="deck"')[1].split("</section>")[0]
    assert "<p>No position table yet, so no deck to pick.</p>" in section
    assert "<select" not in html and 'id="deck-view"' not in html
    assert _blob(html) == {"decks": [], "field": [], "matchups": [], "rules": _blob(html)["rules"]}
    # positioned but never met anyone: the view says so instead of an empty table
    pos = [{"archetype": "Solo", "expected_wr": 0.5, "matchup_coverage": 1.0,
            "forecast_share": 1.0, "matches": 0, "saturation_share": None}]
    html = rh.render(inp, pos, [{"archetype": "Solo", "share": 1.0}])
    assert "<p>No matchups recorded for Solo this period.</p>" in html
    assert [t["name"] for t in _parse(html).tables] == ["Forecast field", "Position"]
    assert "None yet: no deck with 10 or more matches beats Solo this period." in html
    assert "None yet: no matchup with 10 or more matches is above 50% for Solo this period." \
        in html


def _launch(p):
    """Chromium as the Melee browser tests find it: Playwright's own, else the system
    Chrome, else skip."""
    import glob
    import os
    kw = {}
    exes = glob.glob("/opt/pw-browsers/chromium-*/chrome-linux*/chrome")
    if exes:
        kw["executable_path"] = exes[0]
    try:
        return p.chromium.launch(**kw)
    except Exception as exc:                               # no bundled browser (CI)
        if "Executable doesn't exist" not in str(exc):
            raise
    if os.path.exists("/usr/bin/google-chrome"):
        try:
            return p.chromium.launch(executable_path="/usr/bin/google-chrome")
        except Exception:
            pass
    pytest.skip("Chromium not installed")


def test_your_deck_script_rerenders_on_change_updates_the_hash_and_matches_python(tmp_path):
    """Headless Chromium: choosing another deck swaps the view for the script's render of
    it — which is, string for string, what the Python renderer gives — and writes
    #deck=<name> to the address; a page opened with the hash restores that deck."""
    pytest.importorskip("playwright.sync_api")
    from playwright.sync_api import sync_playwright

    names = [f"Deck {i:02d}" for i in range(14)] + ["Ampersand & Co", "O'Neill's <Pile>"]
    field = [{"archetype": n, "share": 0.08 - 0.004 * i} for i, n in enumerate(names)]
    rows = []
    for i, a in enumerate(names):
        for j, o in enumerate(names[i + 1:], start=i + 1):
            rows += _pair(a, o, 7 + 5 * ((i + j) % 9), (i * 7 + j * 3) % (7 + 5 * ((i + j) % 9)),
                          mtgo=(i + j) % 3)
    rows[0]["imputed_matches"] = 2
    position = [{"archetype": n, "expected_wr": 0.5 + 0.01 * (i % 5 - 2),
                 "matchup_coverage": 0.9 + 0.01 * (i % 10), "forecast_share": f["share"],
                 "matches": 100, "saturation_share": None if i % 4 else 0.01 * i}
                for i, (n, f) in enumerate(zip(names, field, strict=True))]
    inp = b.BriefInputs(today=TODAY, target_week=date(2026, 11, 16), since=date(2026, 11, 9),
                        period="p", matchups_now=rows)
    html = rh.render(inp, position, field)
    _inline_only(html)
    data = _blob(html)
    default = rh.default_deck(position)
    path = tmp_path / "report.html"
    path.write_text(html, encoding="utf-8")

    with sync_playwright() as p:
        browser = _launch(p)
        page = browser.new_page(viewport={"width": 390, "height": 800})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(path.resolve().as_uri())
        assert page.evaluate("location.hash") == ""
        assert page.input_value("#deck-select") == default
        # the script's render is the Python render, for every deck (names with &, ' and <
        # included), and its percent formatting is Python's
        for name in names:
            assert page.evaluate("n => window.mtgmetaDeck.render(n)", name) == \
                rh.deck_view(name, data), name
        for x in (0.0, 0.1225, 0.0625, 0.125, 0.5, 0.59016393, 1 / 3, 0.995, 0.9999, 1.0):
            assert page.evaluate("x => window.mtgmetaDeck.pct(x)", x) == rh._pct(x), x
            assert page.evaluate("x => window.mtgmetaDeck.pct(x, 0)", x) == rh._pct(x, 0), x
        # choosing a deck swaps the view and writes the hash
        page.select_option("#deck-select", "Deck 07")
        assert page.evaluate("location.hash") == "#deck=Deck%2007"
        assert page.get_attribute("#deck-view", "data-deck") == "Deck 07"
        rows07 = page.eval_on_selector_all(
            "#deck-view tbody tr", "trs => trs.map(tr => [tr.className, tr.cells[0].textContent, "
                                   "tr.cells[4].textContent])")
        want = rh.deck_rows("Deck 07", data)
        assert rows07 == [[r["verdict"], r["opponent"], rh.VERDICT_WORDS[r["verdict"]]]
                          for r in want]
        assert [r["opponent"] for r in want] != sorted(r["opponent"] for r in want)  # by share
        assert page.text_content("#deck-view p.summary").startswith("Deck 07 — forecast share ")
        lists = page.eval_on_selector_all(
            "#deck-view div.drivers > div", "ds => ds.map(d => [d.querySelector('h3').textContent,"
            " [...d.querySelectorAll('li strong')].map(e => e.textContent)])")
        drv07 = next(d for d in data["decks"] if d["archetype"] == "Deck 07")["drivers"]
        assert lists == [["What beats you", [d["opponent"] for d in drv07["negative"]]],
                         ["What carries you", [d["opponent"] for d in drv07["positive"]]]]
        assert len(lists[0][1]) == 3 and len(lists[1][1]) == 3
        page.select_option("#deck-select", "O'Neill's <Pile>")
        assert page.evaluate("decodeURIComponent(location.hash)") == "#deck=O'Neill's <Pile>"
        assert page.text_content("#deck-view p.summary strong") == "O'Neill's <Pile>"
        # a shared link restores the deck; a bad one is ignored
        page.goto(path.resolve().as_uri() + "#deck=Deck%2011")
        assert page.input_value("#deck-select") == "Deck 11"
        assert page.get_attribute("#deck-view", "data-deck") == "Deck 11"
        page.goto("about:blank")                      # a hash-only goto would not reload
        page.goto(path.resolve().as_uri() + "#deck=Nope")
        assert page.input_value("#deck-select") == default
        assert page.get_attribute("#deck-view", "data-deck") == default
        # the phone layout has no horizontal page scroll (the table scrolls inside its wrapper)
        assert page.evaluate("document.documentElement.scrollWidth") <= 390
        browser.close()
    assert errors == []


# -- the out-of-date notice (#75) ----------------------------------------------------

def _stale_page(generated_at: datetime | None) -> str:
    inp = b.BriefInputs(today=TODAY, target_week=date(2026, 11, 16), since=date(2026, 11, 9),
                        period="p", generated_at=generated_at)
    return rh.render(inp, [], [])


def test_trust_strip_carries_the_build_time_as_one_time_element_in_utc():
    """The "Data as of" stamp is wrapped in one <time datetime="…Z"> inside the trust strip,
    in UTC whatever the stamp's zone; the visible text is unchanged; a replayed brief
    (no clock time) has no <time> at all. The inline rule still holds (two scripts)."""
    est = timezone(timedelta(hours=-5))
    html = _stale_page(datetime(2026, 12, 20, 15, 17, 42, tzinfo=est))
    _inline_only(html)
    strip = html.split('<ul class="trust"')[1].split("</ul>")[0]
    assert html.count("<time") == 1 and strip.count("<time") == 1
    assert ('<b>Data as of:</b> <time datetime="2026-12-20T20:17:42Z" data-weekend="2026-11-21">'
            "2026-12-20 20:17 UTC</time> (local build); refreshes twice a day.") in strip
    assert re.sub(r"<[^>]+>", "", strip.split('<li class="as_of">')[1].split("</li>")[0]) == \
        "Data as of: 2026-12-20 20:17 UTC (local build); refreshes twice a day."
    naive = _stale_page(datetime(2026, 12, 20, 20, 17))              # naive = UTC
    assert '<time datetime="2026-12-20T20:17:00Z"' in naive
    none = _stale_page(None)
    _inline_only(none)
    assert "<time" not in none and "<b>Data as of:</b> 2026-11-16 (local build)" in none
    # one constant, embedded in the script; the script names no URL and closes no tag
    assert f">= {rh.STALE_AFTER_HOURS})" in html and rh.STALE_AFTER_HOURS == 36
    assert "</" not in rh.STALE_SCRIPT and "http" not in rh.STALE_SCRIPT


def test_out_of_date_notice_appears_only_past_the_threshold(tmp_path):
    """Headless Chromium, the reader's own clock: built 3 days ago → one "Out of date" line
    right under the trust strip saying "3 days" and naming the forecast's weekend; built
    40 hours ago → "40 hours"; built 1 hour ago, or no <time> → the DOM has no notice. The
    page has no position table here, so the check runs even where the deck half returns."""
    pytest.importorskip("playwright.sync_api")
    from playwright.sync_api import sync_playwright

    now = datetime.now(UTC)
    pages = {"3d": now - timedelta(days=3), "40h": now - timedelta(hours=40),
             "1h": now - timedelta(hours=1), "none": None}
    paths = {}
    for k, g in pages.items():
        paths[k] = tmp_path / f"{k}.html"
        paths[k].write_text(_stale_page(g), encoding="utf-8")
    want = ("Out of date \u2014 this page was built 3 days ago and should refresh twice a day; "
            "the pipeline may have stopped. The forecast below is for the weekend of "
            "2026-11-21, not the coming one.")
    with sync_playwright() as p:
        browser = _launch(p)
        page = browser.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(paths["3d"].resolve().as_uri())
        assert page.eval_on_selector_all("p.stale", "ps => ps.length") == 1
        assert page.text_content("p.stale") == want
        assert page.text_content("p.stale span.badge") == "Out of date"
        assert page.evaluate("document.querySelector('ul.trust').nextElementSibling.className"
                             ) == "stale"
        page.goto(paths["40h"].resolve().as_uri())
        assert "built 40 hours ago" in page.text_content("p.stale")
        for k in ("1h", "none"):
            page.goto(paths[k].resolve().as_uri())
            assert page.eval_on_selector_all("p.stale", "ps => ps.length") == 0, k
            assert page.evaluate("document.querySelector('ul.trust').nextElementSibling"
                                 ".tagName") == "SECTION", k
        browser.close()
    assert errors == []
