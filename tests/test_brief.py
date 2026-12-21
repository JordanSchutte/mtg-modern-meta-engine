"""Weekly meta brief: the pure pieces and an end-to-end run on synthetic silver + gold."""

from datetime import UTC, date, datetime, timedelta, timezone
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from mtgmeta.gold import brief as b
from mtgmeta.gold.forecast import forecast_root, scores_path
from mtgmeta.gold.matrix import gold_root
from mtgmeta.mcp import queries as q
from mtgmeta.silver.melee import silver_root as melee_root
from mtgmeta.silver.mtgo import silver_root as mtgo_root

TODAY = date(2026, 11, 16)          # a Monday; target week = this week (Saturday 11-21)
RULES = "modern-2026-05-18.yml"


def _write(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.Table.from_pylist(rows), path)


def test_movers_and_positioning_rules():
    now = [{"archetype": "A", "share": 0.20}, {"archetype": "B", "share": 0.10},
           {"archetype": "C", "share": 0.05}]
    before = {"A": 0.17, "B": 0.10, "D": 0.02}
    mv = b.movers(now, before)
    assert [(m["archetype"], round(m["delta"], 2)) for m in mv] == [("C", 0.05), ("A", 0.03),
                                                                   ("D", -0.02)]
    assert b.movers(now, {}) == []                      # no earlier brief: nothing to say
    pos = [{"archetype": "A", "expected_wr": 0.55, "matchup_coverage": 0.95,
            "forecast_share": 0.2, "matches": 500},
           {"archetype": "B", "expected_wr": 0.56, "matchup_coverage": 0.5,    # too little cover
            "forecast_share": 0.1, "matches": 50},
           {"archetype": "C", "expected_wr": 0.53, "matchup_coverage": 0.92,
            "forecast_share": 0.01, "matches": 120}]
    assert [p["archetype"] for p in b.best_positioned(pos)] == ["A", "C"]
    assert [p["archetype"] for p in b.underplayed(pos)] == ["C"]


def test_swings_use_unordered_pairs_with_enough_matches():
    def row(a, o, wr, n):
        return {"archetype": a, "opponent": o, "win_rate_shrunk": wr, "matches": n,
                "is_mirror": a == o}
    now = [row("A", "B", 0.58, 50), row("B", "A", 0.42, 50), row("A", "C", 0.70, 10),
           row("C", "A", 0.30, 10), row("A", "A", 0.5, 20)]
    before = [row("A", "B", 0.50, 40), row("B", "A", 0.50, 40), row("A", "C", 0.50, 5),
              row("C", "A", 0.50, 5)]
    sw = b.swings(now, before)
    assert len(sw) == 1 and sw[0]["archetype"] == "A" and sw[0]["opponent"] == "B"
    assert sw[0]["new_matches"] == 10 and abs(sw[0]["delta"] - 0.08) < 1e-9


def test_describe_model_reads_as_english():
    assert "50% paper" in b.describe_model("blend(0.5,1,1)")
    assert "weighted by finish" in b.describe_model("blend_r(0.5,1,1)")
    assert "last week" in b.describe_model("paper_last")
    assert b.describe_model(None).startswith("no model")
    assert b.describe_model("something_new(1)") == "something_new(1)"


