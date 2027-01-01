# Modern meta brief — week of 2026-12-28

_Generated 2027-01-01 from the gold tables. "This week" below is 2026-12-25 to 2027-01-01._

_Rules period: **2026-11-30** (`config/archetypes/modern-2026-11-30.yml`) — the matchups and positioning below count only matches from this period._

**Data behind this brief**

- Data as of: 2027-01-01 13:07 UTC (GitHub Actions run #155, id 53141499140); refreshes twice a day.
- Rules period: 2026-11-30 — the rules deciding each list's archetype.
- Paper data this period: no Melee events this period yet. **Paper dark — MTGO only.**
- MTGO data: 13 events with 400 lists this week; 86 events with 2543 lists this period.
- Matchup matrix: 0 of 146 archetype pairs have 30+ matches; decks with 90%+ coverage hold 7% of the forecast field.

**What changed since last week**

- Movers since the brief for the week of 2026-12-21 (forecast share, more than 1.5 points): Energy -4.0 pts (now 12.9%); Eldrazi Tron +3.7 pts (now 12.0%); Azorius Control +2.9 pts (now 7.3%); Grinding Station -2.3 pts (now 1.5%); and 4 more in the movers section.
- 77 new MTGO top-8 bracket matches joined the matrix this week (win rates only, never meta share).

## 1. Forecast field for the weekend of 2027-01-02

Model: `blend(0.5,1,1)` — 50% paper (recent weeks weighted more, half-life 1 week(s): the age at which a week's weight has halved) + 50% recent MTGO lists (last 1 week(s)). Chosen by backtest over 6 past paper week(s): its log-loss was 3.149 against 3.186 for the paper-only baseline (`paper_last`). Log-loss measures how surprised the model was by the lists that actually showed up (lower is better; 0 would mean it called every list).

No paper event of the current rules period (from 2026-11-30) has published lists yet, so this forecast is the MTGO field alone (`mtgo_recent(1)`); paper blends back in as events publish.

| Archetype | Forecast share | Paper, last 2 wks | MTGO, last 2 wks |
| --- | ---: | ---: | ---: |
| Energy | 12.9% | 0.0% | 14.8% |
| Eldrazi Tron | 12.0% | 0.0% | 10.2% |
| Azorius Control | 7.3% | 0.0% | 6.0% |
| Dimir Midrange | 6.9% | 0.0% | 6.5% |
| Izzet Prowess | 6.6% | 0.0% | 6.0% |
| Reanimator | 6.4% | 0.0% | 6.3% |
| Affinity | 5.6% | 0.0% | 6.6% |
| Amulet Titan | 5.4% | 0.0% | 5.3% |
| Living End | 5.0% | 0.0% | 5.1% |
| Phoenix | 3.5% | 0.0% | 4.2% |
| Blink | 3.1% | 0.0% | 3.3% |
| Ruby Storm | 3.1% | 0.0% | 3.8% |

## 2. Track record

No real weekend has been forecast and scored yet; the backtest numbers above are the only evidence.

## 3. Movers

Compared with the brief for the week of 2026-12-21, archetypes whose forecast share moved by more than 1.5 points:

| Archetype | Now | Then | Change |
| --- | ---: | ---: | ---: |
| Energy | 12.9% | 16.9% | -4.0 pts |
| Eldrazi Tron | 12.0% | 8.3% | +3.7 pts |
| Azorius Control | 7.3% | 4.4% | +2.9 pts |
| Grinding Station | 1.5% | 3.8% | -2.3 pts |
| Affinity | 5.6% | 7.6% | -2.0 pts |
| Phoenix | 3.5% | 5.1% | -1.6 pts |
| Ruby Storm | 3.1% | 4.7% | -1.6 pts |
| Death's Shadow | 1.7% | 0.2% | +1.5 pts |

## 4. Best-positioned decks

Expected win rate = the deck's matchup win rates weighted by the forecast field (a mirror counts 50%). Matchup win rates are *shrunk*: pulled toward 50% by ten imaginary even matches, so a 3–0 record doesn't read as 100%. Coverage is how much of the forecast field the deck has a known matchup against; decks below 90% coverage are left out. Favored up to ~X% of the field: the share at which the deck's expected win rate falls to 50% if every extra player on it is matched by one switching to a deck that beats it.

| Archetype | Expected WR | Favored up to | Forecast share | Coverage | Matches |
| --- | ---: | ---: | ---: | ---: | ---: |
| Azorius Control | 45.5% | ~0% | 7.3% | 92% | 64 |

Each deck's edge comes from its matchups: a matchup's *contribution* is how many points of the deck's edge it supplies — that opponent's forecast share times how far above or below 50% the matchup is.

- Azorius Control: +0.4 pts from Ruby Storm (3.1% of the field, 62% matchup, 6 matches), +0.2 from Living End (5.0% of the field, 55% matchup, 1 matches), +0.1 from Blink (3.1% of the field, 55% matchup, 1 matches); −1.2 from Eldrazi Tron (12.0% of the field, 40% matchup, 5 matches), −1.2 from Dimir Midrange (6.9% of the field, 33% matchup, 5 matches), −1.1 from Energy (12.9% of the field, 42% matchup, 14 matches)

No underplayed deck (forecast share under 3% with expected win rate over 52%).

## 5. Matrix changes

77 new MTGO top-8 bracket matches this week (they count toward win rates, never toward meta share).

Matchups with at least 30 matches whose shrunk win rate moved 3 points or more once this week's matches were added: none.

## 6. Data notes

Paper: 0 usable Melee lists from 0 event(s) this week, against 0 last week (+0). MTGO: 13 event(s) fetched with 400 lists.

Most recent Melee event with ≥ 150 classified lists (the forecast's bar for a paper week it can score): 2026-10-17 (MTG SEA Championship Final 2026-27 Round 1), 76 days ago.

<!-- mtgmeta-brief {"field": {"Affinity": 0.055985, "Amulet Titan": 0.054054, "Azorius Control": 0.073359, "Blink": 0.030888, "Burn": 0.003861, "Creativity": 0.003861, "Death's Shadow": 0.017375, "Devoted Druid": 0.001931, "Dimir Midrange": 0.069498, "Domain Zoo": 0.005792, "Eldrazi Tron": 0.119691, "Energy": 0.129344, "Esper Midrange": 0.011583, "Goyf Fling": 0.005792, "Green Tron": 0.007722, "Grinding Station": 0.015444, "Hammer": 0.001931, "Hollow One": 0.007722, "Izzet Murktide": 0.001931, "Izzet Prowess": 0.065637, "Living End": 0.050193, "Mill": 0.001931, "Nantuko Combo": 0.007722, "Necro": 0.021236, "Neobrand": 0.019305, "Phoenix": 0.034749, "Ponza": 0.027027, "Reanimator": 0.063707, "Ritual Omnath": 0.009653, "Ruby Storm": 0.030888, "Samwise Combo": 0.017375, "Tameshi Belcher": 0.025097, "Wizards": 0.001931, "Yawgmoth": 0.005792}, "generated": "2027-01-01", "model": "blend(0.5,1,1)", "period": "2026-11-30", "target_week": "2026-12-28"} -->
