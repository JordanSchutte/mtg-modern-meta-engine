# Modern meta brief — week of 2026-12-07

_Generated 2026-12-06 from the gold tables. "This week" below is 2026-11-29 to 2026-12-06._

_Rules period: **2026-05-18** (`config/archetypes/modern-2026-05-18.yml`) — the matchups and positioning below count only matches from this period._

## 1. Forecast field for the weekend of 2026-12-12

Model: `blend(0.5,1,1)` — 50% paper (recent weeks weighted more, half-life 1 week(s)) + 50% recent MTGO lists (last 1 week(s)). Chosen by backtest over 6 past paper week(s): its log-loss was 3.149 against 3.186 for the paper-only baseline (`paper_last`). Log-loss measures how surprised the model was by the lists that actually showed up (lower is better; 0 would mean it called every list).

| Archetype | Forecast share | Paper, last 2 wks | MTGO, last 2 wks |
| --- | ---: | ---: | ---: |
| Energy | 10.2% | 0.0% | 13.0% |
| Broodscale Combo | 8.5% | 0.0% | 5.6% |
| Izzet Prowess | 7.4% | 0.0% | 5.1% |
| Reanimator | 7.2% | 0.0% | 8.2% |
| Azorius Control | 6.9% | 0.0% | 6.0% |
| Affinity | 6.3% | 0.0% | 5.4% |
| Eldrazi Tron | 6.3% | 0.0% | 7.9% |
| Blink | 6.2% | 0.0% | 3.7% |
| Phoenix | 5.3% | 0.0% | 8.8% |
| Amulet Titan | 4.7% | 0.0% | 6.4% |
| Domain Zoo | 3.4% | 0.0% | 1.1% |
| Ruby Storm | 3.3% | 0.0% | 5.2% |

## 2. Movers

Compared with the brief for the week of 2026-11-30, archetypes whose forecast share moved by more than 1.5 points:

| Archetype | Now | Then | Change |
| --- | ---: | ---: | ---: |
| Broodscale Combo | 8.5% | 12.2% | -3.7 pts |
| Affinity | 6.3% | 4.7% | +1.6 pts |

## 3. Best-positioned decks

Expected win rate = the deck's matchup win rates weighted by the forecast field (a mirror counts 50%). Matchup win rates are *shrunk*: pulled toward 50% by ten imaginary even matches, so a 3–0 record doesn't read as 100%. Coverage is how much of the forecast field the deck has a known matchup against; decks below 90% coverage are left out.

| Archetype | Expected WR | Forecast share | Coverage | Matches |
| --- | ---: | ---: | ---: | ---: |
| Broodscale Combo | 53.3% | 8.5% | 100% | 9673 |
| Creativity | 52.9% | 0.3% | 96% | 161 |
| Phoenix | 52.8% | 5.3% | 100% | 946 |
| Tameshi Belcher | 52.7% | 0.7% | 100% | 812 |
| Azorius Control | 52.5% | 6.9% | 100% | 3834 |

Underplayed (forecast share under 3% but expected win rate over 52%): **Creativity** (52.9% on 0.3% of the field, 161 matches); **Tameshi Belcher** (52.7% on 0.7% of the field, 812 matches).

## 4. Matrix changes

42 new MTGO top-8 bracket matches this week (they count toward win rates, never toward meta share).

Matchups with at least 30 matches whose shrunk win rate moved 3 points or more once this week's matches were added: none.

## 5. Data notes

Paper: 0 usable Melee lists from 0 event(s) this week, against 0 last week (+0). MTGO: 14 event(s) fetched with 410 lists.

<!-- mtgmeta-brief {"field": {"Affinity": 0.06299, "Amulet Titan": 0.046803, "Azorius Control": 0.069134, "Blink": 0.06157, "Broodscale Combo": 0.084502, "Burn": 0.003436, "Creativity": 0.003092, "Death's Shadow": 0.001302, "Devoted Druid": 0.02364, "Dimir Midrange": 0.033044, "Domain Zoo": 0.034412, "Dredge": 0.000978, "Eldrazi Aggro": 0.002622, "Eldrazi Tron": 0.062745, "Energy": 0.102043, "Esper Midrange": 0.014623, "Fight Rigging": 0.008118, "Goyf Fling": 0.007215, "Green Tron": 0.005016, "Grinding Station": 0.017249, "Hammer": 0.001773, "Hollow One": 0.003839, "Infect": 0.000238, "Izzet Murktide": 0.003315, "Izzet Prowess": 0.074287, "Living End": 0.020633, "Merfolk": 0.001643, "Mill": 0.001373, "Mono-Red Belcher": 0.002829, "Nantuko Combo": 0.001752, "Necro": 0.006212, "Neobrand": 0.021943, "Phoenix": 0.053208, "Ponza": 0.021977, "Reanimator": 0.071863, "Rhinos": 0.000646, "Ritual Oculus": 0.005911, "Ritual Omnath": 0.003624, "Ruby Storm": 0.033196, "Samwise Combo": 0.007198, "Song of Creation": 0.000592, "Tameshi Belcher": 0.006764, "Wizards": 0.006736, "Yawgmoth": 0.003915}, "generated": "2026-12-06", "model": "blend(0.5,1,1)", "period": "2026-05-18", "target_week": "2026-12-07"} -->