def _synthetic(root: Path, today: date, a_share: float) -> None:
    """Two archetypes A and B. Last week's event: 40 A-vs-B matches split evenly. This
    week's event: 10 more, all won by A, plus one MTGO bracket match."""
    last, this = today - timedelta(days=10), today - timedelta(days=3)
    m = melee_root(root)
    _write(m / "events.parquet", [
        {"tournament_id": 1, "start": f"{last.isoformat()}T09:00:00", "name": "Last week RCQ",
         "players_estimate": 120, "modern_swiss_matches": 40, "modern_swiss_known": 40,
         "decklist_ids": 2, "unusable_decklists": 0, "decklists_missing": 0},
        {"tournament_id": 2, "start": f"{this.isoformat()}T09:00:00", "name": "This week RCQ",
         "players_estimate": 110, "modern_swiss_matches": 10, "modern_swiss_known": 10,
         "decklist_ids": 3, "unusable_decklists": 1, "decklists_missing": 0}])
    _write(m / "decklists.parquet", [
        {"decklist_id": "a1", "usable": True, "first_tournament_id": 1, "format": "Modern"},
        {"decklist_id": "b1", "usable": True, "first_tournament_id": 1, "format": "Modern"},
        {"decklist_id": "a2", "usable": True, "first_tournament_id": 2, "format": "Modern"},
        {"decklist_id": "b2", "usable": True, "first_tournament_id": 2, "format": "Modern"},
        {"decklist_id": "x2", "usable": False, "first_tournament_id": 2, "format": "Modern"}])
    _write(m / "decklist_archetypes.parquet", [
        {"decklist_id": d, "archetype": a, "rules_file": RULES}
        for d, a in (("a1", "A"), ("b1", "B"), ("a2", "A"), ("b2", "B"))])
    matches = []
    for i in range(40):
        matches.append({"tournament_id": 1, "round_number": 1 + i // 10, "result": "win",
                        "winner_player_id": "pa" if i % 2 == 0 else "pb", "game_draws": 0,
                        "player_a_id": "pa", "decklist_a": "a1", "game_wins_a": 2,
                        "player_b_id": "pb", "decklist_b": "b1", "game_wins_b": 1,
                        "is_swiss": True, "format": "Modern"})
    for i in range(10):
        matches.append({"tournament_id": 2, "round_number": 1 + i // 5, "result": "win",
                        "winner_player_id": "pa", "game_draws": 0,
                        "player_a_id": "pa", "decklist_a": "a2", "game_wins_a": 2,
                        "player_b_id": "pb", "decklist_b": "b2", "game_wins_b": 0,
                        "is_swiss": True, "format": "Modern"})
    _write(m / "matches.parquet", matches)

    o = mtgo_root(root)
    _write(o / "events.parquet", [
        {"site_name": "modern-challenge-32-x", "day": this.isoformat(), "status": "complete",
         "decklists": 32, "type": "TOURNAMENT", "kind": "challenge-32"}])
    _write(o / "decklists.parquet", [
        {"decklist_id": f"mtgo:modern-challenge-32-x:{i}", "site_name": "modern-challenge-32-x",
         "day": this.isoformat(), "rank": i, "usable": True} for i in (1, 2)])
    _write(o / "decklist_archetypes.parquet", [
        {"decklist_id": "mtgo:modern-challenge-32-x:1", "archetype": "A", "rules_file": RULES},
        {"decklist_id": "mtgo:modern-challenge-32-x:2", "archetype": "B", "rules_file": RULES}])
    _write(o / "matches.parquet", [
        {"site_name": "modern-challenge-32-x", "bracket": 0, "loginid_a": "1",
         "decklist_a": "mtgo:modern-challenge-32-x:1", "game_wins_a": 2, "loginid_b": "2",
         "decklist_b": "mtgo:modern-challenge-32-x:2", "game_wins_b": 0, "winner_loginid": "1"}])

    f = forecast_root(root)
    target = b.next_target_week(today).isoformat()
    _write(f / "field_forecast.parquet", [
        {"archetype": "A", "share": a_share, "paper_recent": 0.5, "mtgo_recent": 0.5,
         "model": "blend(0.5,1,1)", "target_week": target},
        {"archetype": "B", "share": 1 - a_share, "paper_recent": 0.5, "mtgo_recent": 0.5,
         "model": "blend(0.5,1,1)", "target_week": target}])
    _write(f / "position_forecast.parquet", [
        {"archetype": "A", "expected_wr": 0.54, "matchup_coverage": 1.0,
         "forecast_share": a_share, "matches": 50, "saturation_share": None},
        {"archetype": "B", "expected_wr": 0.46, "matchup_coverage": 1.0,
         "forecast_share": 1 - a_share, "matches": 50, "saturation_share": 0.0}])
    _write(f / "backtest.parquet", [
        {"model": "blend(0.5,1,1)", "week": "2026-11-02", "log_loss": 3.1, "tvd": 0.15},
        {"model": "paper_last", "week": "2026-11-02", "log_loss": 3.2, "tvd": 0.18}])


def test_brief_end_to_end(tmp_path):
    _synthetic(tmp_path, TODAY, a_share=0.6)
    text, inp = b.run(tmp_path, today=TODAY)
    assert inp.target_week == date(2026, 11, 16)
    assert text.startswith("# Modern meta brief — week of 2026-11-16")
    assert inp.period == "2026-05-18"
    assert ("_Rules period: **2026-05-18** (`config/archetypes/modern-2026-05-18.yml`)"
            in text.split("## 1.")[0])                  # in the header, before section 1
    for heading in ("## 1. Forecast field", "## 2. Track record", "## 3. Movers",
                    "## 4. Best-positioned decks", "## 5. Matrix changes", "## 6. Data notes"):
        assert heading in text
    # 2: no forecast_scores.parquet yet -> the one honesty line, no table
    assert "No real weekend has been forecast and scored yet" in text
    assert "Log-loss (forecast / naive)" not in text
    # 1: model in words plus the baseline comparison, with log-loss explained
    assert "`blend(0.5,1,1)` — 50% paper" in text
    assert "3.100 against 3.200 for the paper-only baseline" in text
    assert "Log-loss measures" in text
    # 2: first brief ever, so no movers yet
    assert "No earlier brief to compare against yet" in text
    # 3: A is best positioned (and, beating B, never saturates); nothing is underplayed
    # (shares are 60/40); the saturation column is explained where the table first appears
    assert "| A | 54.0% | > 100% | 60.0% | 100% | 50 |" in text
    assert "Favored up to ~X% of the field: the share at which" in text
    assert "No underplayed deck" in text
    # 4: this week's 10 paper A wins plus the MTGO bracket win move A vs B from 50%
    # to (31+5)/61 = 59.0%
    assert "1 new MTGO top-8 bracket matches this week" in text
    assert "| A vs B | 59.0% | 50.0% | +9.0 pts | 51 (+11) |" in text
    # 5: lists this week vs last, and the empty-list flag on this week's event
    assert ("Paper: 2 usable Melee lists from 1 event(s) this week, against 2 last week (+0)."
            in text)
    assert "MTGO: 1 event(s) fetched with 32 lists." in text
    assert "1 empty list(s)" in text
    # the marker carries the forecast field for next week's movers
    marker = b.read_marker(text)
    assert marker["target_week"] == "2026-11-16" and marker["field"] == {"A": 0.6, "B": 0.4}
    assert marker["period"] == "2026-05-18"

    written = b.write(text, inp.target_week, tmp_path)
    assert written["dated"].name == "brief-2026-11-16.md" and written["latest"].name == "brief.md"
    assert b.latest(tmp_path) == text

    # Next week: A's forecast share jumps 15 points -> a mover vs the previous brief.
    next_monday = TODAY + timedelta(days=7)
    _synthetic(tmp_path, next_monday, a_share=0.75)
    text2, inp2 = b.run(tmp_path, today=next_monday)
    assert inp2.previous_date == date(2026, 11, 16)
    assert "Compared with the brief for the week of 2026-11-16" in text2
    assert "| A | 75.0% | 60.0% | +15.0 pts |" in text2
    assert "| B | 25.0% | 40.0% | -15.0 pts |" in text2
    b.write(text2, inp2.target_week, tmp_path)
    assert sorted(p.name for p in b.brief_root(tmp_path).glob("*.md")) == [
        "brief-2026-11-16.md", "brief-2026-11-23.md", "brief.md"]

    # The MCP query hands back the latest one.
    out = q.brief(tmp_path)
    assert out["target_week"] == "2026-11-23" and out["markdown"] == text2
    assert "error" in q.brief(tmp_path / "nowhere")


