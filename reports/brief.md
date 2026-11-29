# Modern meta brief — week of 2026-11-30

_Generated 2026-11-29 from the gold tables. "This week" below is 2026-11-22 to 2026-11-29._

_Rules period: **2026-05-18** (`config/archetypes/modern-2026-05-18.yml`) — the matchups and positioning below count only matches from this period._

## 1. Forecast field for the weekend of 2026-12-05

Model: `blend(0.5,1,1)` — 50% paper (recent weeks weighted more, half-life 1 week(s)) + 50% recent MTGO lists (last 1 week(s)). Chosen by backtest over 6 past paper week(s): its log-loss was 3.149 against 3.186 for the paper-only baseline (`paper_last`). Log-loss measures how surprised the model was by the lists that actually showed up (lower is better; 0 would mean it called every list).

| Archetype | Forecast share | Paper, last 2 wks | MTGO, last 2 wks |
| --- | ---: | ---: | ---: |
| Broodscale Combo | 12.2% | 0.0% | 8.7% |
| Energy | 10.1% | 0.0% | 13.7% |
| Izzet Prowess | 8.0% | 0.0% | 6.3% |
| Azorius Control | 6.6% | 0.0% | 6.0% |
| Reanimator | 6.6% | 0.0% | 6.6% |
| Eldrazi Tron | 6.2% | 0.0% | 6.1% |
| Phoenix | 5.9% | 0.0% | 10.0% |
| Blink | 5.2% | 0.0% | 3.5% |
| Affinity | 4.6% | 0.0% | 5.4% |
| Amulet Titan | 4.5% | 0.0% | 6.2% |
| Ruby Storm | 4.4% | 0.0% | 4.5% |
| Domain Zoo | 3.1% | 0.0% | 1.3% |

## 2. Movers

Compared with the brief for the week of 2026-11-23, archetypes whose forecast share moved by more than 1.5 points:

| Archetype | Now | Then | Change |
| --- | ---: | ---: | ---: |
| Eldrazi Tron | 6.2% | 4.1% | +2.1 pts |
| Ruby Storm | 4.4% | 2.9% | +1.5 pts |

## 3. Best-positioned decks

Expected win rate = the deck's matchup win rates weighted by the forecast field (a mirror counts 50%). Matchup win rates are *shrunk*: pulled toward 50% by ten imaginary even matches, so a 3–0 record doesn't read as 100%. Coverage is how much of the forecast field the deck has a known matchup against; decks below 90% coverage are left out.

| Archetype | Expected WR | Forecast share | Coverage | Matches |
| --- | ---: | ---: | ---: | ---: |
| Creativity | 53.0% | 0.2% | 95% | 161 |
| Broodscale Combo | 52.9% | 12.2% | 100% | 9667 |
| Phoenix | 52.8% | 5.9% | 100% | 941 |
| Azorius Control | 52.4% | 6.6% | 100% | 3824 |
| Tameshi Belcher | 52.1% | 0.8% | 100% | 812 |

Underplayed (forecast share under 3% but expected win rate over 52%): **Creativity** (53.0% on 0.2% of the field, 161 matches); **Tameshi Belcher** (52.1% on 0.8% of the field, 812 matches).

## 4. Matrix changes

91 new MTGO top-8 bracket matches this week (they count toward win rates, never toward meta share).

Matchups with at least 30 matches whose shrunk win rate moved 3 points or more once this week's matches were added: none.

## 5. Data notes

Paper: 0 usable Melee lists from 0 event(s) this week, against 0 last week (+0). MTGO: 20 event(s) fetched with 611 lists.

<!-- mtgmeta-brief {"field": {"Affinity": 0.045614, "Amulet Titan": 0.044999, "Azorius Control": 0.065828, "Blink": 0.051659, "Broodscale Combo": 0.122336, "Burn": 0.005966, "Creativity": 0.00159, "Death's Shadow": 0.00231, "Devoted Druid": 0.022674, "Dimir Midrange": 0.023626, "Domain Zoo": 0.030936, "Dredge": 0.000978, "Eldrazi Aggro": 0.004145, "Eldrazi Tron": 0.062033, "Energy": 0.101008, "Esper Midrange": 0.009647, "Fight Rigging": 0.005115, "Goyf Fling": 0.004727, "Green Tron": 0.004523, "Grinding Station": 0.022374, "Hammer": 0.002781, "Hollow One": 0.004354, "Infect": 0.000238, "Izzet Murktide": 0.005331, "Izzet Prowess": 0.07999, "Living End": 0.025758, "Merfolk": 0.003659, "Mill": 0.001373, "Mono-Red Belcher": 0.001328, "Nantuko Combo": 0.003275, "Necro": 0.010266, "Neobrand": 0.016001, "Phoenix": 0.059038, "Ponza": 0.00797, "Reanimator": 0.065639, "Rhinos": 0.000646, "Ritual Oculus": 0.005933, "Ritual Omnath": 0.004632, "Ruby Storm": 0.043918, "Samwise Combo": 0.009749, "Song of Creation": 0.000592, "Tameshi Belcher": 0.008286, "Wizards": 0.002232, "Yawgmoth": 0.004923}, "generated": "2026-11-29", "model": "blend(0.5,1,1)", "period": "2026-05-18", "target_week": "2026-11-30"} -->
