"""Field forecast: models, backtest selection, positioning."""

from collections import Counter
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from mtgmeta.gold import forecast as fc
from mtgmeta.gold.matrix import gold_root
from mtgmeta.silver.melee import silver_root as melee_root
from mtgmeta.silver.mtgo import silver_root as mtgo_root

W = [date(2026, 9, 7), date(2026, 9, 14), date(2026, 9, 21), date(2026, 9, 28),
     date(2026, 10, 5), date(2026, 10, 12)]


def test_week_helpers():
    assert fc.week_of(date(2026, 11, 8)) == date(2026, 11, 2)      # Sunday -> its Monday
    assert fc.next_target_week(date(2026, 11, 9)) == date(2026, 11, 9)   # Mon -> this Sat
    assert fc.next_target_week(date(2026, 11, 14)) == date(2026, 11, 9)  # Sat -> today
    assert fc.next_target_week(date(2026, 11, 15)) == date(2026, 11, 16)  # Sun -> next Sat


def test_models_use_only_earlier_weeks():
    paper = {W[0]: Counter(A=50, B=50), W[1]: Counter(A=80, B=20), W[2]: Counter(A=0, B=100)}
    mtgo = {W[1]: Counter(A=10, B=30), W[2]: Counter(A=100)}
    assert fc.paper_last(paper, mtgo, W[2]) == {"A": 0.8, "B": 0.2}
    ew = fc.paper_ewma(1)(paper, mtgo, W[2])
    assert abs(ew["A"] - (80 + 25) / 150) < 1e-9          # week 0 weighted 0.5
    assert fc.mtgo_recent(1)(paper, mtgo, W[2]) == {"A": 0.25, "B": 0.75}   # ignores W[2]
    bl = fc.blend(0.5, 1, 1)(paper, mtgo, W[2])
    assert abs(sum(bl.values()) - 1) < 1e-9 and bl["B"] > ew["B"]
    assert fc.paper_last(paper, mtgo, W[0]) == {}


def test_score_prefers_the_right_distribution():
    actual = Counter(A=70, B=30)
    good, _ = fc.score({"A": 0.7, "B": 0.3}, actual)
    bad, tvd = fc.score({"A": 0.3, "B": 0.7}, actual)
    assert good < bad and abs(tvd - 0.4) < 1e-9
    # an archetype the model never saw is a finite loss
    ll, _ = fc.score({"A": 1.0}, Counter(A=1, C=1))
    assert ll < 10


def test_backtest_picks_the_model_that_tracks_mtgo():
    # Paper follows MTGO with a one-week lag: deck C surges online in week 3, in paper week 4.
    paper = {W[0]: Counter(A=100, B=100), W[1]: Counter(A=100, B=100),
             W[2]: Counter(A=100, B=100), W[3]: Counter(A=100, B=100),
             W[4]: Counter(A=60, B=60, C=80), W[5]: Counter(A=50, B=50, C=100)}
    mtgo = {W[0]: Counter(A=20, B=20), W[1]: Counter(A=20, B=20), W[2]: Counter(A=20, B=20),
            W[3]: Counter(A=12, B=12, C=16), W[4]: Counter(A=10, B=10, C=20),
            W[5]: Counter(A=10, B=10, C=20)}
    bt = fc.backtest(paper, mtgo, min_lists=100)
    assert bt.best is not None and bt.best != "paper_last"
    assert bt.means[bt.best]["log_loss"] < bt.means["paper_last"]["log_loss"]
    weeks = {r["week"] for r in bt.rows}
    assert weeks == {W[3].isoformat(), W[4].isoformat(), W[5].isoformat()}
    model = next(m for m in fc.candidates() if m.__name__ == bt.best)
    field = fc.field_forecast(paper, mtgo, model, date(2026, 10, 19))
    assert field[0]["archetype"] == "C" and abs(sum(f["share"] for f in field) - 1) < 1e-9
    assert "chosen" in fc.report(bt, field, [])


