# Modern meta brief — week of 2026-12-28

_Generated 2026-12-29 from the gold tables. "This week" below is 2026-12-22 to 2026-12-29._

_Rules period: **2026-11-30** (`config/archetypes/modern-2026-11-30.yml`) — the matchups and positioning below count only matches from this period._

**Data behind this brief**

- Data as of: 2026-12-29 12:58 UTC (GitHub Actions run #147, id 52523562318); refreshes twice a day.
- Rules period: 2026-11-30 — the rules deciding each list's archetype.
- Paper data this period: no Melee events this period yet. **Paper dark — MTGO only.**
- MTGO data: 10 events with 299 lists this week; 74 events with 2180 lists this period.
- Matchup matrix: 0 of 135 archetype pairs have 30+ matches; decks with 90%+ coverage hold 13% of the forecast field.

**What changed since last week**

- Movers since the brief for the week of 2026-12-21 (forecast share, more than 1.5 points): Energy -3.9 pts (now 13.1%); Eldrazi Tron +3.5 pts (now 11.7%); Azorius Control +2.5 pts (now 6.9%); Ruby Storm -2.3 pts (now 2.4%); and 3 more in the movers section.
- 55 new MTGO top-8 bracket matches joined the matrix this week (win rates only, never meta share).

## 1. Forecast field for the weekend of 2027-01-02

Model: `blend(0.5,1,1)` — 50% paper (recent weeks weighted more, half-life 1 week(s): the age at which a week's weight has halved) + 50% recent MTGO lists (last 1 week(s)). Chosen by backtest over 6 past paper week(s): its log-loss was 3.149 against 3.186 for the paper-only baseline (`paper_last`). Log-loss measures how surprised the model was by the lists that actually showed up (lower is better; 0 would mean it called every list).

No paper event of the current rules period (from 2026-11-30) has published lists yet, so this forecast is the MTGO field alone (`mtgo_recent(1)`); paper blends back in as events publish.

| Archetype | Forecast share | Paper, last 2 wks | MTGO, last 2 wks |
| --- | ---: | ---: | ---: |
| Energy | 13.1% | 0.0% | 15.2% |
| Eldrazi Tron | 11.7% | 0.0% | 9.8% |
| Reanimator | 7.5% | 0.0% | 6.7% |
| Dimir Midrange | 7.2% | 0.0% | 6.5% |
| Azorius Control | 6.9% | 0.0% | 5.5% |
| Izzet Prowess | 6.9% | 0.0% | 6.0% |
| Affinity | 6.1% | 0.0% | 7.0% |
| Amulet Titan | 5.6% | 0.0% | 5.3% |
| Living End | 4.8% | 0.0% | 5.0% |
| Blink | 3.5% | 0.0% | 3.5% |
| Phoenix | 3.5% | 0.0% | 4.4% |
| Ponza | 2.9% | 0.0% | 2.7% |

## 2. Track record

No real weekend has been forecast and scored yet; the backtest numbers above are the only evidence.

## 3. Movers

Compared with the brief for the week of 2026-12-21, archetypes whose forecast share moved by more than 1.5 points:

| Archetype | Now | Then | Change |
| --- | ---: | ---: | ---: |
| Energy | 13.1% | 16.9% | -3.9 pts |
| Eldrazi Tron | 11.7% | 8.3% | +3.5 pts |
| Azorius Control | 6.9% | 4.4% | +2.5 pts |
| Ruby Storm | 2.4% | 4.7% | -2.3 pts |
| Grinding Station | 1.6% | 3.8% | -2.2 pts |
| Izzet Prowess | 6.9% | 5.3% | +1.6 pts |
| Phoenix | 3.5% | 5.1% | -1.6 pts |

## 4. Best-positioned decks

Expected win rate = the deck's matchup win rates weighted by the forecast field (a mirror counts 50%). Matchup win rates are *shrunk*: pulled toward 50% by ten imaginary even matches, so a 3–0 record doesn't read as 100%. Coverage is how much of the forecast field the deck has a known matchup against; decks below 90% coverage are left out. Favored up to ~X% of the field: the share at which the deck's expected win rate falls to 50% if every extra player on it is matched by one switching to a deck that beats it.

| Archetype | Expected WR | Favored up to | Forecast share | Coverage | Matches |
| --- | ---: | ---: | ---: | ---: | ---: |
| Affinity | 53.0% | ~25% | 6.1% | 91% | 53 |
| Azorius Control | 46.2% | ~0% | 6.9% | 93% | 55 |

No underplayed deck (forecast share under 3% with expected win rate over 52%).

## 5. Matrix changes

55 new MTGO top-8 bracket matches this week (they count toward win rates, never toward meta share).

Matchups with at least 30 matches whose shrunk win rate moved 3 points or more once this week's matches were added: none.

## 6. Data notes

Paper: 0 usable Melee lists from 0 event(s) this week, against 0 last week (+0). MTGO: 10 event(s) fetched with 299 lists.

Most recent Melee event with ≥ 150 classified lists (the forecast's bar for a paper week it can score): 2026-10-17 (MTG SEA Championship Final 2026-27 Round 1), 73 days ago.

<!-- mtgmeta-brief {"field": {"Affinity": 0.061333, "Amulet Titan": 0.056, "Azorius Control": 0.069333, "Blink": 0.034667, "Burn": 0.005333, "Creativity": 0.002667, "Death's Shadow": 0.010667, "Devoted Druid": 0.002667, "Dimir Midrange": 0.072, "Domain Zoo": 0.005333, "Eldrazi Tron": 0.117333, "Energy": 0.130667, "Esper Midrange": 0.010667, "Goyf Fling": 0.002667, "Green Tron": 0.008, "Grinding Station": 0.016, "Hammer": 0.002667, "Hollow One": 0.008, "Izzet Murktide": 0.002667, "Izzet Prowess": 0.069333, "Living End": 0.048, "Mill": 0.002667, "Nantuko Combo": 0.002667, "Necro": 0.024, "Neobrand": 0.024, "Phoenix": 0.034667, "Ponza": 0.029333, "Reanimator": 0.074667, "Ritual Omnath": 0.005333, "Ruby Storm": 0.024, "Samwise Combo": 0.013333, "Tameshi Belcher": 0.018667, "Wizards": 0.002667, "Yawgmoth": 0.008}, "generated": "2026-12-29", "model": "blend(0.5,1,1)", "period": "2026-11-30", "target_week": "2026-12-28"} -->