def test_fresh_paper_says_nothing_about_staleness(tmp_path):
    """#49, state (c): the fixture's paper weeks are 10 and 3 days old, inside the
    two-week window, so section 1 carries no staleness sentence; its events are far
    under 150 lists, so there is no paper-dark line either."""
    _synthetic(tmp_path, TODAY, a_share=0.6)
    text, inp = b.run(tmp_path, today=TODAY)
    assert inp.paper_newest_week == date(2026, 11, 9) and inp.paper_newest_lists == 2
    assert inp.paper_dark is None
    assert b.paper_status_sentence(inp) is None
    assert "anchored on the week of" not in text and "No paper event" not in text
    assert "Most recent Melee event with" not in text
    # half-life is explained where the model sentence first uses it
    assert ("`blend(0.5,1,1)` — 50% paper (recent weeks weighted more, half-life 1 week(s): "
            "the age at which a week's weight has halved) + 50% recent MTGO lists "
            "(last 1 week(s))." in text)


OLD_RULES, NEW_RULES = "modern-2026-05-18.yml", "modern-2026-11-30.yml"
DARK_TODAY = date(2026, 12, 14)     # a Monday; target week 12-14, Saturday 12-19
DARK_EVENT = date(2026, 10, 17)     # the last big paper event: week of 10-12, 58 days before
PAPER_STALE = ("The paper side of this blend is anchored on the week of 2026-10-12 (181 lists), "
               "the newest paper week with published lists, 9 weeks before the target weekend; "
               "it does not move until a paper event publishes, so the forecast is effectively "
               "today's MTGO field plus October's paper field.")
PAPER_NONE = ("No paper event of the current rules period (from 2026-11-30) has published lists "
              "yet, so this forecast is the MTGO field alone (`mtgo_recent(2)`); paper blends "
              "back in as events publish.")
PAPER_DARK = ("Most recent Melee event with ≥ 150 classified lists (the forecast's bar for a "
              "paper week it can score): 2026-10-17 (MTG SEA Championship Final), 58 days ago.")


def _paper_dark(root: Path, today: date, model: str, lists: int = 181) -> None:
    """One big paper event on DARK_EVENT (``lists`` classified lists, every one in a
    match), MTGO lists this week classified under the 11-30 rules, and a field forecast
    under ``model`` whose paper columns are empty."""
    m = melee_root(root)
    _write(m / "events.parquet", [
        {"tournament_id": 1, "start": f"{DARK_EVENT.isoformat()}T09:00:00",
         "name": "MTG SEA Championship Final", "players_estimate": 300,
         "modern_swiss_matches": lists, "modern_swiss_known": lists, "decklist_ids": lists,
         "unusable_decklists": 0, "decklists_missing": 0}])
    _write(m / "decklists.parquet", [
        {"decklist_id": f"p{i}", "usable": True, "first_tournament_id": 1, "format": "Modern"}
        for i in range(lists)])
    _write(m / "decklist_archetypes.parquet", [
        {"decklist_id": f"p{i}", "archetype": "AB"[i % 2], "rules_file": OLD_RULES}
        for i in range(lists)])
    _write(m / "matches.parquet", [
        {"tournament_id": 1, "round_number": 1 + i // 90, "result": "win",
         "winner_player_id": f"u{i}", "game_draws": 0, "player_a_id": f"u{i}",
         "decklist_a": f"p{i}", "game_wins_a": 2, "player_b_id": f"u{(i + 1) % lists}",
         "decklist_b": f"p{(i + 1) % lists}", "game_wins_b": 0, "is_swiss": True,
         "format": "Modern"} for i in range(lists)])
    o = mtgo_root(root)
    day = (today - timedelta(days=3)).isoformat()
    _write(o / "events.parquet", [
        {"site_name": "modern-challenge-32-y", "day": day, "status": "complete",
         "decklists": 32, "type": "TOURNAMENT", "kind": "challenge-32"}])
    _write(o / "decklists.parquet", [
        {"decklist_id": f"mtgo:modern-challenge-32-y:{i}", "site_name": "modern-challenge-32-y",
         "day": day, "rank": i, "usable": True} for i in (1, 2)])
    _write(o / "decklist_archetypes.parquet", [
        {"decklist_id": f"mtgo:modern-challenge-32-y:{i}", "archetype": a, "rules_file": NEW_RULES}
        for i, a in ((1, "A"), (2, "B"))])
    target = b.next_target_week(today).isoformat()
    _write(forecast_root(root) / "field_forecast.parquet", [
        {"archetype": "A", "share": 0.55, "paper_recent": 0.0, "mtgo_recent": 0.5,
         "model": model, "target_week": target},
        {"archetype": "B", "share": 0.45, "paper_recent": 0.0, "mtgo_recent": 0.5,
         "model": model, "target_week": target}])


