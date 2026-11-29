# Modern meta brief — week of 2026-11-30

_Generated 2026-11-29 from the gold tables. "This week" below is 2026-11-22 to 2026-11-29._

_Rules period: **2026-05-18** (`config/archetypes/modern-2026-05-18.yml`) — the matchups and positioning below count only matches from this period._

## 1. Forecast field for the weekend of 2026-12-05

Model: `blend(0.5,1,1)` — 50% paper (recent weeks weighted more, half-life 1 week(s)) + 50% recent MTGO lists (last 1 week(s)). Chosen by backtest over 6 past paper week(s): its log-loss was 3.149 against 3.186 for the paper-only baseline (`paper_last`). Log-loss measures how surprised the model was by the lists that actually showed up (lower is better; 0 would mean it called every list).

| Archetype | Forecast share | Paper, last 2 wks | MTGO, last 2 wks |
| --- | ---: | ---: | ---: |
| Broodscale Combo | 12.4% | 0.0% | 8.9% |
| Energy | 10.1% | 0.0% | 13.7% |
| Izzet Prowess | 8.3% | 0.0% | 6.5% |
| Azorius Control | 7.0% | 0.0% | 6.3% |
| Reanimator | 6.2% | 0.0% | 6.2% |
| Phoenix | 6.1% | 0.0% | 10.2% |
| Eldrazi Tron | 6.0% | 0.0% | 5.7% |
| Blink | 5.1% | 0.0% | 3.5% |
| Amulet Titan | 4.6% | 0.0% | 6.3% |
| Affinity | 3.9% | 0.0% | 4.9% |
| Ruby Storm | 3.8% | 0.0% | 3.9% |
| Domain Zoo | 3.2% | 0.0% | 1.4% |

## 2. Movers

Compared with the brief for the week of 2026-11-23, archetypes whose forecast share moved by more than 1.5 points:

| Archetype | Now | Then | Change |
| --- | ---: | ---: | ---: |
| Affinity | 3.9% | 5.9% | -2.0 pts |
| Eldrazi Tron | 6.0% | 4.1% | +1.9 pts |

## 3. Best-positioned decks

Expected win rate = the deck's matchup win rates weighted by the forecast field (a mirror counts 50%). Matchup win rates are *shrunk*: pulled toward 50% by ten imaginary even matches, so a 3–0 record doesn't read as 100%. Coverage is how much of the forecast field the deck has a known matchup against; decks below 90% coverage are left out.

| Archetype | Expected WR | Forecast share | Coverage | Matches |
| --- | ---: | ---: | ---: | ---: |
| Creativity | 53.0% | 0.2% | 95% | 161 |
| Phoenix | 53.0% | 6.1% | 100% | 939 |
| Broodscale Combo | 52.7% | 12.4% | 100% | 9667 |
| Azorius Control | 52.2% | 7.0% | 100% | 3823 |
| Tameshi Belcher | 52.0% | 0.9% | 100% | 812 |

Underplayed (forecast share under 3% but expected win rate over 52%): **Creativity** (53.0% on 0.2% of the field, 161 matches).

## 4. Matrix changes

77 new MTGO top-8 bracket matches this week (they count toward win rates, never toward meta share).

Matchups with at least 30 matches whose shrunk win rate moved 3 points or more once this week's matches were added: none.

## 5. Data notes

Paper: 0 usable Melee lists from 0 event(s) this week, against 0 last week (+0). MTGO: 17 event(s) fetched with 515 lists.

<!-- mtgmeta-brief {"field": {"Affinity": 0.038999, "Amulet Titan": 0.04633, "Azorius Control": 0.069622, "Blink": 0.051093, "Broodscale Combo": 0.124333, "Burn": 0.005629, "Creativity": 0.00159, "Death's Shadow": 0.002534, "Devoted Druid": 0.02256, "Dimir Midrange": 0.021605, "Domain Zoo": 0.03183, "Dredge": 0.000978, "Eldrazi Aggro": 0.004815, "Eldrazi Tron": 0.060111, "Energy": 0.100978, "Esper Midrange": 0.008077, "Fight Rigging": 0.005115, "Goyf Fling": 0.005174, "Green Tron": 0.004746, "Grinding Station": 0.024941, "Hammer": 0.003005, "Hollow One": 0.004801, "Infect": 0.000238, "Izzet Murktide": 0.005778, "Izzet Prowess": 0.082552, "Living End": 0.027094, "Merfolk": 0.004106, "Mill": 0.001373, "Mono-Red Belcher": 0.001328, "Nantuko Combo": 0.003945, "Necro": 0.009367, "Neobrand": 0.016781, "Phoenix": 0.060697, "Ponza": 0.008193, "Reanimator": 0.062262, "Rhinos": 0.000646, "Ritual Oculus": 0.005371, "Ritual Omnath": 0.004855, "Ruby Storm": 0.038307, "Samwise Combo": 0.011314, "Song of Creation": 0.000592, "Tameshi Belcher": 0.008957, "Wizards": 0.002232, "Yawgmoth": 0.005147}, "generated": "2026-11-29", "model": "blend(0.5,1,1)", "period": "2026-05-18", "target_week": "2026-11-30"} -->
