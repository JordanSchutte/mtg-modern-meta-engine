# Modern meta brief — week of 2026-12-21

_Generated 2026-12-20 from the gold tables. "This week" below is 2026-12-13 to 2026-12-20._

_Rules period: **2026-11-30** (`config/archetypes/modern-2026-11-30.yml`) — the matchups and positioning below count only matches from this period._

## 1. Forecast field for the weekend of 2026-12-26

Model: `blend(0.5,1,1)` — 50% paper (recent weeks weighted more, half-life 1 week(s): the age at which a week's weight has halved) + 50% recent MTGO lists (last 1 week(s)). Chosen by backtest over 6 past paper week(s): its log-loss was 3.149 against 3.186 for the paper-only baseline (`paper_last`). Log-loss measures how surprised the model was by the lists that actually showed up (lower is better; 0 would mean it called every list).

No paper event of the current rules period (from 2026-11-30) has published lists yet, so this forecast is the MTGO field alone (`mtgo_recent(1)`); paper blends back in as events publish.

| Archetype | Forecast share | Paper, last 2 wks | MTGO, last 2 wks |
| --- | ---: | ---: | ---: |
| Energy | 15.3% | 0.0% | 15.8% |
| Eldrazi Tron | 8.9% | 0.0% | 9.3% |
| Phoenix | 6.7% | 0.0% | 6.9% |
| Dimir Midrange | 6.7% | 0.0% | 6.6% |
| Affinity | 6.7% | 0.0% | 7.1% |
| Reanimator | 6.1% | 0.0% | 5.5% |
| Azorius Control | 5.7% | 0.0% | 5.7% |
| Ruby Storm | 5.4% | 0.0% | 5.0% |
| Izzet Prowess | 5.4% | 0.0% | 5.2% |
| Blink | 5.1% | 0.0% | 4.2% |
| Amulet Titan | 4.8% | 0.0% | 4.6% |
| Living End | 3.8% | 0.0% | 3.8% |

## 2. Track record

No real weekend has been forecast and scored yet; the backtest numbers above are the only evidence.

## 3. Movers

Compared with the brief for the week of 2026-12-14, archetypes whose forecast share moved by more than 1.5 points:

| Archetype | Now | Then | Change |
| --- | ---: | ---: | ---: |
| Grinding Station | 3.5% | 0.9% | +2.6 pts |
| Esper Midrange | 0.0% | 2.6% | -2.6 pts |
| Ritual Omnath | 0.0% | 1.7% | -1.7 pts |
| Neobrand | 2.9% | 1.2% | +1.7 pts |

## 4. Best-positioned decks

Expected win rate = the deck's matchup win rates weighted by the forecast field (a mirror counts 50%). Matchup win rates are *shrunk*: pulled toward 50% by ten imaginary even matches, so a 3–0 record doesn't read as 100%. Coverage is how much of the forecast field the deck has a known matchup against; decks below 90% coverage are left out. Favored up to ~X% of the field: the share at which the deck's expected win rate falls to 50% if every extra player on it is matched by one switching to a deck that beats it.

No deck reaches 90% coverage.

No underplayed deck (forecast share under 3% with expected win rate over 52%).

## 5. Matrix changes

63 new MTGO top-8 bracket matches this week (they count toward win rates, never toward meta share).

Matchups with at least 30 matches whose shrunk win rate moved 3 points or more once this week's matches were added: none.

## 6. Data notes

Paper: 0 usable Melee lists from 0 event(s) this week, against 0 last week (+0). MTGO: 14 event(s) fetched with 410 lists.

Most recent Melee event with ≥ 150 classified lists (the forecast's bar for a paper week it can score): 2026-10-17 (MTG SEA Championship Final 2026-27 Round 1), 64 days ago.

<!-- mtgmeta-brief {"field": {"Affinity": 0.066879, "Amulet Titan": 0.047771, "Azorius Control": 0.057325, "Blink": 0.050955, "Burn": 0.006369, "Creativity": 0.006369, "Death's Shadow": 0.003185, "Devoted Druid": 0.003185, "Dimir Midrange": 0.066879, "Domain Zoo": 0.015924, "Eldrazi Tron": 0.089172, "Energy": 0.152866, "Goyf Fling": 0.006369, "Grinding Station": 0.035032, "Hammer": 0.006369, "Hollow One": 0.006369, "Izzet Prowess": 0.05414, "Living End": 0.038217, "Nantuko Combo": 0.003185, "Necro": 0.022293, "Neobrand": 0.028662, "Phoenix": 0.066879, "Ponza": 0.028662, "Reanimator": 0.06051, "Ritual Oculus": 0.006369, "Ruby Storm": 0.05414, "Samwise Combo": 0.006369, "Tameshi Belcher": 0.003185, "Wizards": 0.003185, "Yawgmoth": 0.003185}, "generated": "2026-12-20", "model": "blend(0.5,1,1)", "period": "2026-11-30", "target_week": "2026-12-21"} -->