def _rules(folder: Path, *starts: str) -> Path:
    folder.mkdir()
    for start in starts:
        (folder / f"modern-{start}.yml").write_text("format: Modern\nrules: []\n")
    return folder


def test_stale_paper_is_named_with_its_age_and_the_paper_dark_line(tmp_path):
    """#49, state (b): the period still holds the October paper week, nine weeks before
    the target week, so section 1 says what the blend's paper side rests on and the data
    notes say when paper last published at scale; the marker JSON is unchanged."""
    _paper_dark(tmp_path, DARK_TODAY, "blend(0.5,1,1)")
    text, inp = b.run(tmp_path, today=DARK_TODAY, config_dir=_rules(tmp_path / "rules",
                                                                     "2026-05-18"))
    assert inp.period == "2026-05-18" and inp.target_week == date(2026, 12, 14)
    assert inp.paper_newest_week == date(2026, 10, 12) and inp.paper_newest_lists == 181
    assert inp.paper_dark["start"] == "2026-10-17" and inp.paper_dark["days_ago"] == 58
    section = text.split("## 1. Forecast field")[1].split("## 2.")[0]
    assert section.index("Model: `blend(0.5,1,1)`") < section.index(PAPER_STALE)
    assert section.index(PAPER_STALE) < section.index("| Archetype |")
    assert PAPER_DARK in text.split("## 6. Data notes")[1]
    marker = b.read_marker(text)
    assert set(marker) == {"target_week", "generated", "model", "period", "field"}
    assert marker["field"] == {"A": 0.55, "B": 0.45} and marker["model"] == "blend(0.5,1,1)"


def test_period_without_paper_says_the_field_is_mtgo_alone(tmp_path):
    """#49, state (a), after #58: the 11-30 period has no paper week yet, so the newest
    paper week is None whatever the events table holds, and section 1 says the field is
    the MTGO field alone; the paper-dark line still dates the last big event."""
    _paper_dark(tmp_path, DARK_TODAY, "mtgo_recent(2)")
    rules = _rules(tmp_path / "rules", "2026-05-18", "2026-11-30")
    text, inp = b.run(tmp_path, today=DARK_TODAY, config_dir=rules)
    assert inp.period == "2026-11-30"
    assert inp.paper_newest_week is None and inp.paper_newest_lists == 0
    section = text.split("## 1. Forecast field")[1].split("## 2.")[0]
    assert PAPER_NONE in section and "anchored on" not in section
    assert PAPER_DARK in text.split("## 6. Data notes")[1]
    # a blend whose paper side is empty is its online part (what _blend returns)
    inp.model = "blend(0.5,1,1)"
    assert "the MTGO field alone (`mtgo_recent(1)`)" in b.paper_status_sentence(inp)
    inp.model = "blend_r(0.3,2,2)"
    assert "the MTGO field alone (`mtgo_results(2)`)" in b.paper_status_sentence(inp)


def test_paper_status_sentence_states():
    inp = b.BriefInputs(today=DARK_TODAY, target_week=date(2026, 12, 14), since=date(2026, 12, 7),
                        model="blend(0.5,1,1)", period="2026-05-18")
    assert b.paper_status_sentence(inp).startswith("No paper event of the current rules period "
                                                   "(from 2026-05-18) has published lists yet")
    inp.period = None                                      # no rules folder, no paper at all
    assert b.paper_status_sentence(inp).startswith("No paper event has published lists yet")
    inp.paper_newest_week, inp.paper_newest_lists = date(2026, 11, 30), 160   # 2 weeks: fresh
    assert b.paper_status_sentence(inp) is None
    inp.paper_newest_week = date(2026, 11, 23)                               # 3 weeks: stale
    assert b.paper_status_sentence(inp) == (
        "The paper side of this blend is anchored on the week of 2026-11-23 (160 lists), the "
        "newest paper week with published lists, 3 weeks before the target weekend; it does not "
        "move until a paper event publishes, so the forecast is effectively today's MTGO field "
        "plus November's paper field.")
    inp.model = "paper_ewma(2)"
    assert b.paper_status_sentence(inp).startswith("This paper-only forecast is anchored on")
    assert b.paper_status_sentence(inp).endswith("so the forecast is effectively November's "
                                                 "paper field.")
    inp.model = "momentum(1,0.5)"
    assert "nudged by today's MTGO" in b.paper_status_sentence(inp)
    inp.model = "mtgo_recent(2)"                           # never reads paper: nothing to say
    assert b.paper_status_sentence(inp) is None
    inp.model = None
    assert b.paper_status_sentence(inp) is None
    assert b.online_component("paper_ewma(2)") == "mtgo_recent(2)"
    assert b.online_component("mtgo_results(3)") == "mtgo_results(3)"
    assert b.paper_dark_line(None) is None


def test_brief_without_any_tables_still_renders(tmp_path):
    gold_root(tmp_path).mkdir(parents=True)
    # no rules folder either, so there is no period to name
    text, inp = b.run(tmp_path, today=TODAY, config_dir=tmp_path / "no-rules")
    assert "No forecast has been built yet" in text
    assert "No matchup matrix available" in text
    assert "_Rules period: none yet" in text and inp.period is None
    assert b.read_marker(text)["field"] == {} and b.read_marker(text)["period"] is None


def test_rules_period_comes_from_classified_lists_when_the_matrix_cannot_build(tmp_path):
    _synthetic(tmp_path, TODAY, a_share=0.6)
    (melee_root(tmp_path) / "matches.parquet").unlink()      # no matrix, but lists classified
    text, inp = b.run(tmp_path, today=TODAY, config_dir=tmp_path / "no-rules")
    assert inp.period == "2026-05-18" and inp.matchups_now == []
    assert "_Rules period: **2026-05-18**" in text


