# Modern meta brief — week of 2026-12-14

_Generated 2026-12-13 from the gold tables. "This week" below is 2026-12-06 to 2026-12-13._

_Rules period: **2026-05-18** (`config/archetypes/modern-2026-05-18.yml`) — the matchups and positioning below count only matches from this period._

## 1. Forecast field for the weekend of 2026-12-19

Model: `blend(0.5,1,1)` — 50% paper (recent weeks weighted more, half-life 1 week(s)) + 50% recent MTGO lists (last 1 week(s)). Chosen by backtest over 6 past paper week(s): its log-loss was 3.149 against 3.186 for the paper-only baseline (`paper_last`). Log-loss measures how surprised the model was by the lists that actually showed up (lower is better; 0 would mean it called every list).

| Archetype | Forecast share | Paper, last 2 wks | MTGO, last 2 wks |
| --- | ---: | ---: | ---: |
| Energy | 11.1% | 0.0% | 14.3% |
| Izzet Prowess | 8.2% | 0.0% | 5.9% |
| Broodscale Combo | 8.1% | 0.0% | 1.0% |
| Eldrazi Tron | 6.5% | 0.0% | 7.8% |
| Blink | 6.3% | 0.0% | 4.9% |
| Affinity | 6.2% | 0.0% | 7.3% |
| Azorius Control | 6.0% | 0.0% | 5.6% |
| Phoenix | 5.1% | 0.0% | 7.3% |
| Reanimator | 4.9% | 0.0% | 6.1% |
| Dimir Midrange | 4.1% | 0.0% | 5.1% |
| Ruby Storm | 4.0% | 0.0% | 4.9% |
| Amulet Titan | 3.7% | 0.0% | 5.6% |

## 2. Movers

Compared with the brief for the week of 2026-12-07, archetypes whose forecast share moved by more than 1.5 points: none.

## 3. Best-positioned decks

Expected win rate = the deck's matchup win rates weighted by the forecast field (a mirror counts 50%). Matchup win rates are *shrunk*: pulled toward 50% by ten imaginary even matches, so a 3–0 record doesn't read as 100%. Coverage is how much of the forecast field the deck has a known matchup against; decks below 90% coverage are left out.

| Archetype | Expected WR | Forecast share | Coverage | Matches |
| --- | ---: | ---: | ---: | ---: |
| Broodscale Combo | 53.7% | 8.1% | 100% | 9677 |
| Tameshi Belcher | 52.7% | 0.7% | 99% | 812 |
| Creativity | 52.6% | 0.3% | 93% | 161 |
| Phoenix | 52.5% | 5.1% | 100% | 956 |
| Azorius Control | 52.2% | 6.0% | 100% | 3852 |

Underplayed (forecast share under 3% but expected win rate over 52%): **Tameshi Belcher** (52.7% on 0.7% of the field, 812 matches); **Creativity** (52.6% on 0.3% of the field, 161 matches).

## 4. Matrix changes

77 new MTGO top-8 bracket matches this week (they count toward win rates, never toward meta share).

Matchups with at least 30 matches whose shrunk win rate moved 3 points or more once this week's matches were added: none.

## 5. Data notes

Paper: 0 usable Melee lists from 0 event(s) this week, against 0 last week (+0). MTGO: 17 event(s) fetched with 511 lists.

<!-- mtgmeta-brief {"field": {"Affinity": 0.062069, "Amulet Titan": 0.036975, "Azorius Control": 0.06033, "Blink": 0.062799, "Broodscale Combo": 0.08126, "Burn": 0.001934, "Creativity": 0.002853, "Death's Shadow": 0.003828, "Devoted Druid": 0.018896, "Dimir Midrange": 0.040824, "Domain Zoo": 0.030692, "Dredge": 0.000978, "Eldrazi Aggro": 0.009959, "Eldrazi Tron": 0.064894, "Energy": 0.111496, "Esper Midrange": 0.019503, "Fight Rigging": 0.008902, "Goyf Fling": 0.010287, "Green Tron": 0.004777, "Grinding Station": 0.010287, "Hammer": 0.001773, "Hollow One": 0.002338, "Infect": 0.000238, "Izzet Murktide": 0.003315, "Izzet Prowess": 0.082067, "Living End": 0.028823, "Merfolk": 0.002906, "Mill": 0.002636, "Mono-Red Belcher": 0.001328, "Nantuko Combo": 0.002776, "Necro": 0.01331, "Neobrand": 0.014504, "Phoenix": 0.050546, "Ponza": 0.0158, "Reanimator": 0.049306, "Rhinos": 0.000646, "Ritual Oculus": 0.005434, "Ritual Omnath": 0.0112, "Ruby Storm": 0.040191, "Samwise Combo": 0.007744, "Song of Creation": 0.000592, "Tameshi Belcher": 0.006525, "Wizards": 0.004757, "Yawgmoth": 0.007703}, "generated": "2026-12-13", "model": "blend(0.5,1,1)", "period": "2026-05-18", "target_week": "2026-12-14"} -->
