# Modern meta brief — week of 2026-12-21

_Generated 2026-12-20 from the gold tables. "This week" below is 2026-12-13 to 2026-12-20._

_Rules period: **2026-11-30** (`config/archetypes/modern-2026-11-30.yml`) — the matchups and positioning below count only matches from this period._

**Data behind this brief**

- Data as of: 2026-12-20 19:02 UTC (GitHub Actions run #129, id 50665632041); refreshes twice a day.
- Rules period: 2026-11-30 — the rules deciding each list's archetype.
- Paper data this period: no Melee events this period yet. **Paper dark — MTGO only.**
- MTGO data: 17 events with 496 lists this week; 58 events with 1709 lists this period.
- Matchup matrix: 0 of 121 archetype pairs have 30+ matches; decks with 90%+ coverage hold 0% of the forecast field.

**What changed since last week**

- Movers since the brief for the week of 2026-12-14 (forecast share, more than 1.5 points): Grinding Station +2.9 pts (now 3.8%); Esper Midrange -2.6 pts (now 0.0%); Ritual Omnath -1.7 pts (now 0.0%).
- 77 new MTGO top-8 bracket matches joined the matrix this week (win rates only, never meta share).

## 1. Forecast field for the weekend of 2026-12-26

Model: `blend(0.5,1,1)` — 50% paper (recent weeks weighted more, half-life 1 week(s): the age at which a week's weight has halved) + 50% recent MTGO lists (last 1 week(s)). Chosen by backtest over 6 past paper week(s): its log-loss was 3.149 against 3.186 for the paper-only baseline (`paper_last`). Log-loss measures how surprised the model was by the lists that actually showed up (lower is better; 0 would mean it called every list).

No paper event of the current rules period (from 2026-11-30) has published lists yet, so this forecast is the MTGO field alone (`mtgo_recent(1)`); paper blends back in as events publish.

| Archetype | Forecast share | Paper, last 2 wks | MTGO, last 2 wks |
| --- | ---: | ---: | ---: |
| Energy | 15.4% | 0.0% | 15.8% |
| Eldrazi Tron | 8.1% | 0.0% | 8.9% |
| Affinity | 7.8% | 0.0% | 7.6% |
| Reanimator | 6.3% | 0.0% | 5.6% |
| Dimir Midrange | 6.1% | 0.0% | 6.3% |
| Phoenix | 5.6% | 0.0% | 6.4% |
| Ruby Storm | 5.3% | 0.0% | 5.0% |
| Amulet Titan | 5.3% | 0.0% | 4.8% |
| Izzet Prowess | 4.8% | 0.0% | 5.0% |
| Azorius Control | 4.8% | 0.0% | 5.3% |
| Living End | 4.6% | 0.0% | 4.1% |
| Blink | 4.3% | 0.0% | 4.0% |

## 2. Track record

No real weekend has been forecast and scored yet; the backtest numbers above are the only evidence.

## 3. Movers

Compared with the brief for the week of 2026-12-14, archetypes whose forecast share moved by more than 1.5 points:

| Archetype | Now | Then | Change |
| --- | ---: | ---: | ---: |
| Grinding Station | 3.8% | 0.9% | +2.9 pts |
| Esper Midrange | 0.0% | 2.6% | -2.6 pts |
| Ritual Omnath | 0.0% | 1.7% | -1.7 pts |

## 4. Best-positioned decks

Expected win rate = the deck's matchup win rates weighted by the forecast field (a mirror counts 50%). Matchup win rates are *shrunk*: pulled toward 50% by ten imaginary even matches, so a 3–0 record doesn't read as 100%. Coverage is how much of the forecast field the deck has a known matchup against; decks below 90% coverage are left out. Favored up to ~X% of the field: the share at which the deck's expected win rate falls to 50% if every extra player on it is matched by one switching to a deck that beats it.

No deck reaches 90% coverage.

No underplayed deck (forecast share under 3% with expected win rate over 52%).

## 5. Matrix changes

77 new MTGO top-8 bracket matches this week (they count toward win rates, never toward meta share).

Matchups with at least 30 matches whose shrunk win rate moved 3 points or more once this week's matches were added: none.

## 6. Data notes

Paper: 0 usable Melee lists from 0 event(s) this week, against 0 last week (+0). MTGO: 17 event(s) fetched with 496 lists.

Most recent Melee event with ≥ 150 classified lists (the forecast's bar for a paper week it can score): 2026-10-17 (MTG SEA Championship Final 2026-27 Round 1), 64 days ago.

<!-- mtgmeta-brief {"field": {"Affinity": 0.078481, "Amulet Titan": 0.053165, "Azorius Control": 0.048101, "Blink": 0.043038, "Burn": 0.005063, "Creativity": 0.007595, "Death's Shadow": 0.002532, "Devoted Druid": 0.005063, "Dimir Midrange": 0.060759, "Domain Zoo": 0.01519, "Eldrazi Aggro": 0.007595, "Eldrazi Tron": 0.081013, "Energy": 0.15443, "Goyf Fling": 0.005063, "Grinding Station": 0.037975, "Hammer": 0.005063, "Hollow One": 0.007595, "Izzet Prowess": 0.048101, "Living End": 0.04557, "Nantuko Combo": 0.002532, "Necro": 0.020253, "Neobrand": 0.022785, "Phoenix": 0.055696, "Ponza": 0.027848, "Reanimator": 0.063291, "Ritual Oculus": 0.010127, "Ruby Storm": 0.053165, "Samwise Combo": 0.012658, "Tameshi Belcher": 0.010127, "Wizards": 0.002532, "Yawgmoth": 0.007595}, "generated": "2026-12-20", "model": "blend(0.5,1,1)", "period": "2026-11-30", "target_week": "2026-12-21"} -->