def test_rules_period_comes_from_the_rules_folder_first(tmp_path):
    """#53: the header names the period in force today by the rules folder (as the
    forecast's positioning does), not the newest period paper lists were classified
    under; a file dated in the future is not the current period. The matrix section
    is then on that period, which may be empty."""
    _synthetic(tmp_path, TODAY, a_share=0.6)
    rules = tmp_path / "rules"
    rules.mkdir()
    for start in ("2026-05-18", "2026-11-02", "2027-01-05"):
        (rules / f"modern-{start}.yml").write_text("format: Modern\nrules: []\n")
    text, inp = b.run(tmp_path, today=TODAY, config_dir=rules)
    assert inp.period == "2026-11-02" and inp.matchups_now == []
    assert "_Rules period: **2026-11-02**" in text
    assert b.latest_rules_period(tmp_path, TODAY, rules) == "2026-11-02"
    assert b.latest_rules_period(tmp_path, TODAY, tmp_path / "no-rules") == "2026-05-18"


def test_saturation_share_in_the_brief_and_the_tools(tmp_path):
    """#31: the Best-positioned table and recommend() carry 'favored up to', rendered
    ~34% / > 100% from the additive saturation_share column; a position table written
    before the column existed renders a dash rather than failing."""
    _synthetic(tmp_path, TODAY, a_share=0.6)
    rows = pq.read_table(forecast_root(tmp_path) / "position_forecast.parquet").to_pylist()
    rows[0]["saturation_share"] = 0.34                         # A
    _write(forecast_root(tmp_path) / "position_forecast.parquet", rows)
    text, inp = b.run(tmp_path, today=TODAY)
    section = text.split("## 4. Best-positioned decks")[1].split("## 5.")[0]
    assert "| Archetype | Expected WR | Favored up to | Forecast share | Coverage | Matches |" \
        in section
    assert "| A | 54.0% | ~34% | 60.0% | 100% | 50 |" in section
    assert section.index("Favored up to ~X% of the field") < section.index("| A | 54.0%")
    # recommend(): the numeric column plus its rendering, and the explanation in the note
    out = q.recommend(tmp_path, min_coverage=0.9, min_matches=10)
    picks = {r["archetype"]: r for r in out["picks"]}
    assert picks["A"]["saturation_share"] == 0.34 and picks["A"]["favored_up_to"] == "~34%"
    assert picks["B"]["saturation_share"] == 0.0 and picks["B"]["favored_up_to"] == "~0%"
    assert "switching to a deck that beats it" in out["note"]
    assert "saturation_share" in q.forecast(tmp_path)["position"][0]
    # an older table without the column
    old = [{k: v for k, v in r.items() if k != "saturation_share"} for r in rows]
    _write(forecast_root(tmp_path) / "position_forecast.parquet", old)
    text, _ = b.run(tmp_path, today=TODAY)
    assert "| A | 54.0% | – | 60.0% | 100% | 50 |" in text
    out = q.recommend(tmp_path, min_coverage=0.9, min_matches=10)
    assert "favored_up_to" not in out["picks"][0]


def test_driver_lines_in_the_brief_and_recommend(tmp_path):
    """#40: one line per best-positioned deck naming the matchups behind its edge, with
    the contribution explained once; recommend() picks carry the same lists."""
    assert b.driver_line("X", {"positive": [], "negative": []}) is None
    line = b.driver_line("Creativity", {
        "positive": [{"opponent": "Broodscale Combo", "share": 0.122, "win_rate": 0.58,
                      "matches": 212, "points": 1.4},
                     {"opponent": "Energy", "share": 0.2, "win_rate": 0.53, "matches": 300,
                      "points": 0.6}],
        "negative": [{"opponent": "Phoenix", "share": 0.05, "win_rate": 0.4, "matches": 80,
                      "points": -0.5}]})
    assert line == ("Creativity: +1.4 pts from Broodscale Combo (12.2% of the field, 58% "
                    "matchup, 212 matches), +0.6 from Energy (20.0% of the field, 53% "
                    "matchup, 300 matches); \u22120.5 from Phoenix (5.0% of the field, 40% "
                    "matchup, 80 matches)")
    only_neg = b.driver_line("B", {"positive": [], "negative": [
        {"opponent": "A", "share": 0.6, "win_rate": 0.4, "matches": 50, "points": -6.0}]})
    assert only_neg.startswith("B: \u22126.0 pts from A (60.0% of the field")

    _synthetic(tmp_path, TODAY, a_share=0.6)
    text, inp = b.run(tmp_path, today=TODAY)
    section = text.split("## 4. Best-positioned decks")[1].split("## 5.")[0]
    ab = next(r for r in inp.matchups_now if r["archetype"] == "A" and r["opponent"] == "B")
    pts = 100 * 0.4 * (ab["win_rate_shrunk"] - 0.5)
    assert ab["win_rate_shrunk"] > 0.5 and pts > 0
    assert f"- A: +{pts:.1f} pts from B (40.0% of the field, " in section
    assert f"- B: \u2212{100 * 0.6 * (0.5 - (1 - ab['win_rate_shrunk'])):.1f} pts from A" \
        in section
    assert "times how far above or below 50% the matchup is" in section
    assert section.index("| A | 54.0%") < section.index("how many points of the deck's edge") \
        < section.index("- A: +")
    assert "<!-- mtgmeta-brief" in text                       # the marker is untouched

    # no matchups (matrix empty): the table renders, no driver block, no crash
    empty = b.render(b.BriefInputs(today=inp.today, target_week=inp.target_week,
                                   since=inp.since, field=inp.field, position=inp.position))
    assert "| A | 54.0%" in empty and "how many points" not in empty

    # recommend(): additive drivers key from the gold matrix of the newest period
    _write(gold_root(tmp_path) / "matchups.parquet", [
        {"period": "2026-05-18", "archetype": a, "opponent": o, "win_rate_shrunk": w,
         "matches": 50} for a, o, w in (("A", "B", 0.58), ("B", "A", 0.42), ("A", "A", 0.5),
                                        ("B", "B", 0.5))])
    out = q.recommend(tmp_path, min_coverage=0.9, min_matches=10)
    picks = {r["archetype"]: r for r in out["picks"]}
    assert [d["opponent"] for d in picks["A"]["drivers"]["positive"]] == ["B"]
    assert abs(picks["A"]["drivers"]["positive"][0]["points"] - 100 * 0.4 * 0.08) < 1e-9
    assert picks["A"]["drivers"]["negative"] == []
    assert set(picks["A"]["drivers"]["positive"][0]) == {"opponent", "share", "win_rate",
                                                          "matches", "points"}
    assert "expected_wr" in picks["A"] and "contribution" in out["note"]