def test_position_weights_matrix_by_forecast(tmp_path):
    gold = gold_root(tmp_path)
    gold.mkdir(parents=True)
    rows = []
    for a, b, wr in (("A", "B", 0.7), ("A", "C", 0.4), ("B", "A", 0.3), ("B", "C", 0.6),
                     ("C", "A", 0.6), ("C", "B", 0.4)):
        rows.append({"period": "2026-05-18", "archetype": a, "opponent": b,
                     "win_rate_shrunk": wr, "matches": 50})
    pq.write_table(pa.Table.from_pylist(rows), gold / "matchups.parquet")
    pq.write_table(pa.Table.from_pylist([
        {"period": "2026-05-18", "archetype": x, "share": 1 / 3, "position": 0.5}
        for x in "ABC"]), gold / "archetype_summary.parquet")
    field = [{"archetype": "A", "share": 0.2}, {"archetype": "B", "share": 0.2},
             {"archetype": "C", "share": 0.6}]
    pos = fc.position(tmp_path, field, "2026-05-18")
    by = {p["archetype"]: p for p in pos}
    # A: 0.2*0.5 (mirror) + 0.2*0.7 + 0.6*0.4 = 0.48
    assert abs(by["A"]["expected_wr"] - 0.48) < 1e-9
    assert abs(by["B"]["expected_wr"] - (0.2 * 0.3 + 0.1 + 0.36)) < 1e-9
    assert pos[0]["archetype"] == "B" and by["A"]["matchup_coverage"] == 1.0
    assert by["A"]["current_share"] == 1 / 3
    # saturation (#31) rides along. A is under 50% against the field as it is (60% C
    # beats it) -> 0%. C is exactly 50% against the others (0.6 vs A, 0.4 vs B, equal
    # shares) -> 0%. B: 52.5% vs the proportional rest, A its only predator at 30%, so
    # expected WR(s) = 0.57 - 0.25 s, which reaches 50% at s = 28%.
    assert by["A"]["saturation_share"] == 0.0 and by["C"]["saturation_share"] == 0.0
    assert by["B"]["saturation_share"] == 0.28
    written = fc.write(fc.Backtest([], {}, None), field, pos, tmp_path)
    # no target_week on these rows, so there is nothing to date the history copy by
    assert set(written) == {"field_forecast", "position_forecast"}
    assert Path(written["position_forecast"]).exists()
    table = pq.read_table(written["position_forecast"])
    assert "saturation_share" in table.column_names            # the additive column
    assert table.schema.field("saturation_share").type == pa.float64()
    assert {r["archetype"]: r["saturation_share"] for r in table.to_pylist()} == \
        {"A": 0.0, "B": 0.28, "C": 0.0}
    # None ("> 100%") is a null in the column, which stays a double even when nothing
    # saturates (the thin-period case), so the MCP views see one schema week to week
    mixed = [dict(p, saturation_share=None if p["archetype"] == "C" else p["saturation_share"])
             for p in pos]
    fc.write(fc.Backtest([], {}, None), field, mixed, tmp_path)
    back = {r["archetype"]: r["saturation_share"]
            for r in pq.read_table(written["position_forecast"]).to_pylist()}
    assert back["C"] is None and back["B"] == 0.28
    none = [dict(p, saturation_share=None) for p in pos]
    fc.write(fc.Backtest([], {}, None), field, none, tmp_path)
    assert pq.read_schema(written["position_forecast"]).field("saturation_share").type == \
        pa.float64()


def test_drivers_decompose_the_edge():
    """#40: contributions = 100 x share x (shrunk WR - 50%) and sum to the deck's edge.
    Field A 20% / B 20% / C 60%; A beats B 70%, loses to C 40% (as in the position test,
    expected WR 48%): +4.0 pts from B, -6.0 from C, together -2.0 = 100 x (0.48 - 0.5).
    The mirror and an opponent outside the field (D) contribute nothing."""
    field = [{"archetype": "A", "share": 0.2}, {"archetype": "B", "share": 0.2},
             {"archetype": "C", "share": 0.6}]
    def row(a, b, wr, n=50):
        return {"archetype": a, "opponent": b, "win_rate_shrunk": wr, "matches": n}
    rows = [row("A", "A", 0.5), row("A", "B", 0.7), row("A", "C", 0.4, 12), row("A", "D", 0.9),
            row("B", "A", 0.3), row("C", "A", 0.6)]
    d = fc.drivers(field, rows, "A")
    assert [(x["opponent"], round(x["points"], 9)) for x in d["positive"]] == [("B", 4.0)]
    assert [(x["opponent"], round(x["points"], 9)) for x in d["negative"]] == [("C", -6.0)]
    assert d["negative"][0] == {"opponent": "C", "share": 0.6, "win_rate": 0.4, "matches": 12,
                                "points": d["negative"][0]["points"]}
    total = sum(x["points"] for x in d["positive"] + d["negative"])
    assert abs(total - 100 * (0.48 - 0.5)) < 1e-9
    # B knows only A (30%): coverage 40% (A + its mirror), expected WR 0.16 / 0.4 = 40%,
    # and its one contribution -4.0 = 100 x 0.4 x (0.4375 - 0.5)
    b = fc.drivers(field, rows, "B")
    assert b["positive"] == [] and [x["opponent"] for x in b["negative"]] == ["A"]
    assert abs(b["negative"][0]["points"] - 100 * 0.4 * ((0.2 * 0.3 + 0.2 * 0.5) / 0.4 - 0.5)) \
        < 1e-9
    # the caller's floor (the page uses 10 matches) and top-n
    assert fc.drivers(field, rows, "A", min_matches=20)["negative"] == []
    assert fc.drivers(field, rows, "A", top=0) == {"positive": [], "negative": []}
    # a deck with no known matchup: empty, not an error
    assert fc.drivers(field, rows, "Z") == {"positive": [], "negative": []}
    assert fc.drivers([], rows, "A") == {"positive": [], "negative": []}


