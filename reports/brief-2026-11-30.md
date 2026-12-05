# Modern meta brief — week of 2026-11-30

_Generated 2026-12-05 from the gold tables. "This week" below is 2026-11-28 to 2026-12-05._

_Rules period: **2026-05-18** (`config/archetypes/modern-2026-05-18.yml`) — the matchups and positioning below count only matches from this period._

## 1. Forecast field for the weekend of 2026-12-05

Model: `blend(0.5,1,1)` — 50% paper (recent weeks weighted more, half-life 1 week(s)) + 50% recent MTGO lists (last 1 week(s)). Chosen by backtest over 6 past paper week(s): its log-loss was 3.149 against 3.186 for the paper-only baseline (`paper_last`). Log-loss measures how surprised the model was by the lists that actually showed up (lower is better; 0 would mean it called every list).

| Archetype | Forecast share | Paper, last 2 wks | MTGO, last 2 wks |
| --- | ---: | ---: | ---: |
| Broodscale Combo | 12.2% | 0.0% | 8.6% |
| Energy | 9.8% | 0.0% | 13.4% |
| Izzet Prowess | 7.9% | 0.0% | 6.1% |
| Azorius Control | 6.6% | 0.0% | 6.0% |
| Reanimator | 6.4% | 0.0% | 6.5% |
| Eldrazi Tron | 5.9% | 0.0% | 5.9% |
| Phoenix | 5.9% | 0.0% | 9.9% |
| Blink | 5.3% | 0.0% | 3.6% |
| Amulet Titan | 5.0% | 0.0% | 6.6% |
| Affinity | 4.7% | 0.0% | 5.4% |
| Ruby Storm | 4.3% | 0.0% | 4.6% |
| Domain Zoo | 3.1% | 0.0% | 1.3% |

## 2. Movers

Compared with the brief for the week of 2026-11-23, archetypes whose forecast share moved by more than 1.5 points:

| Archetype | Now | Then | Change |
| --- | ---: | ---: | ---: |
| Eldrazi Tron | 5.9% | 4.1% | +1.8 pts |

## 3. Best-positioned decks

Expected win rate = the deck's matchup win rates weighted by the forecast field (a mirror counts 50%). Matchup win rates are *shrunk*: pulled toward 50% by ten imaginary even matches, so a 3–0 record doesn't read as 100%. Coverage is how much of the forecast field the deck has a known matchup against; decks below 90% coverage are left out.

| Archetype | Expected WR | Forecast share | Coverage | Matches |
| --- | ---: | ---: | ---: | ---: |
| Creativity | 53.0% | 0.2% | 95% | 161 |
| Phoenix | 52.9% | 5.9% | 100% | 946 |
| Broodscale Combo | 52.9% | 12.2% | 100% | 9673 |
| Azorius Control | 52.5% | 6.6% | 100% | 3834 |
| Tameshi Belcher | 52.2% | 0.9% | 100% | 812 |

Underplayed (forecast share under 3% but expected win rate over 52%): **Creativity** (53.0% on 0.2% of the field, 161 matches); **Tameshi Belcher** (52.2% on 0.9% of the field, 812 matches).

## 4. Matrix changes

63 new MTGO top-8 bracket matches this week (they count toward win rates, never toward meta share).

Matchups with at least 30 matches whose shrunk win rate moved 3 points or more once this week's matches were added: none.

## 5. Data notes

Paper: 0 usable Melee lists from 0 event(s) this week, against 0 last week (+0). MTGO: 18 event(s) fetched with 538 lists.

<!-- mtgmeta-brief {"field": {"Affinity": 0.046675, "Amulet Titan": 0.04988, "Azorius Control": 0.066465, "Blink": 0.052826, "Broodscale Combo": 0.121594, "Burn": 0.00533, "Creativity": 0.002439, "Death's Shadow": 0.002151, "Devoted Druid": 0.022727, "Dimir Midrange": 0.025801, "Domain Zoo": 0.031149, "Dredge": 0.000978, "Eldrazi Aggro": 0.003667, "Eldrazi Tron": 0.058903, "Energy": 0.098143, "Esper Midrange": 0.011557, "Fight Rigging": 0.005115, "Goyf Fling": 0.006106, "Green Tron": 0.006061, "Grinding Station": 0.019668, "Hammer": 0.002622, "Hollow One": 0.004036, "Infect": 0.000238, "Izzet Murktide": 0.005013, "Izzet Prowess": 0.078929, "Living End": 0.025599, "Merfolk": 0.003341, "Mill": 0.001373, "Mono-Red Belcher": 0.001328, "Nantuko Combo": 0.003646, "Necro": 0.01, "Neobrand": 0.017115, "Phoenix": 0.058508, "Ponza": 0.007811, "Reanimator": 0.063516, "Rhinos": 0.000646, "Ritual Oculus": 0.005455, "Ritual Omnath": 0.004473, "Ruby Storm": 0.043387, "Samwise Combo": 0.009484, "Song of Creation": 0.000592, "Tameshi Belcher": 0.008658, "Wizards": 0.002232, "Yawgmoth": 0.004764}, "generated": "2026-12-05", "model": "blend(0.5,1,1)", "period": "2026-05-18", "target_week": "2026-11-30"} -->