SCORES = [   # the forecast_scores.parquet columns, as gold/scoring.py writes them
    {"target_week": "2026-11-02", "generated_at": "2026-10-29T17:00:00Z",
     "model": "blend(0.5,1,1)", "forecast_lists": 210, "log_loss": 3.05, "tvd": 0.14,
     "baseline_log_loss": 3.20, "baseline_tvd": 0.18, "events": 2},
    {"target_week": "2026-11-09", "generated_at": "2026-11-05T17:00:00Z",
     "model": "paper_ewma(2)", "forecast_lists": 180, "log_loss": 3.30, "tvd": 0.21,
     "baseline_log_loss": None, "baseline_tvd": None, "events": 1}]


def test_track_record_counts_only_weekends_with_a_baseline():
    assert b.track_record(SCORES) == {"scored": 2, "with_baseline": 1, "beat": 1}
    assert b.track_record([]) == {"scored": 0, "with_baseline": 0, "beat": 0}
    worse = [dict(SCORES[0], log_loss=3.25)]
    assert b.track_record(worse)["beat"] == 0


def test_track_record_section_renders_from_the_scores_table(tmp_path):
    _synthetic(tmp_path, TODAY, a_share=0.6)
    _write(scores_path(tmp_path), SCORES)
    text, inp = b.run(tmp_path, today=TODAY)
    assert [r["target_week"] for r in inp.scores] == ["2026-11-02", "2026-11-09"]
    section = text.split("## 2. Track record")[1].split("## 3. Movers")[0]
    assert ("2 real weekends forecast and scored so far; the forecast beat the naive "
            "\"same as last paper week\" guess in 1 of the 1 that had an earlier paper week "
            "to compare against." in section)
    assert "TVD (total variation distance)" in section and "Log-loss is" in section
    assert "| 2026-11-02 | `blend(0.5,1,1)` | 210 | 3.050 / 3.200 | 0.140 / 0.180 |" in section
    assert "| 2026-11-09 | `paper_ewma(2)` | 180 | 3.300 / – | 0.210 / – |" in section
    assert "No real weekend has been forecast and scored yet" not in section
    # the rest of the brief is unchanged by the new section
    assert "| A | 54.0% | > 100% | 60.0% | 100% | 50 |" in text
    assert b.read_marker(text)["field"] == {"A": 0.6, "B": 0.4}
    # the MCP forecast() quotes the latest scored weekend
    out = q.forecast(tmp_path)
    assert out["track_record"]["target_week"] == "2026-11-09"
    assert out["track_record"]["baseline_log_loss"] is None
    assert out["track_record"]["model"] == "paper_ewma(2)"


def test_track_record_says_so_when_nothing_is_scored_yet(tmp_path):
    _synthetic(tmp_path, TODAY, a_share=0.6)
    assert q.forecast(tmp_path)["track_record"] is None        # file missing
    text, _ = b.run(tmp_path, today=TODAY)
    missing = text.split("## 2. Track record")[1].split("## 3. Movers")[0]
    assert missing.strip() == ("No real weekend has been forecast and scored yet; the backtest "
                               "numbers above are the only evidence.")
    # an empty table (all columns, no rows) reads the same way
    pq.write_table(pa.Table.from_pylist(SCORES).slice(0, 0), scores_path(tmp_path))
    text, inp = b.run(tmp_path, today=TODAY)
    assert inp.scores == []
    assert text.split("## 2. Track record")[1].split("## 3. Movers")[0] == missing
    assert q.forecast(tmp_path)["track_record"] is None


def test_track_record_table_shows_only_the_latest_weekends(tmp_path):
    _synthetic(tmp_path, TODAY, a_share=0.6)
    weeks = [date(2026, 8, 3) + timedelta(days=7 * i) for i in range(b.TRACK_RECORD_ROWS + 2)]
    _write(scores_path(tmp_path), [dict(SCORES[0], target_week=w.isoformat()) for w in weeks])
    text, _ = b.run(tmp_path, today=TODAY)
    section = text.split("## 2. Track record")[1].split("## 3. Movers")[0]
    assert f"{len(weeks)} real weekends forecast and scored so far" in section
    assert f"in {len(weeks)} of them." in section
    assert f"Last {b.TRACK_RECORD_ROWS} scored weekends:" in section
    assert "| 2026-08-03 |" not in section and "| 2026-08-10 |" not in section
    assert "| 2026-08-17 |" in section and f"| {weeks[-1].isoformat()} |" in section