def test_saturation_one_for_one_switch():
    """The worked example from issue #31: A beats B 60%, loses to C 40%, forecast
    A 20% / B 50% / C 30%. Every point A gains above 20% goes to C, so expected
    WR(s) = 0.5 s + (1.2 - 2 s) 0.525 + (s - 0.2) 0.4 = 0.55 - 0.15 s, which crosses 50% at
    s = 1/3 -> 34% on the 1-point grid."""
    share = {"A": 0.2, "B": 0.5, "C": 0.3}
    assert fc.saturation({"B": 0.6, "C": 0.4}, share, "A") == 0.34
    # the mirror row, when the matrix hands it over, is skipped as in position()
    assert fc.saturation({"A": 0.5, "B": 0.6, "C": 0.4}, share, "A") == 0.34
    # a deck everyone beats is already under 50% at s = 0
    assert fc.saturation({"B": 0.45, "C": 0.4}, share, "A") == 0.0
    # a deck nobody beats never saturates: the switchers have nowhere to go
    assert fc.saturation({"B": 0.6, "C": 0.55}, share, "A") is None
    # no known opponent in the field: nothing to say
    assert fc.saturation({}, share, "A") is None
    assert fc.saturation({"B": 0.6}, {"A": 1.0}, "A") is None
    # two predators split the switchers by share x margin: C (0.2 x 0.1) and D (0.1 x 0.2)
    # weigh the same, so the switchers meet 35% on average, and A saturates sooner than
    # with C alone
    two = fc.saturation({"B": 0.6, "C": 0.4, "D": 0.3},
                        {"A": 0.2, "B": 0.5, "C": 0.2, "D": 0.1}, "A")
    assert two is not None and two < 0.34
    # rendering for people
    assert fc.format_saturation(0.34) == "~34%" and fc.format_saturation(None) == "> 100%"
    assert fc.format_saturation(0.0) == "~0%"
    # the text report carries the column
    pos = [{"archetype": "A", "expected_wr": 0.52, "matchup_coverage": 1.0,
            "forecast_share": 0.2, "matches": 10, "saturation_share": 0.34},
           {"archetype": "C", "expected_wr": 0.51, "matchup_coverage": 1.0,
            "forecast_share": 0.3, "matches": 10, "saturation_share": None}]
    text = fc.report(fc.Backtest([], {}, None), [], pos)
    assert "favored to" in text and "~34%" in text and "> 100%" in text


def test_mcp_tables_point_at_written_forecast_files(tmp_path):
    from mtgmeta.mcp.queries import TABLES
    fc.gold_root(tmp_path).mkdir(parents=True)
    written = fc.write(fc.Backtest([{"model": "m", "week": "w", "log_loss": 1.0, "tvd": 0.1,
                                     "lists": 1}], {}, None),
                       [{"archetype": "A", "share": 1.0, "target_week": "2026-11-23"}],
                       [{"archetype": "A"}], tmp_path)
    for table, key in (("forecast_backtest", "backtest"), ("field_forecast", "field_forecast"),
                       ("position_forecast", "position_forecast")):
        assert Path(written[key]) == tmp_path / TABLES[table]
    assert Path(written["forecast_history"]).match(TABLES["forecast_history"])


