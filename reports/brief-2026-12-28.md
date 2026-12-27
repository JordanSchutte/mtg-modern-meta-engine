# Modern meta brief — week of 2026-12-28

_Generated 2026-12-27 from the gold tables. "This week" below is 2026-12-20 to 2026-12-27._

_Rules period: **2026-11-30** (`config/archetypes/modern-2026-11-30.yml`) — the matchups and positioning below count only matches from this period._

**Data behind this brief**

- Data as of: 2026-12-27 11:20 UTC (GitHub Actions run #143, id 52100111864); refreshes twice a day.
- Rules period: 2026-11-30 — the rules deciding each list's archetype.
- Paper data this period: no Melee events this period yet. **Paper dark — MTGO only.**
- MTGO data: 12 events with 343 lists this week; 70 events with 2052 lists this period.
- Matchup matrix: 0 of 127 archetype pairs have 30+ matches; decks with 90%+ coverage hold 6% of the forecast field.

**What changed since last week**

- Movers since the brief for the week of 2026-12-21 (forecast share, more than 1.5 points): Eldrazi Tron +2.1 pts (now 10.4%); Phoenix -1.9 pts (now 3.2%); Grinding Station -1.8 pts (now 2.0%); Energy -1.8 pts (now 15.1%); and 1 more in the movers section.
- 55 new MTGO top-8 bracket matches joined the matrix this week (win rates only, never meta share).

## 1. Forecast field for the weekend of 2027-01-02

Model: `blend(0.5,1,1)` — 50% paper (recent weeks weighted more, half-life 1 week(s): the age at which a week's weight has halved) + 50% recent MTGO lists (last 1 week(s)). Chosen by backtest over 6 past paper week(s): its log-loss was 3.149 against 3.186 for the paper-only baseline (`paper_last`). Log-loss measures how surprised the model was by the lists that actually showed up (lower is better; 0 would mean it called every list).

No paper event of the current rules period (from 2026-11-30) has published lists yet, so this forecast is the MTGO field alone (`mtgo_recent(1)`); paper blends back in as events publish.

| Archetype | Forecast share | Paper, last 2 wks | MTGO, last 2 wks |
| --- | ---: | ---: | ---: |
| Energy | 15.1% | 0.0% | 16.3% |
| Eldrazi Tron | 10.4% | 0.0% | 9.0% |
| Affinity | 6.4% | 0.0% | 7.2% |
| Dimir Midrange | 6.0% | 0.0% | 5.9% |
| Azorius Control | 6.0% | 0.0% | 5.0% |
| Living End | 6.0% | 0.0% | 5.4% |
| Izzet Prowess | 6.0% | 0.0% | 5.5% |
| Amulet Titan | 5.2% | 0.0% | 5.1% |
| Reanimator | 4.8% | 0.0% | 5.7% |
| Blink | 4.0% | 0.0% | 3.7% |
| Ponza | 4.0% | 0.0% | 3.0% |
| Neobrand | 3.2% | 0.0% | 2.4% |

## 2. Track record

No real weekend has been forecast and scored yet; the backtest numbers above are the only evidence.

## 3. Movers

Compared with the brief for the week of 2026-12-21, archetypes whose forecast share moved by more than 1.5 points:

| Archetype | Now | Then | Change |
| --- | ---: | ---: | ---: |
| Eldrazi Tron | 10.4% | 8.3% | +2.1 pts |
| Phoenix | 3.2% | 5.1% | -1.9 pts |
| Grinding Station | 2.0% | 3.8% | -1.8 pts |
| Energy | 15.1% | 16.9% | -1.8 pts |
| Azorius Control | 6.0% | 4.4% | +1.5 pts |

## 4. Best-positioned decks

Expected win rate = the deck's matchup win rates weighted by the forecast field (a mirror counts 50%). Matchup win rates are *shrunk*: pulled toward 50% by ten imaginary even matches, so a 3–0 record doesn't read as 100%. Coverage is how much of the forecast field the deck has a known matchup against; decks below 90% coverage are left out. Favored up to ~X% of the field: the share at which the deck's expected win rate falls to 50% if every extra player on it is matched by one switching to a deck that beats it.

| Archetype | Expected WR | Favored up to | Forecast share | Coverage | Matches |
| --- | ---: | ---: | ---: | ---: | ---: |
| Azorius Control | 46.5% | ~0% | 6.0% | 90% | 52 |

No underplayed deck (forecast share under 3% with expected win rate over 52%).

## 5. Matrix changes

55 new MTGO top-8 bracket matches this week (they count toward win rates, never toward meta share).

Matchups with at least 30 matches whose shrunk win rate moved 3 points or more once this week's matches were added: none.

## 6. Data notes

Paper: 0 usable Melee lists from 0 event(s) this week, against 0 last week (+0). MTGO: 12 event(s) fetched with 343 lists.

Most recent Melee event with ≥ 150 classified lists (the forecast's bar for a paper week it can score): 2026-10-17 (MTG SEA Championship Final 2026-27 Round 1), 71 days ago.

<!-- mtgmeta-brief {"field": {"Affinity": 0.063745, "Amulet Titan": 0.051793, "Azorius Control": 0.059761, "Blink": 0.039841, "Creativity": 0.003984, "Death's Shadow": 0.007968, "Devoted Druid": 0.003984, "Dimir Midrange": 0.059761, "Domain Zoo": 0.003984, "Eldrazi Tron": 0.103586, "Energy": 0.151394, "Esper Midrange": 0.015936, "Green Tron": 0.007968, "Grinding Station": 0.01992, "Hammer": 0.003984, "Hollow One": 0.011952, "Izzet Murktide": 0.003984, "Izzet Prowess": 0.059761, "Living End": 0.059761, "Mill": 0.003984, "Nantuko Combo": 0.003984, "Necro": 0.031873, "Neobrand": 0.031873, "Phoenix": 0.031873, "Ponza": 0.039841, "Reanimator": 0.047809, "Ritual Omnath": 0.007968, "Ruby Storm": 0.031873, "Samwise Combo": 0.007968, "Tameshi Belcher": 0.011952, "Wizards": 0.003984, "Yawgmoth": 0.011952}, "generated": "2026-12-27", "model": "blend(0.5,1,1)", "period": "2026-11-30", "target_week": "2026-12-28"} -->
