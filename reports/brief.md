# Modern meta brief — week of 2026-12-07

_Generated 2026-12-10 from the gold tables. "This week" below is 2026-12-03 to 2026-12-10._

_Rules period: **2026-05-18** (`config/archetypes/modern-2026-05-18.yml`) — the matchups and positioning below count only matches from this period._

## 1. Forecast field for the weekend of 2026-12-12

Model: `blend(0.5,1,1)` — 50% paper (recent weeks weighted more, half-life 1 week(s)) + 50% recent MTGO lists (last 1 week(s)). Chosen by backtest over 6 past paper week(s): its log-loss was 3.149 against 3.186 for the paper-only baseline (`paper_last`). Log-loss measures how surprised the model was by the lists that actually showed up (lower is better; 0 would mean it called every list).

| Archetype | Forecast share | Paper, last 2 wks | MTGO, last 2 wks |
| --- | ---: | ---: | ---: |
| Energy | 10.2% | 0.0% | 13.2% |
| Broodscale Combo | 8.7% | 0.0% | 4.7% |
| Izzet Prowess | 8.1% | 0.0% | 5.6% |
| Azorius Control | 6.9% | 0.0% | 6.0% |
| Affinity | 6.2% | 0.0% | 5.9% |
| Blink | 6.2% | 0.0% | 4.0% |
| Reanimator | 6.0% | 0.0% | 7.2% |
| Eldrazi Tron | 5.7% | 0.0% | 7.4% |
| Amulet Titan | 5.0% | 0.0% | 6.6% |
| Phoenix | 4.9% | 0.0% | 8.1% |
| Ruby Storm | 3.7% | 0.0% | 5.3% |
| Domain Zoo | 3.4% | 0.0% | 1.1% |

## 2. Movers

Compared with the brief for the week of 2026-11-30, archetypes whose forecast share moved by more than 1.5 points:

| Archetype | Now | Then | Change |
| --- | ---: | ---: | ---: |
| Broodscale Combo | 8.7% | 12.2% | -3.5 pts |
| Affinity | 6.2% | 4.7% | +1.5 pts |

## 3. Best-positioned decks

Expected win rate = the deck's matchup win rates weighted by the forecast field (a mirror counts 50%). Matchup win rates are *shrunk*: pulled toward 50% by ten imaginary even matches, so a 3–0 record doesn't read as 100%. Coverage is how much of the forecast field the deck has a known matchup against; decks below 90% coverage are left out.

| Archetype | Expected WR | Forecast share | Coverage | Matches |
| --- | ---: | ---: | ---: | ---: |
| Broodscale Combo | 53.2% | 8.7% | 100% | 9677 |
| Creativity | 52.8% | 0.2% | 95% | 161 |
| Phoenix | 52.7% | 4.9% | 100% | 956 |
| Tameshi Belcher | 52.7% | 0.8% | 100% | 812 |
| Azorius Control | 52.6% | 6.9% | 100% | 3850 |

Underplayed (forecast share under 3% but expected win rate over 52%): **Creativity** (52.8% on 0.2% of the field, 161 matches); **Tameshi Belcher** (52.7% on 0.8% of the field, 812 matches).

## 4. Matrix changes

105 new MTGO top-8 bracket matches this week (they count toward win rates, never toward meta share).

Matchups with at least 30 matches whose shrunk win rate moved 3 points or more once this week's matches were added: none.

## 5. Data notes

Paper: 0 usable Melee lists from 0 event(s) this week, against 0 last week (+0). MTGO: 22 event(s) fetched with 664 lists.

<!-- mtgmeta-brief {"field": {"Affinity": 0.062094, "Amulet Titan": 0.049598, "Azorius Control": 0.0689, "Blink": 0.061973, "Broodscale Combo": 0.086868, "Burn": 0.002698, "Creativity": 0.002353, "Death's Shadow": 0.001302, "Devoted Druid": 0.023741, "Dimir Midrange": 0.033422, "Domain Zoo": 0.033774, "Dredge": 0.000978, "Eldrazi Aggro": 0.004174, "Eldrazi Tron": 0.05658, "Energy": 0.102415, "Esper Midrange": 0.019355, "Fight Rigging": 0.007405, "Goyf Fling": 0.005764, "Green Tron": 0.004278, "Grinding Station": 0.018214, "Hammer": 0.002537, "Hollow One": 0.003101, "Infect": 0.000238, "Izzet Murktide": 0.003315, "Izzet Prowess": 0.080772, "Living End": 0.024652, "Merfolk": 0.001643, "Mill": 0.0029, "Mono-Red Belcher": 0.002855, "Nantuko Combo": 0.001778, "Necro": 0.007026, "Neobrand": 0.019906, "Phoenix": 0.048545, "Ponza": 0.017649, "Reanimator": 0.059667, "Rhinos": 0.000646, "Ritual Oculus": 0.005962, "Ritual Omnath": 0.004387, "Ruby Storm": 0.03734, "Samwise Combo": 0.0088, "Song of Creation": 0.000592, "Tameshi Belcher": 0.007552, "Wizards": 0.008338, "Yawgmoth": 0.003915}, "generated": "2026-12-10", "model": "blend(0.5,1,1)", "period": "2026-05-18", "target_week": "2026-12-07"} -->