def test_write_keeps_a_dated_copy_per_target_week(tmp_path):
    fc.gold_root(tmp_path).mkdir(parents=True)
    bt = fc.Backtest([], {}, None)
    t0 = datetime(2026, 11, 16, 9, 0, tzinfo=UTC)
    week1 = [{"archetype": "A", "share": 0.6, "model": "m", "target_week": "2026-11-16"},
             {"archetype": "B", "share": 0.4, "model": "m", "target_week": "2026-11-16"}]
    w = fc.write(bt, week1, [], tmp_path, generated_at=t0)
    assert w["forecast_history"] == fc.history_path(tmp_path, "2026-11-16")
    assert w["forecast_history"].parent == fc.forecast_root(tmp_path) / "field_forecast"
    # a refresh within the same target week replaces that week's file ...
    week1b = [{"archetype": "A", "share": 0.7, "model": "m", "target_week": "2026-11-16"},
              {"archetype": "B", "share": 0.3, "model": "m", "target_week": "2026-11-16"}]
    fc.write(bt, week1b, [], tmp_path, generated_at=t0 + timedelta(days=3))
    # ... and the next week adds a new one; field_forecast.parquet is only ever the latest
    week2 = [{"archetype": "A", "share": 0.5, "model": "m", "target_week": "2026-11-23"},
             {"archetype": "C", "share": 0.5, "model": "m", "target_week": "2026-11-23"}]
    fc.write(bt, week2, [], tmp_path, generated_at=t0 + timedelta(days=7))
    files = sorted(p.name for p in fc.history_root(tmp_path).glob("*.parquet"))
    assert files == ["2026-11-16.parquet", "2026-11-23.parquet"]
    assert not list(fc.history_root(tmp_path).glob("*.tmp"))
    old = pq.read_table(fc.history_path(tmp_path, "2026-11-16")).to_pylist()
    assert {r["archetype"]: r["share"] for r in old} == {"A": 0.7, "B": 0.3}
    assert {r["generated_at"] for r in old} == {"2026-11-19T09:00:00Z"}
    latest = pq.read_table(fc.forecast_root(tmp_path) / "field_forecast.parquet").to_pylist()
    assert {r["target_week"] for r in latest} == {"2026-11-23"}
    assert "generated_at" not in latest[0]


def test_result_weights_and_results_models():
    assert fc.result_weight("TOURNAMENT", 1) == 3.0 and fc.result_weight("TOURNAMENT", 8) == 3.0
    assert fc.result_weight("TOURNAMENT", 12) == 2.0 and fc.result_weight("TOURNAMENT", 30) == 1.0
    assert fc.result_weight("LEAGUE", None) == 0.5
    # Online: many C lists 5-0 leagues (volume), but B keeps top-8ing challenges (results).
    lists = {W[1]: Counter(A=10, B=4, C=20)}
    results = {W[1]: Counter(A=10.0, B=12.0, C=10.0)}
    m = fc.MtgoSeries(lists, results)
    assert fc.mtgo_recent(1)({}, m, W[2])["C"] > fc.mtgo_recent(1)({}, m, W[2])["B"]
    assert fc.mtgo_results(1)({}, m, W[2])["B"] > fc.mtgo_results(1)({}, m, W[2])["C"]
    # plain dicts still work as the mtgo input (both flavours read the same series)
    assert fc.mtgo_results(1)({}, lists, W[2]) == fc.mtgo_recent(1)({}, lists, W[2])
    # paper copies the results, so the results-weighted blend scores better
    paper = {w: Counter(A=100, B=100, C=100) for w in W[:4]}
    paper[W[4]] = Counter(A=90, B=130, C=80)
    paper[W[5]] = Counter(A=90, B=140, C=70)
    lists = {w: Counter(A=10, B=4, C=20) for w in W}
    results = {w: Counter(A=10.0, B=16.0, C=8.0) for w in W}
    bt = fc.backtest(paper, fc.MtgoSeries(lists, results), min_lists=100)
    assert bt.best.startswith("blend_r")
    field = fc.field_forecast(paper, fc.MtgoSeries(lists, results), fc.blend_r(0.5, 1, 1),
                              date(2026, 10, 19))
    assert field[0]["archetype"] == "B" and field[0]["mtgo_results_recent"] > \
        field[0]["mtgo_recent"]
    assert "best of each family" in fc.report(bt, field, [])


# -- period-aware field (issue #53) -------------------------------------------

START = date(2026, 10, 5)      # W[4]: a Monday, the new period's first week


def _rules(folder: Path, *starts: str) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    for s in starts:
        (folder / f"modern-{s}.yml").write_text("format: Modern\nrules: []\n")
    return folder