# -- the trust header and "what changed" (#67) --------------------------------------

TRUST_FIXTURE = [   # the fixture's header lines, as the markdown prints them
    "- Data as of: 2026-11-16 (local build); refreshes twice a day.",
    "- Rules period: 2026-05-18 — the rules deciding each list's archetype.",
    "- Paper data this period: 2 Melee events, 4 usable lists, 50 Modern Swiss matches with "
    "both decks known; last paper event 2026-11-13.",
    "- MTGO data: 1 event with 32 lists this week; 1 event with 32 lists this period.",
    "- Matchup matrix: 1 of 1 archetype pair has 30+ matches; decks with 90%+ coverage hold "
    "100% of the forecast field.",
]


def _top(text: str) -> str:
    return text.split("## 1.")[0]


def test_trust_header_counts_the_period_from_the_fixture(tmp_path):
    """Both fixture events fall in the 05-18 period: 2 events, 4 usable lists (the empty
    one is not), 50 Swiss matches with both decks known, the last event three days ago;
    MTGO this week and this period are the same one event; the matrix's one pair has 51
    matches and both decks have full coverage. ``env={}`` stands for a laptop run (CI
    sets GITHUB_RUN_NUMBER, which must not leak into the fixture's text)."""
    _synthetic(tmp_path, TODAY, a_share=0.6)
    text, inp = b.run(tmp_path, today=TODAY, env={})
    assert (inp.period_paper_events, inp.period_paper_lists, inp.period_known_matches,
            inp.period_last_paper) == (2, 4, 50, "2026-11-13")
    assert (inp.mtgo_events_period, inp.mtgo_lists_period) == (1, 32)
    assert inp.generated_at is None and inp.run == "local build"      # a pretend today
    assert b.matrix_density(inp.matchups_now) == (1, 1)
    assert b.covered_share(inp.position) == 1.0
    assert not b.paper_dark(inp)
    top = _top(text)
    assert "**Data behind this brief**" in top
    for line in TRUST_FIXTURE:
        assert line in top
    assert b.PAPER_DARK_BADGE not in text
    # the header sits before section 1 and after the title; the old period line is kept
    assert top.index("_Rules period: **2026-05-18**") < top.index("**Data behind this brief**")
    assert top.index("**Data behind this brief**") < top.index("**What changed since last week**")
    # first brief on record: it says so, and the week's MTGO bracket match is the change
    changed = top.split("**What changed since last week**")[1]
    assert changed.strip().splitlines() == [
        "- No earlier brief to compare against yet; movers start next week.",
        "- 1 new MTGO top-8 bracket match joined the matrix this week (win rates only, never "
        "meta share)."]
    # the marker JSON is unchanged by the header
    marker = b.read_marker(text)
    assert set(marker) == {"target_week", "generated", "model", "period", "field"}
    assert marker["field"] == {"A": 0.6, "B": 0.4} and marker["period"] == "2026-05-18"

    # next week, with a clock time and an Actions run: movers lead the block, the marker's
    # model and period match so neither is called a change
    b.write(text, inp.target_week, tmp_path)
    next_monday = TODAY + timedelta(days=7)
    _synthetic(tmp_path, next_monday, a_share=0.75)
    stamp = datetime(2026, 11, 23, 14, 5, tzinfo=UTC)
    text2, inp2 = b.run(tmp_path, today=next_monday, generated_at=stamp,
                        env={"GITHUB_RUN_NUMBER": "412", "GITHUB_RUN_ID": "9001"})
    assert inp2.previous_model == "blend(0.5,1,1)" and inp2.previous_period == "2026-05-18"
    assert b.data_as_of(inp2) == "2026-11-23 14:05 UTC"
    assert ("- Data as of: 2026-11-23 14:05 UTC (GitHub Actions run #412, id 9001); refreshes "
            "twice a day." in _top(text2))
    assert b.what_changed(inp2) == [
        "Movers since the brief for the week of 2026-11-16 (forecast share, more than 1.5 "
        "points): A +15.0 pts (now 75.0%); B -15.0 pts (now 25.0%).",
        "1 new MTGO top-8 bracket match joined the matrix this week (win rates only, never "
        "meta share)."]
    assert "- Movers since the brief for the week of 2026-11-16" in _top(text2)
    assert "last paper event 2026-11-20." in _top(text2)
    assert b.read_marker(text2)["field"] == {"A": 0.75, "B": 0.25}


