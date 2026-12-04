# Modern meta brief — week of 2026-11-30

_Generated 2026-12-04 from the gold tables. "This week" below is 2026-11-27 to 2026-12-04._

_Rules period: **2026-05-18** (`config/archetypes/modern-2026-05-18.yml`) — the matchups and positioning below count only matches from this period._

## 1. Forecast field for the weekend of 2026-12-05

Model: `blend(0.5,1,1)` — 50% paper (recent weeks weighted more, half-life 1 week(s)) + 50% recent MTGO lists (last 1 week(s)). Chosen by backtest over 6 past paper week(s): its log-loss was 3.149 against 3.186 for the paper-only baseline (`paper_last`). Log-loss measures how surprised the model was by the lists that actually showed up (lower is better; 0 would mean it called every list).

| Archetype | Forecast share | Paper, last 2 wks | MTGO, last 2 wks |
| --- | ---: | ---: | ---: |
| Broodscale Combo | 12.1% | 0.0% | 8.6% |
| Energy | 9.9% | 0.0% | 13.5% |
| Izzet Prowess | 8.0% | 0.0% | 6.2% |
| Azorius Control | 6.6% | 0.0% | 6.0% |
| Reanimator | 6.3% | 0.0% | 6.5% |
| Eldrazi Tron | 5.9% | 0.0% | 5.9% |
| Phoenix | 5.8% | 0.0% | 9.9% |
| Blink | 5.2% | 0.0% | 3.5% |
| Amulet Titan | 4.8% | 0.0% | 6.5% |
| Affinity | 4.8% | 0.0% | 5.5% |
| Ruby Storm | 4.4% | 0.0% | 4.6% |
| Domain Zoo | 3.0% | 0.0% | 1.2% |

## 2. Movers

Compared with the brief for the week of 2026-11-23, archetypes whose forecast share moved by more than 1.5 points:

| Archetype | Now | Then | Change |
| --- | ---: | ---: | ---: |
| Eldrazi Tron | 5.9% | 4.1% | +1.9 pts |
| Ruby Storm | 4.4% | 2.9% | +1.5 pts |

## 3. Best-positioned decks

Expected win rate = the deck's matchup win rates weighted by the forecast field (a mirror counts 50%). Matchup win rates are *shrunk*: pulled toward 50% by ten imaginary even matches, so a 3–0 record doesn't read as 100%. Coverage is how much of the forecast field the deck has a known matchup against; decks below 90% coverage are left out.

| Archetype | Expected WR | Forecast share | Coverage | Matches |
| --- | ---: | ---: | ---: | ---: |
| Creativity | 53.0% | 0.2% | 95% | 161 |
| Broodscale Combo | 52.9% | 12.1% | 100% | 9673 |
| Phoenix | 52.8% | 5.8% | 100% | 943 |
| Azorius Control | 52.5% | 6.6% | 100% | 3833 |
| Tameshi Belcher | 52.2% | 0.9% | 100% | 812 |

Underplayed (forecast share under 3% but expected win rate over 52%): **Creativity** (53.0% on 0.2% of the field, 161 matches); **Tameshi Belcher** (52.2% on 0.9% of the field, 812 matches).

## 4. Matrix changes

42 new MTGO top-8 bracket matches this week (they count toward win rates, never toward meta share).

Matchups with at least 30 matches whose shrunk win rate moved 3 points or more once this week's matches were added: none.

## 5. Data notes

Paper: 0 usable Melee lists from 0 event(s) this week, against 0 last week (+0). MTGO: 12 event(s) fetched with 347 lists.

<!-- mtgmeta-brief {"field": {"Affinity": 0.047894, "Amulet Titan": 0.048191, "Azorius Control": 0.066328, "Blink": 0.051909, "Broodscale Combo": 0.12129, "Burn": 0.005525, "Creativity": 0.00159, "Death's Shadow": 0.0022, "Devoted Druid": 0.02302, "Dimir Midrange": 0.025781, "Domain Zoo": 0.030495, "Dredge": 0.000978, "Eldrazi Aggro": 0.003814, "Eldrazi Tron": 0.059302, "Energy": 0.099108, "Esper Midrange": 0.011, "Fight Rigging": 0.005115, "Goyf Fling": 0.005404, "Green Tron": 0.006208, "Grinding Station": 0.020497, "Hammer": 0.002671, "Hollow One": 0.004133, "Infect": 0.000238, "Izzet Murktide": 0.00511, "Izzet Prowess": 0.079592, "Living End": 0.025677, "Merfolk": 0.003438, "Mill": 0.001373, "Mono-Red Belcher": 0.001328, "Nantuko Combo": 0.002944, "Necro": 0.01039, "Neobrand": 0.016803, "Phoenix": 0.058448, "Ponza": 0.00786, "Reanimator": 0.063018, "Rhinos": 0.000646, "Ritual Oculus": 0.005601, "Ritual Omnath": 0.004521, "Ruby Storm": 0.044197, "Samwise Combo": 0.009874, "Song of Creation": 0.000592, "Tameshi Belcher": 0.008853, "Wizards": 0.002232, "Yawgmoth": 0.004813}, "generated": "2026-12-04", "model": "blend(0.5,1,1)", "period": "2026-05-18", "target_week": "2026-11-30"} -->