def test_field_uses_only_weeks_in_the_current_period():
    """(a) Paper before and after the period start: the dead deck D, played only before,
    is not in the forecast; the backtest (c) still scores the pre-period weeks."""
    paper = {W[0]: Counter(A=100, D=100), W[1]: Counter(A=100, D=100),
             W[2]: Counter(A=100, D=100), W[3]: Counter(A=100, D=100),
             W[4]: Counter(A=120, B=80), W[5]: Counter(A=110, B=90)}
    mtgo = {w: Counter(A=20, D=20) for w in W[:4]} | {w: Counter(A=10, B=10) for w in W[4:]}
    bt = fc.backtest(paper, mtgo, min_lists=100)
    assert {r["week"] for r in bt.rows} == {w.isoformat() for w in W[3:]}     # (c)
    t = date(2026, 10, 19)
    field = fc.forecast_field(paper, mtgo, bt, t, START)
    names = {f["archetype"] for f in field}
    assert "D" not in names and names == {"A", "B"}
    assert abs(sum(f["share"] for f in field) - 1) < 1e-9
    assert field[0]["model"] == bt.best
    by = {f["archetype"]: f for f in field}
    # paper_recent / mtgo_recent are over the period's weeks too
    assert abs(by["A"]["paper_recent"] - 230 / 400) < 1e-9 and by["A"]["mtgo_recent"] == 0.5
    # unfiltered, the same model still carries D: the filter is what drops it
    unfiltered = fc.forecast_field(paper, mtgo, bt, t)
    assert "D" in {f["archetype"] for f in unfiltered}
    # a week straddling the start counts as new-period only if its Monday is on/after it
    p, m = fc.period_series(paper, fc.MtgoSeries(mtgo, mtgo), START - timedelta(days=3))
    assert set(p) == set(W[4:]) and set(m.lists) == set(m.results) == set(W[4:])
    assert fc.period_series(paper, mtgo, None) == (paper, mtgo)


def test_mtgo_only_period_gives_the_mtgo_field():
    """(b) Paper only before the start, MTGO after: a blend forecasts mtgo_recent(k),
    and with no backtest winner the fallback is mtgo_recent(2), never an empty field."""
    paper = {w: Counter(A=100, D=100) for w in W[:4]}
    lists = {W[4]: Counter(A=30, B=10), W[5]: Counter(A=20, B=20)}
    mtgo = fc.MtgoSeries(lists, lists)
    t = date(2026, 10, 19)
    cur_paper, cur_mtgo = fc.period_series(paper, mtgo, START)
    assert cur_paper == {} and set(cur_mtgo.lists) == set(W[4:])
    want = fc.mtgo_recent(2)(cur_paper, cur_mtgo, t)
    assert want == {"A": 0.625, "B": 0.375}
    assert fc.blend(0.5, 2, 2)(cur_paper, cur_mtgo, t) == want
    assert fc.blend_r(0.3, 1, 2)(cur_paper, cur_mtgo, t) == want
    # the fallback path: nothing to backtest
    field = fc.forecast_field(paper, mtgo, fc.Backtest([], {}, None), t, START)
    assert {f["archetype"]: f["share"] for f in field} == want
    assert field[0]["model"] == "mtgo_recent(2)" and field[0]["paper_recent"] == 0.0
    assert "using mtgo_recent(2) (no paper lists" in fc.report(fc.Backtest([], {}, None),
                                                               field, [])
    # a paper-only winner has nothing to work from, so the MTGO field stands in
    for best in ("paper_last", "paper_ewma(2)", "momentum(1,0.5)"):
        bt = fc.Backtest([], {best: {"weeks": 3, "log_loss": 1.0, "tvd": 0.1}}, best)
        field = fc.forecast_field(paper, mtgo, bt, t, START)
        assert {f["archetype"]: f["share"] for f in field} == want
        assert field[0]["model"] == "mtgo_recent(2)"
        assert f"{best} has no paper lists" in fc.report(bt, field, [])
    # with paper in the period the defaults are as before
    assert fc.choose_model(fc.Backtest([], {}, None), {W[4]: Counter(A=1)}).__name__ == \
        "paper_ewma(2)"
    # nothing in the period at all -> no field
    assert fc.forecast_field(paper, {}, fc.Backtest([], {}, None), t, START) == []