def test_what_changed_names_model_and_period_flips_and_is_one_sentence_when_nothing_moved():
    inp = b.BriefInputs(today=TODAY, target_week=date(2026, 11, 16), since=date(2026, 11, 9),
                        model="blend(0.5,1,1)", period="2026-05-18",
                        field=[{"archetype": "A", "share": 0.6}, {"archetype": "B", "share": 0.4}],
                        previous_date=date(2026, 11, 9), previous_field={"A": 0.6, "B": 0.4},
                        previous_model="blend(0.5,1,1)", previous_period="2026-05-18")
    assert b.what_changed(inp) == []                            # nothing moved at all
    assert b.nothing_changed(inp) == (
        "Nothing moved since the brief for the week of 2026-11-09: same model, same rules "
        "period, no archetype's forecast share moved more than 1.5 points, and no new MTGO "
        "bracket matches.")
    text = b.render(inp)
    assert b.nothing_changed(inp) in _top(text)
    assert "- Movers" not in text and "Model changed" not in text
    # a model flip and a period change against the previous marker, in that order; new MTGO
    # matches count only once there is a matrix for them to have joined
    inp.model, inp.previous_period, inp.new_mtgo_matches = "mtgo_recent(2)", "2026-05-11", 7
    assert b.what_changed(inp) == [
        "Model changed: `blend(0.5,1,1)` → `mtgo_recent(2)` (MTGO lists from the last 2 "
        "week(s)); the backtest picks the model each run.",
        "Rules period changed: 2026-05-11 → 2026-05-18; the matchups and positioning now count "
        "only this period's matches, so they start thin."]
    inp.matchups_now = [{"archetype": "A", "opponent": "B", "is_mirror": False, "matches": 7}]
    assert b.what_changed(inp)[-1].startswith("7 new MTGO top-8 bracket matches joined")
    # more movers than are named: the rest are counted
    inp.previous_field = {"A": 0.3, "B": 0.1, "C": 0.2, "D": 0.2, "E": 0.2}
    first = b.what_changed(inp)[0]
    assert first.endswith("; and 1 more in the movers section.") and "A +30.0 pts" in first
    # no forecast at all: no movers bullet and no "first brief" bullet, the rest stays
    inp.field, inp.previous_date = [], None
    assert [c.split(" ")[0] for c in b.what_changed(inp)] == ["Model", "Rules", "7"]
    assert b.nothing_changed(inp) == ("No earlier brief to compare against yet; changes start "
                                      "next week.")


def test_run_label_and_data_as_of():
    assert b.run_label({}) == "local build"
    assert b.run_label({"GITHUB_RUN_NUMBER": "41"}) == "GitHub Actions run #41"
    assert b.run_label({"GITHUB_RUN_NUMBER": "41", "GITHUB_RUN_ID": "7"}) == \
        "GitHub Actions run #41, id 7"
    assert b.run_label({"GITHUB_RUN_ID": "7"}) == "GitHub Actions run id 7"
    inp = b.BriefInputs(today=TODAY, target_week=date(2026, 11, 16), since=date(2026, 11, 9))
    assert b.data_as_of(inp) == "2026-11-16"
    inp.generated_at = datetime(2026, 11, 16, 9, 30, tzinfo=timezone(timedelta(hours=-5)))
    assert b.data_as_of(inp) == "2026-11-16 14:30 UTC"           # always printed in UTC
    inp.generated_at = datetime(2026, 11, 16, 9, 30)                # naive = already UTC
    assert b.data_as_of(inp) == "2026-11-16 09:30 UTC"
    # a real run (no pretend today) stamps the clock time
    assert b.load_inputs(Path("/nonexistent"), env={}).generated_at is not None
    assert b.matrix_density([]) == (0, 0) and b.covered_share([]) is None


def test_trust_header_in_a_period_without_paper_shows_the_badge(tmp_path):
    """The 11-30 period has no Melee event (the October event is the old period's), so
    the paper line says so and carries the paper-dark badge; the same data under the
    05-18 rules counts the October event and shows no badge, because the forecast then
    has a (stale) paper week. ``modern_swiss_known`` is the matrix's definition of a
    usable match, so the 181 matches all count."""
    _paper_dark(tmp_path, DARK_TODAY, "mtgo_recent(2)")
    text, inp = b.run(tmp_path, today=DARK_TODAY, env={},
                      config_dir=_rules(tmp_path / "rules", "2026-05-18", "2026-11-30"))
    assert inp.period == "2026-11-30" and b.paper_dark(inp)
    assert (inp.period_paper_events, inp.period_paper_lists, inp.period_known_matches,
            inp.period_last_paper) == (0, 0, 0, None)
    assert (inp.mtgo_events_period, inp.mtgo_lists_period) == (1, 32)
    assert ("- Paper data this period: no Melee events this period yet. "
            f"**{b.PAPER_DARK_BADGE}.**" in _top(text))
    assert "- Matchup matrix: no matchup matrix this period yet." in _top(text)
    assert set(b.read_marker(text)) == {"target_week", "generated", "model", "period", "field"}

    text, inp = b.run(tmp_path, today=DARK_TODAY, env={},
                      config_dir=_rules(tmp_path / "rules-old", "2026-05-18"))
    assert inp.period == "2026-05-18" and not b.paper_dark(inp)
    assert (inp.period_paper_events, inp.period_paper_lists, inp.period_known_matches,
            inp.period_last_paper) == (1, 181, 181, "2026-10-17")
    assert ("- Paper data this period: 1 Melee event, 181 usable lists, 181 Modern Swiss "
            "matches with both decks known; last paper event 2026-10-17." in _top(text))
    assert b.PAPER_DARK_BADGE not in text
    # the period's matrix: one pair (A vs B) with 181 matches, no position table yet
    assert b.matrix_density(inp.matchups_now) == (1, 1)
    assert "- Matchup matrix: 1 of 1 archetype pair has 30+ matches." in _top(text)


def test_trust_header_without_tables_or_period(tmp_path):
    gold_root(tmp_path).mkdir(parents=True)
    text, inp = b.run(tmp_path, today=TODAY, config_dir=tmp_path / "no-rules", env={})
    top = _top(text)
    assert "- Rules period: none yet — no classified paper lists to pool." in top
    assert "- Paper data on record: no Melee events on record yet." in top
    assert "- MTGO data: 0 events with 0 lists this week; 0 events with 0 lists on record." in top
    assert "- Matchup matrix: no matchup matrix on record yet." in top
    assert b.nothing_changed(inp) in top
