# Modern meta brief — week of 2026-12-14

_Generated 2026-12-19 from the gold tables. "This week" below is 2026-12-12 to 2026-12-19._

_Rules period: **2026-11-30** (`config/archetypes/modern-2026-11-30.yml`) — the matchups and positioning below count only matches from this period._

## 1. Forecast field for the weekend of 2026-12-19

Model: `blend(0.5,1,1)` — 50% paper (recent weeks weighted more, half-life 1 week(s): the age at which a week's weight has halved) + 50% recent MTGO lists (last 1 week(s)). Chosen by backtest over 6 past paper week(s): its log-loss was 3.149 against 3.186 for the paper-only baseline (`paper_last`). Log-loss measures how surprised the model was by the lists that actually showed up (lower is better; 0 would mean it called every list).

No paper event of the current rules period (from 2026-11-30) has published lists yet, so this forecast is the MTGO field alone (`mtgo_recent(1)`); paper blends back in as events publish.

| Archetype | Forecast share | Paper, last 2 wks | MTGO, last 2 wks |
| --- | ---: | ---: | ---: |
| Energy | 16.1% | 0.0% | 14.8% |
| Eldrazi Tron | 9.4% | 0.0% | 9.0% |
| Affinity | 7.4% | 0.0% | 7.4% |
| Phoenix | 7.0% | 0.0% | 7.1% |
| Dimir Midrange | 6.5% | 0.0% | 5.5% |
| Azorius Control | 5.7% | 0.0% | 6.0% |
| Izzet Prowess | 5.1% | 0.0% | 5.5% |
| Reanimator | 5.1% | 0.0% | 6.1% |
| Ruby Storm | 4.8% | 0.0% | 4.8% |
| Amulet Titan | 4.5% | 0.0% | 5.6% |
| Living End | 3.8% | 0.0% | 3.5% |
| Blink | 3.8% | 0.0% | 4.4% |

## 2. Track record

No real weekend has been forecast and scored yet; the backtest numbers above are the only evidence.

## 3. Movers

Compared with the brief for the week of 2026-12-07, archetypes whose forecast share moved by more than 1.5 points:

| Archetype | Now | Then | Change |
| --- | ---: | ---: | ---: |
| Broodscale Combo | 0.0% | 8.7% | -8.7 pts |
| Energy | 16.1% | 10.2% | +5.9 pts |
| Eldrazi Tron | 9.4% | 5.7% | +3.8 pts |
| Dimir Midrange | 6.5% | 3.3% | +3.2 pts |
| Izzet Prowess | 5.1% | 8.1% | -2.9 pts |
| Blink | 3.8% | 6.2% | -2.4 pts |
| Phoenix | 7.0% | 4.9% | +2.2 pts |
| Devoted Druid | 0.3% | 2.4% | -2.0 pts |
| Domain Zoo | 1.4% | 3.4% | -2.0 pts |

## 4. Best-positioned decks

Expected win rate = the deck's matchup win rates weighted by the forecast field (a mirror counts 50%). Matchup win rates are *shrunk*: pulled toward 50% by ten imaginary even matches, so a 3–0 record doesn't read as 100%. Coverage is how much of the forecast field the deck has a known matchup against; decks below 90% coverage are left out. Favored up to ~X% of the field: the share at which the deck's expected win rate falls to 50% if every extra player on it is matched by one switching to a deck that beats it.

No deck reaches 90% coverage.

No underplayed deck (forecast share under 3% with expected win rate over 52%).

## 5. Matrix changes

84 new MTGO top-8 bracket matches this week (they count toward win rates, never toward meta share).

Matchups with at least 30 matches whose shrunk win rate moved 3 points or more once this week's matches were added: none.

## 6. Data notes

Paper: 0 usable Melee lists from 0 event(s) this week, against 0 last week (+0). MTGO: 18 event(s) fetched with 525 lists.

Most recent Melee event with ≥ 150 classified lists (the forecast's bar for a paper week it can score): 2026-10-17 (MTG SEA Championship Final 2026-27 Round 1), 63 days ago.

<!-- mtgmeta-brief {"field": {"Affinity": 0.073756, "Amulet Titan": 0.044597, "Azorius Control": 0.056604, "Blink": 0.037736, "Creativity": 0.005146, "Death's Shadow": 0.003431, "Devoted Druid": 0.003431, "Dimir Midrange": 0.06518, "Domain Zoo": 0.013722, "Eldrazi Aggro": 0.012007, "Eldrazi Tron": 0.09434, "Energy": 0.161235, "Esper Midrange": 0.025729, "Fight Rigging": 0.005146, "Goyf Fling": 0.013722, "Green Tron": 0.003431, "Grinding Station": 0.008576, "Hollow One": 0.001715, "Izzet Prowess": 0.051458, "Living End": 0.037736, "Merfolk": 0.003431, "Mill": 0.003431, "Nantuko Combo": 0.003431, "Necro": 0.020583, "Neobrand": 0.012007, "Phoenix": 0.070326, "Ponza": 0.018868, "Reanimator": 0.051458, "Rhinos": 0.001715, "Ritual Oculus": 0.003431, "Ritual Omnath": 0.017153, "Ruby Storm": 0.048027, "Samwise Combo": 0.008576, "Tameshi Belcher": 0.008576, "Wizards": 0.003431, "Yawgmoth": 0.006861}, "generated": "2026-12-19", "model": "blend(0.5,1,1)", "period": "2026-11-30", "target_week": "2026-12-14"} -->
