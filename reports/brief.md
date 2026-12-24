# Modern meta brief — week of 2026-12-21

_Generated 2026-12-24 from the gold tables. "This week" below is 2026-12-17 to 2026-12-24._

_Rules period: **2026-11-30** (`config/archetypes/modern-2026-11-30.yml`) — the matchups and positioning below count only matches from this period._

**Data behind this brief**

- Data as of: 2026-12-24 11:48 UTC (GitHub Actions run #137, id 51577330793); refreshes twice a day.
- Rules period: 2026-11-30 — the rules deciding each list's archetype.
- Paper data this period: no Melee events this period yet. **Paper dark — MTGO only.**
- MTGO data: 15 events with 422 lists this week; 66 events with 1933 lists this period.
- Matchup matrix: 0 of 125 archetype pairs have 30+ matches; decks with 90%+ coverage hold 0% of the forecast field.

**What changed since last week**

- Movers since the brief for the week of 2026-12-14 (forecast share, more than 1.5 points): Grinding Station +3.0 pts (now 3.8%); Esper Midrange -2.4 pts (now 0.2%); Phoenix -1.9 pts (now 5.1%); Ritual Omnath -1.5 pts (now 0.2%).
- 63 new MTGO top-8 bracket matches joined the matrix this week (win rates only, never meta share).

## 1. Forecast field for the weekend of 2026-12-26

Model: `blend(0.5,1,1)` — 50% paper (recent weeks weighted more, half-life 1 week(s): the age at which a week's weight has halved) + 50% recent MTGO lists (last 1 week(s)). Chosen by backtest over 6 past paper week(s): its log-loss was 3.149 against 3.186 for the paper-only baseline (`paper_last`). Log-loss measures how surprised the model was by the lists that actually showed up (lower is better; 0 would mean it called every list).

No paper event of the current rules period (from 2026-11-30) has published lists yet, so this forecast is the MTGO field alone (`mtgo_recent(1)`); paper blends back in as events publish.

| Archetype | Forecast share | Paper, last 2 wks | MTGO, last 2 wks |
| --- | ---: | ---: | ---: |
| Energy | 16.9% | 0.0% | 16.5% |
| Eldrazi Tron | 8.3% | 0.0% | 8.9% |
| Affinity | 7.6% | 0.0% | 7.5% |
| Reanimator | 6.1% | 0.0% | 5.6% |
| Dimir Midrange | 5.9% | 0.0% | 6.3% |
| Izzet Prowess | 5.3% | 0.0% | 5.2% |
| Phoenix | 5.1% | 0.0% | 6.2% |
| Living End | 5.1% | 0.0% | 4.4% |
| Amulet Titan | 5.1% | 0.0% | 4.7% |
| Ruby Storm | 4.7% | 0.0% | 4.7% |
| Azorius Control | 4.4% | 0.0% | 5.1% |
| Grinding Station | 3.8% | 0.0% | 2.2% |

## 2. Track record

No real weekend has been forecast and scored yet; the backtest numbers above are the only evidence.

## 3. Movers

Compared with the brief for the week of 2026-12-14, archetypes whose forecast share moved by more than 1.5 points:

| Archetype | Now | Then | Change |
| --- | ---: | ---: | ---: |
| Grinding Station | 3.8% | 0.9% | +3.0 pts |
| Esper Midrange | 0.2% | 2.6% | -2.4 pts |
| Phoenix | 5.1% | 7.0% | -1.9 pts |
| Ritual Omnath | 0.2% | 1.7% | -1.5 pts |

## 4. Best-positioned decks

Expected win rate = the deck's matchup win rates weighted by the forecast field (a mirror counts 50%). Matchup win rates are *shrunk*: pulled toward 50% by ten imaginary even matches, so a 3–0 record doesn't read as 100%. Coverage is how much of the forecast field the deck has a known matchup against; decks below 90% coverage are left out. Favored up to ~X% of the field: the share at which the deck's expected win rate falls to 50% if every extra player on it is matched by one switching to a deck that beats it.

No deck reaches 90% coverage.

No underplayed deck (forecast share under 3% with expected win rate over 52%).

## 5. Matrix changes

63 new MTGO top-8 bracket matches this week (they count toward win rates, never toward meta share).

Matchups with at least 30 matches whose shrunk win rate moved 3 points or more once this week's matches were added: none.

## 6. Data notes

Paper: 0 usable Melee lists from 0 event(s) this week, against 0 last week (+0). MTGO: 15 event(s) fetched with 422 lists.

Most recent Melee event with ≥ 150 classified lists (the forecast's bar for a paper week it can score): 2026-10-17 (MTG SEA Championship Final 2026-27 Round 1), 68 days ago.

<!-- mtgmeta-brief {"field": {"Affinity": 0.076271, "Amulet Titan": 0.050847, "Azorius Control": 0.044492, "Blink": 0.036017, "Burn": 0.004237, "Creativity": 0.006356, "Death's Shadow": 0.002119, "Devoted Druid": 0.004237, "Dimir Midrange": 0.059322, "Domain Zoo": 0.014831, "Eldrazi Aggro": 0.006356, "Eldrazi Tron": 0.082627, "Energy": 0.169492, "Esper Midrange": 0.002119, "Goyf Fling": 0.008475, "Grinding Station": 0.038136, "Hammer": 0.004237, "Hollow One": 0.008475, "Izzet Prowess": 0.052966, "Living End": 0.050847, "Nantuko Combo": 0.002119, "Necro": 0.021186, "Neobrand": 0.019068, "Phoenix": 0.050847, "Ponza": 0.025424, "Reanimator": 0.061441, "Ritual Oculus": 0.008475, "Ritual Omnath": 0.002119, "Ruby Storm": 0.04661, "Samwise Combo": 0.016949, "Tameshi Belcher": 0.012712, "Wizards": 0.002119, "Yawgmoth": 0.008475}, "generated": "2026-12-24", "model": "blend(0.5,1,1)", "period": "2026-11-30", "target_week": "2026-12-21"} -->