def test_current_period_comes_from_the_rules_folder(tmp_path):
    """(d) Two files, the newer dated in the past -> the newer; a file dated in the
    future never; no folder -> the paper-derived fallback."""
    folder = _rules(tmp_path / "rules", "2026-05-18", "2026-11-30", "2027-03-02")
    (folder / "modern-2027-01-01.draft.yml").write_text("rules: []\n")   # drafts never count
    assert fc.current_period(folder, date(2026, 12, 19), "2026-05-18") == "2026-11-30"
    assert fc.current_period(folder, date(2026, 11, 30)) == "2026-11-30"   # the start day
    assert fc.current_period(folder, date(2026, 11, 29)) == "2026-05-18"
    assert fc.current_period(folder, date(2027, 1, 2)) == "2026-11-30"    # draft ignored
    # before every file nothing applies: the fallback, never the future file
    assert fc.current_period(folder, date(2026, 1, 1), "fallback") == "fallback"
    assert fc.current_period(folder, date(2026, 1, 1)) is None
    assert fc.current_period(tmp_path / "nowhere", date(2026, 12, 19), "2026-05-18") == \
        "2026-05-18"
    assert fc.current_period(None, date(2026, 12, 19)) is None
    assert fc.period_start("2026-11-30") == date(2026, 11, 30)
    assert fc.period_start(None) is None and fc.period_start("odd") is None


def test_run_forecasts_from_the_new_period_while_paper_is_dark(tmp_path):
    """End to end on silver: paper lists only in the old period, MTGO lists in the new
    one -> the field is the new period's MTGO field, positioned against the new
    period's matrix (which only knows its own archetypes)."""
    old, new = "modern-2026-05-18.yml", "modern-2026-11-30.yml"
    m = melee_root(tmp_path)
    _w(m / "events.parquet", [{"tournament_id": 1, "start": "2026-10-17T09:00:00"}])
    _w(m / "decklists.parquet", [{"decklist_id": f"p{i}", "usable": True, "first_tournament_id": 1,
                                  "format": "Modern"} for i in range(4)])
    _w(m / "decklist_archetypes.parquet", [{"decklist_id": f"p{i}", "archetype": a,
                                            "rules_file": old}
                                           for i, a in enumerate("AADD")])
    o = mtgo_root(tmp_path)
    _w(o / "events.parquet", [{"site_name": "chal", "type": "TOURNAMENT"}])
    _w(o / "decklists.parquet", [{"decklist_id": f"m{i}", "site_name": "chal", "usable": True,
                                  "day": "2026-12-13", "rank": i + 1} for i in range(4)])
    _w(o / "decklist_archetypes.parquet", [{"decklist_id": f"m{i}", "archetype": a,
                                            "rules_file": new}
                                           for i, a in enumerate("AAAB")])
    gold = gold_root(tmp_path)
    _w(gold / "matchups.parquet", [
        {"period": "2026-05-18", "archetype": "A", "opponent": "D", "win_rate_shrunk": 0.6,
         "matches": 50},
        {"period": "2026-05-18", "archetype": "D", "opponent": "A", "win_rate_shrunk": 0.4,
         "matches": 50},
        {"period": "2026-11-30", "archetype": "A", "opponent": "B", "win_rate_shrunk": 0.55,
         "matches": 5},
        {"period": "2026-11-30", "archetype": "B", "opponent": "A", "win_rate_shrunk": 0.45,
         "matches": 5}])
    today = date(2026, 12, 19)
    rules = _rules(tmp_path / "rules", "2026-05-18", "2026-11-30")
    paper, mtgo, paper_period = fc.load_series(tmp_path)
    assert paper_period == "2026-05-18" and set(mtgo.lists) == {date(2026, 12, 7)}
    bt, field, pos = fc.run(tmp_path, today=today, config_dir=rules)
    assert bt.best is None
    assert {f["archetype"]: f["share"] for f in field} == {"A": 0.75, "B": 0.25}
    assert field[0]["model"] == "mtgo_recent(2)" and field[0]["target_week"] == "2026-12-14"
    assert all(f["paper_recent"] == 0.0 for f in field)
    assert {p["archetype"] for p in pos} == {"A", "B"}          # the 2026-11-30 matrix
    assert "no paper lists in this rules period" in fc.report(bt, field, pos)
    # no rules folder: the paper-derived period (2026-05-18), so nothing is filtered out,
    # the default paper_ewma(2) applies and positioning reads the old matrix
    bt, field, pos = fc.run(tmp_path, today=today, config_dir=tmp_path / "nowhere")
    assert {f["archetype"] for f in field} == {"A", "D"} and field[0]["model"] == "paper_ewma(2)"
    assert {p["archetype"] for p in pos} == {"A", "D"}


def _w(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.Table.from_pylist(rows), path)
