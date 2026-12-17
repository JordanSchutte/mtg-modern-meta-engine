# Modern meta brief — week of 2026-12-14

_Generated 2026-12-17 from the gold tables. "This week" below is 2026-12-10 to 2026-12-17._

_Rules period: **2026-05-18** (`config/archetypes/modern-2026-05-18.yml`) — the matchups and positioning below count only matches from this period._

## 1. Forecast field for the weekend of 2026-12-19

Model: `blend(0.5,1,1)` — 50% paper (recent weeks weighted more, half-life 1 week(s)) + 50% recent MTGO lists (last 1 week(s)). Chosen by backtest over 6 past paper week(s): its log-loss was 3.149 against 3.186 for the paper-only baseline (`paper_last`). Log-loss measures how surprised the model was by the lists that actually showed up (lower is better; 0 would mean it called every list).

| Archetype | Forecast share | Paper, last 2 wks | MTGO, last 2 wks |
| --- | ---: | ---: | ---: |
| Energy | 11.5% | 0.0% | 14.8% |
| Broodscale Combo | 8.3% | 0.0% | 1.0% |
| Izzet Prowess | 7.7% | 0.0% | 5.5% |
| Azorius Control | 6.6% | 0.0% | 6.0% |
| Eldrazi Tron | 6.5% | 0.0% | 8.0% |
| Affinity | 6.2% | 0.0% | 7.4% |
| Blink | 5.6% | 0.0% | 4.4% |
| Reanimator | 5.1% | 0.0% | 6.1% |
| Phoenix | 4.8% | 0.0% | 7.1% |
| Dimir Midrange | 4.3% | 0.0% | 5.5% |
| Amulet Titan | 3.9% | 0.0% | 5.6% |
| Ruby Storm | 3.8% | 0.0% | 4.8% |

## 2. Track record

No real weekend has been forecast and scored yet; the backtest numbers above are the only evidence.

## 3. Movers

Compared with the brief for the week of 2026-12-07, archetypes whose forecast share moved by more than 1.5 points: none.

## 4. Best-positioned decks

Expected win rate = the deck's matchup win rates weighted by the forecast field (a mirror counts 50%). Matchup win rates are *shrunk*: pulled toward 50% by ten imaginary even matches, so a 3–0 record doesn't read as 100%. Coverage is how much of the forecast field the deck has a known matchup against; decks below 90% coverage are left out.

| Archetype | Expected WR | Forecast share | Coverage | Matches |
| --- | ---: | ---: | ---: | ---: |
| Broodscale Combo | 53.6% | 8.3% | 100% | 9677 |
| Tameshi Belcher | 52.7% | 1.0% | 99% | 816 |
| Phoenix | 52.5% | 4.8% | 100% | 965 |
| Creativity | 52.4% | 0.4% | 94% | 162 |
| Affinity | 52.2% | 6.2% | 100% | 4437 |

Underplayed (forecast share under 3% but expected win rate over 52%): **Tameshi Belcher** (52.7% on 1.0% of the field, 816 matches); **Creativity** (52.4% on 0.4% of the field, 162 matches).

## 5. Matrix changes

84 new MTGO top-8 bracket matches this week (they count toward win rates, never toward meta share).

Matchups with at least 30 matches whose shrunk win rate moved 3 points or more once this week's matches were added: none.

## 6. Data notes

Paper: 0 usable Melee lists from 0 event(s) this week, against 0 last week (+0). MTGO: 18 event(s) fetched with 532 lists.

<!-- mtgmeta-brief {"field": {"Affinity": 0.062331, "Amulet Titan": 0.039072, "Azorius Control": 0.065904, "Blink": 0.056414, "Broodscale Combo": 0.082571, "Burn": 0.001934, "Creativity": 0.004163, "Death's Shadow": 0.003018, "Devoted Druid": 0.019349, "Dimir Midrange": 0.043111, "Domain Zoo": 0.033765, "Dredge": 0.000978, "Eldrazi Aggro": 0.007124, "Eldrazi Tron": 0.065299, "Energy": 0.115093, "Esper Midrange": 0.018479, "Fight Rigging": 0.007687, "Goyf Fling": 0.009572, "Green Tron": 0.00523, "Grinding Station": 0.009525, "Hammer": 0.001773, "Hollow One": 0.003195, "Infect": 0.000238, "Izzet Murktide": 0.003315, "Izzet Prowess": 0.077493, "Living End": 0.027489, "Merfolk": 0.003358, "Mill": 0.003088, "Mono-Red Belcher": 0.001328, "Nantuko Combo": 0.001966, "Necro": 0.013501, "Neobrand": 0.012932, "Phoenix": 0.04783, "Ponza": 0.016396, "Reanimator": 0.051045, "Rhinos": 0.001504, "Ritual Oculus": 0.004624, "Ritual Omnath": 0.0122, "Ruby Storm": 0.03769, "Samwise Combo": 0.006981, "Song of Creation": 0.000592, "Tameshi Belcher": 0.00955, "Wizards": 0.003947, "Yawgmoth": 0.007346}, "generated": "2026-12-17", "model": "blend(0.5,1,1)", "period": "2026-05-18", "target_week": "2026-12-14"} -->
