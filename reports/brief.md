# Modern meta brief — week of 2026-12-07

_Generated 2026-12-07 from the gold tables. "This week" below is 2026-11-30 to 2026-12-07._

_Rules period: **2026-05-18** (`config/archetypes/modern-2026-05-18.yml`) — the matchups and positioning below count only matches from this period._

## 1. Forecast field for the weekend of 2026-12-12

Model: `blend(0.5,1,1)` — 50% paper (recent weeks weighted more, half-life 1 week(s)) + 50% recent MTGO lists (last 1 week(s)). Chosen by backtest over 6 past paper week(s): its log-loss was 3.149 against 3.186 for the paper-only baseline (`paper_last`). Log-loss measures how surprised the model was by the lists that actually showed up (lower is better; 0 would mean it called every list).

| Archetype | Forecast share | Paper, last 2 wks | MTGO, last 2 wks |
| --- | ---: | ---: | ---: |
| Energy | 10.1% | 0.0% | 13.0% |
| Broodscale Combo | 8.4% | 0.0% | 5.3% |
| Izzet Prowess | 7.7% | 0.0% | 5.3% |
| Azorius Control | 7.0% | 0.0% | 6.1% |
| Reanimator | 6.8% | 0.0% | 8.0% |
| Affinity | 6.1% | 0.0% | 5.4% |
| Blink | 6.0% | 0.0% | 3.7% |
| Eldrazi Tron | 6.0% | 0.0% | 7.7% |
| Amulet Titan | 5.2% | 0.0% | 6.8% |
| Phoenix | 5.2% | 0.0% | 8.6% |
| Ruby Storm | 3.4% | 0.0% | 5.2% |
| Domain Zoo | 3.3% | 0.0% | 1.0% |

## 2. Movers

Compared with the brief for the week of 2026-11-30, archetypes whose forecast share moved by more than 1.5 points:

| Archetype | Now | Then | Change |
| --- | ---: | ---: | ---: |
| Broodscale Combo | 8.4% | 12.2% | -3.8 pts |

## 3. Best-positioned decks

Expected win rate = the deck's matchup win rates weighted by the forecast field (a mirror counts 50%). Matchup win rates are *shrunk*: pulled toward 50% by ten imaginary even matches, so a 3–0 record doesn't read as 100%. Coverage is how much of the forecast field the deck has a known matchup against; decks below 90% coverage are left out.

| Archetype | Expected WR | Forecast share | Coverage | Matches |
| --- | ---: | ---: | ---: | ---: |
| Broodscale Combo | 53.3% | 8.4% | 100% | 9673 |
| Creativity | 52.9% | 0.3% | 95% | 161 |
| Phoenix | 52.8% | 5.2% | 100% | 947 |
| Tameshi Belcher | 52.8% | 0.9% | 100% | 812 |
| Azorius Control | 52.6% | 7.0% | 100% | 3834 |

Underplayed (forecast share under 3% but expected win rate over 52%): **Creativity** (52.9% on 0.3% of the field, 161 matches); **Tameshi Belcher** (52.8% on 0.9% of the field, 812 matches).

## 4. Matrix changes

49 new MTGO top-8 bracket matches this week (they count toward win rates, never toward meta share).

Matchups with at least 30 matches whose shrunk win rate moved 3 points or more once this week's matches were added: none.

## 5. Data notes

Paper: 0 usable Melee lists from 0 event(s) this week, against 0 last week (+0). MTGO: 14 event(s) fetched with 410 lists.

<!-- mtgmeta-brief {"field": {"Affinity": 0.060717, "Amulet Titan": 0.052038, "Azorius Control": 0.070348, "Blink": 0.060216, "Broodscale Combo": 0.083776, "Burn": 0.003194, "Creativity": 0.002849, "Death's Shadow": 0.001302, "Devoted Druid": 0.022672, "Dimir Midrange": 0.033191, "Domain Zoo": 0.033201, "Dredge": 0.000978, "Eldrazi Aggro": 0.00364, "Eldrazi Tron": 0.059745, "Energy": 0.101226, "Esper Midrange": 0.01569, "Fight Rigging": 0.007633, "Goyf Fling": 0.006489, "Green Tron": 0.004774, "Grinding Station": 0.017831, "Hammer": 0.003033, "Hollow One": 0.003597, "Infect": 0.000238, "Izzet Murktide": 0.003315, "Izzet Prowess": 0.076953, "Living End": 0.022475, "Merfolk": 0.001643, "Mill": 0.001373, "Mono-Red Belcher": 0.002587, "Nantuko Combo": 0.00277, "Necro": 0.005728, "Neobrand": 0.020782, "Phoenix": 0.05171, "Ponza": 0.022075, "Reanimator": 0.068137, "Rhinos": 0.000646, "Ritual Oculus": 0.005427, "Ritual Omnath": 0.003624, "Ruby Storm": 0.033827, "Samwise Combo": 0.00899, "Song of Creation": 0.000592, "Tameshi Belcher": 0.009041, "Wizards": 0.00601, "Yawgmoth": 0.003915}, "generated": "2026-12-07", "model": "blend(0.5,1,1)", "period": "2026-05-18", "target_week": "2026-12-07"} -->
