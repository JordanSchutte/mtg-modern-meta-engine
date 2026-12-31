# Architecture and design decisions

## Principles

- **Each source does only the job it's reliable at.** Full-field paper events (every decklist and every Swiss pairing published) build the matchup matrix. MTGO only shows the top 32 lists and the top 8 bracket, so it drives the meta forecast and contributes its top-8 bracket matches to the matrix (tagged `source = 'mtgo'`, never counted toward meta share).
- **Nothing is deleted.** Bronze is append-only and versioned. Rows that can't be used for the matrix (an unknown opponent deck, a bye) stay in silver with flags.
- **Fail loudly.** Every source parser is covered by contract tests on fixtures trimmed from real pages; a page-shape change fails CI (and the watcher's build step) instead of writing bad rows. The one expected failure is handled as data, not as an error: an MTGO event page served before its lists land is logged in `attempts.json` and retried on later runs, and recorded as `empty` after six tries or once the event is a week old — reversibly, since bronze keeps every attempt.
- **Near-zero cost.** GitHub Actions free minutes are the compute, one Cloudflare R2 bucket is the storage, and there are no servers: silver and gold are rebuilt from bronze on the runner every run and pushed back as Parquet.

## How it runs

Everything is scheduled GitHub Actions; there is no orchestrator, queue or server, and dev sessions never write to R2. The workflow files under `.github/workflows/` are the authoritative description of each run, including the step order and the cron times; this section only says how they fit together.

- **`melee-watcher.yml`** — twice a day (around midnight and noon US Eastern). Pulls `bronze/` from R2 to the runner (`rclone sync`; the runner is disposable), discovers recently created Modern events, scans upcoming events onto the watchlist, fetches new and settled events plus a cheap 14-day refresh of recent ones, and pushes bronze back (`rclone copy`, never deleting in R2). It then rebuilds **silver and gold from scratch** for both sources — build silver, refresh the Scryfall card table, classify, coverage flags, imputations, matrix, forecast, forecast scoring, brief — and pushes `silver/` and `gold/` to R2. The earlier briefs and the dated forecast history are pulled from R2 first: movers in the brief diff against the previous brief, and scoring reads the forecasts made before each weekend.
- **`mtgo-watcher.yml`** — daily, US morning, bronze only: reads the month index pages, fetches every Modern event not yet in `bronze/mtgo`, pushes it back. The Melee watcher's noon run builds silver and gold over it.
- **`propose-rules.yml`** — weekly, Wednesday morning US Eastern: pulls silver from R2, re-mines the last 30 days and opens or refreshes one pull request of mechanical archetype-rule proposals on `archetype-proposals` (see Archetypes). Nothing changes until a person merges.
- **`ci.yml`** — lint and the offline contract/unit tests on every push to `main` and every pull request. `main` is protected by it.
- `melee-probe.yml`, `melee-discovery-probe.yml`, `mtgo-probe.yml` and `mine-archetypes.yml` are manual (`workflow_dispatch`): the probes fetch one event, run discovery once (no R2; `data/discovery/` is uploaded, failures included) or fetch one month to prove a path before scheduling it, and the mining job writes a draft rules file to the `archetype-draft` branch for bootstrapping a new period.

**Repair.** The sources are the fragile part (Melee changed its search protocol on 2026-11-30 and its `search` signature on 2026-12-22; #45, #80). Since Dec 29 2026 a scheduled repair session runs every six hours: it reads the last two watcher runs, and when both failed at the same source step it follows the *Repair* procedure in CLAUDE.md — diagnose from the failure capture, reproduce with the manual probes, fix behind fixture tests, merge on green if no risky path is touched, re-run the watcher to backfill — recording every attempt on one `outage` issue. Its breaker is three attempts or 72 hours, and it never attempts a repair when the capture shows the source itself failing (its own client erroring, 403/429, a challenge or login wall); that case, and anything on the risky list, is handed to Jordan once. The design is bounded cost, not unbounded persistence: a dead source is reported, not fought.

**Reports.** Each pipeline step prints a plain-text report (`tee`), which the Melee watcher appends to the Actions step summary and commits to the `reports` branch as `reports/{coverage,archetypes,matchups,imputation,forecast}.txt` plus the markdown briefs and the HTML reports (`reports/report-<week>.html`, `reports/report.html`) — readable with `git show origin/reports:reports/forecast.txt`, no Actions UI needed. A health-check session reads the same files. The same step writes the branch root's `index.html` (a copy of the latest report, with the "Past weeks" links rewritten from `report-<week>.html` to `reports/report-<week>.html`) and an empty `.nojekyll`; GitHub Pages serves the `reports` branch root as-is, so `index.html` is the public page at `https://jordanschutte.github.io/mtg-modern-meta-engine/` (#66). The step still commits nothing when no report changed.

**Replay.** Because silver and gold are rebuilt from bronze every run, a changed archetype rule, imputation window or model candidate reclassifies and re-scores all of history on the next run; nothing has to be replayed or migrated.

## Melee discovery

Melee has no public tournament index, but its *Find Events* search is public. The search is a base64url-encoded JSON query in the URL:

```json
{"context": 2, "game": "MagicTheGathering", "search": null, "filters": ["Modern", "Past"]}
```

Results load over SignalR: the page builds an ASP.NET Core SignalR connection to `/searchHub` and calls `invoke("search", token, requestId, context, page, game, search, location, dateFilters, tagFilters, timeZone, followedOnly)`, answered through `receiveResponse` (`Type` 2 = results, `RequestId` echoed). The URL's one `filters` list is split for the hub by `query.split_filters` — date presets first, under the hub's own names (`Past` stays `Past`; the URL's `Upcoming` is sent as `Future`, as the page does), format and tag names second — because on 2026-12-22 Melee split what had been a single `filters` argument into those two, and the server rejected the old shape ("Failed to invoke 'Search' due to an error on the server") for a week ([#80](https://github.com/JordanSchutte/mtg-modern-meta-engine/issues/80)). Until late Nov 2026 the same call went through the jQuery SignalR proxy `$.connection.searchHub`; Melee switched clients (and added a cookie-consent wall) on 2026-11-30, which stopped discovery for three weeks (#45). Discovery opens the page once in Playwright to get the client, the anti-forgery token and the consent dialog out of the way, then opens its own hub connection and calls `search` page by page, reading the structured JSON (ID, Name, StartDate, Players, StatusDescription, Tags). On a hub failure — the hub never appearing, *or* every try of a page's `search` call failing — it saves the page and logs the page's JS state and the connections, calls (with each call's outcome) and received messages of the page's own client (an init script hooks `HubConnectionBuilder.build`), so the next protocol change is diagnosed from the run log: the 12-22 change was read off the first probe's capture, where the page's own successful call sat beside our rejected one. A rejection of our call is returned by the page script as a result, never raised through `page.evaluate`, so the retry loop and that capture always run, and an error is checked before the "no results" stop so it can never read as a clean empty scan (a `Code` 404 is checked before both: Melee's end-of-results answer carries `Error: true` and "No tournaments found.", and is an answer, not a failure). A page-1 answer in an unrecognised shape is a `ContractError`, never "no events". Clicking the page's own "Show more" button was abandoned: the page's start-up searches superseded the clicks and a cookie modal blocked the mouse.

Two traps found on live runs:

- **Location sorting.** If Melee knows a location (browser geolocation or a saved `flattsware.location`), results are sorted by distance across all dates. Discovery denies geolocation and clears the saved value, and fails loudly if IDs aren't mostly descending.
- **Creation order.** Results are ordered by when the event was **created**, not when it was played, so paging stops after a long run of consecutive results dated before the cutoff rather than at the first old one.
- **Events created months ahead.** Regional Championships and Spotlights are created long before they run (the September Baltimore RC has a March-era id), so a past-events scan with a short lookback stops before reaching them, and enrollment isn't visible until close to the event. The watcher therefore also scans `Modern + Upcoming` each run, stopping at the first id already seen, and keeps every upcoming event on a watchlist in bronze. Once an event's start is two days past it is settled: round 1's match count gives a player estimate after two requests; too small is recorded and never revisited, otherwise the event is fetched in full.
- **Cookie-consent wall (since 2026-11-30).** The search page now opens behind a cookie-consent dialog that holds the page's scripts, and so the SignalR hub, back until "Accept All Cookies" is clicked. Discovery waits 5 s for the hub; if it isn't up, it clicks that button (by role, falling back to an exact text match) and waits the full 30 s. Clicking the dialog's own accept button is the one mouse action allowed; the old trap was clicking "Show more" behind it. If the hub still never appears, discovery saves the page's HTML to `<DATA_ROOT>/discovery/search-page-<UTC>.html` (uploaded with the run's discovery artifact) and raises the same `ContractError`. Pre-setting the consent cookie with `context.add_cookies` would skip the dialog entirely, but that needs the real cookie name from a captured page; the click was built blind.
- **Unlisted events.** Some organizer events (the Pro Tour and its PTQs) don't appear in Find Events at all; `config/extra_melee_events.json` lists their ids by hand.

## Melee event fetch

| Request | Returns |
| --- | --- |
| `GET /Tournament/View/{id}` | HTML; round IDs in `round-selector` buttons |
| `POST /Match/GetRoundMatches/{roundId}` | DataTables JSON: every match, both players, decklist IDs, game wins |
| `GET /Decklist/View/{guid}` | HTML; the 75 in `<pre id="decklist-text">` |

Results are derived from structured fields (`GameWins`, `GameDraws`, `ByeReason`), not the display string. Some competitors have an empty `Decklists` array; those rows are kept with the deck marked unknown and become candidates for same-75 imputation.

### Late changes

An event is fetched once its start is two days past, but decklists can be published and results corrected after that. For 14 days after an event the watcher re-pulls just its tournament page and round JSON (about 17 requests for an RC, once a day) and compares a signature of who played whom, with which lists, and the result. Unchanged: nothing is written except a line in `events/<id>/refreshes.json`. Changed: a new version is written beside the old one and newly published lists are fetched; a list that was empty before is kept as `<guid>.superseded-<version>.html`. The refresh log is the data for deciding whether the two-day wait and the refresh window are right.

## Imputation

Melee lets players reuse an exact 75 they've already submitted, so an unpublished list at a side event is most likely the same player's list from the neighbouring event. `silver/impute.py` (`scripts/build_imputations.py`) fills a player's missing list from their own nearest usable published Modern list at another event within 7 days (`DEFAULT_WINDOW_DAYS`; the earlier event wins ties), as its own table `silver/melee/imputations.parquet` — one row per filled match side with the list used, its source event and the day gap. Nothing in silver is overwritten; a list that exists but is empty counts as missing. `gold/matrix.py` joins the table in when loading matches (each match row gets `imputed_a` / `imputed_b`) and can be built without it (`build_gold.py --no-impute`). Matchup and summary rows carry `imputed_matches` so a cell's dependence on imputation is always visible; there is no per-row weight or down-weighting, a match is in or out.

The assumption is measured, not assumed: for players with published lists at two events inside the window, `validate` reports the share with the same archetype and the identical 75 per day-gap bucket, and that evidence sets the window. Measured in Nov 2026 on ~3,600 same-weekend pairs: 79% same archetype and 41% identical 75 within a day, 78% / 6% at 4–7 days, 56% same archetype at 8–14 days (on 9 pairs). So imputed lists feed the archetype-level matrix only; card-level views (`archetype_cards`, packages, flex slots) use published lists, which card tables already do because imputations are a separate table.

## Matchup matrix

Built in `gold/matrix.py` (`scripts/build_gold.py`) from silver on every run: one row per ordered archetype pair per format period, from paper matches that are Modern, Swiss, not a bye, with both decks known and classified, plus the MTGO top-8 bracket matches (below). Draws count half a win. `Unclassified` is left out of pairs but counts toward meta share. Each match keeps its round number in silver so late-round effects can be checked; within a period every match counts equally, because a matchup is mostly a property of the two decks — a decay for list drift would be added only if a backtest showed it helps.

**Mirrors** are kept as a row (they are real meta share), flagged `is_mirror`, with `win_rate_shrunk` fixed at 50% by definition. The current-field `position` in the archetype summary is computed over the *other* archetypes only (the mirror row is skipped); the forecast's `position_forecast` counts the forecast mirror share at 50% in the same weighted average (`gold/forecast.position`). Both read the same way: a mirror is a coin flip, and the difference is only whether the deck's own share is in the denominator.

Win rates are shrunk toward 50% by 10 pseudo-matches (`prior_n`; 3–1 reads as about 57%, not 75%, and the pull fades as matches accumulate) with a 90% Wilson interval on the raw rate, and game-level rates sit beside match-level. The archetype summary adds share of match slots, record vs the field, and **position**: the share-weighted shrunk win rate against every other archetype, i.e. how well a deck is placed against the field as it currently is. The forecast later swaps the current field for an expected one in that same formula.

## Archetypes

Rules live in `config/archetypes/<format>-<period-start>.yml` and name only a deck's **signature** cards — the engine, not the list — so flex slots can change with the meta without changing the classification. A list is scored by how many signature cards it holds; the rule with the most hits wins. `archetype` is the level the matrix uses; `variant` is the color/build label underneath (Esper vs Jeskai Blink). Unknown shells stay in one archetype row on purpose: an unsolved deck (Darklight Phoenix) gets a signature of its invariant cards and its sub-packages are *measured* inside the archetype, not written into rules, until a package stabilises and earns a variant.

**Periods.** Each rules file governs events from its date until the next file's date. A B&R announcement is `scripts/new_period.py --start <date> --ban ...` (logic in `archetypes/period.py`, tested on a fixture and on the live file): the newest file is copied, banned cards leave every signature, `min_signature` is lowered where a signature shrank below it, a rule left with less than half its signature is kept with a `REVIEW` note, a rule left with none is dropped and named in the header, and the old file keeps classifying old events. The classifier picks the file per event date, so history never silently reclassifies. The matrix and `archetype_summary` carry a `period` column and never pool across it; the forecast's positioning reads the current period only, and the field forecast is **period-aware** ([#53](https://github.com/JordanSchutte/mtg-modern-meta-engine/issues/53)): only weeks whose Monday is on or after the current period's start feed it, so a banned deck drops to its post-ban MTGO share on the first run rather than lingering in paper memory. (This reverses the earlier design — "week-based, not period-aware; a dead deck's paper memory fades over the EWMA half-life" — which held only while paper kept publishing; with paper dark for weeks after the Nov 30 2026 B&R the half-life never ran and the banned deck kept 8% of the forecast.) The *current period* is the newest rules file dated on or before today (`forecast.current_period`, the classifier's own `rules_for_date`), not the newest file any paper list was classified under, which lags by however long paper is dark; the paper-derived value is the fallback when no rules folder exists. The weekly brief's header names that same period and its matrix section is pooled under it. The day-of step list is [runbook-new-period.md](runbook-new-period.md). Two periods exist: `modern-2026-05-18.yml` and `modern-2026-11-30.yml` (the Nov 30 2026 B&R banned Basking Broodscale and Malevolent Rumble; the Broodscale Combo rule was dropped from the new file by hand rather than left to match a successor shell under the old name).

**Bootstrapping and drift.** The first file was mined (`scripts/mine_archetypes.py`): IDF-weighted clustering of the period's lists, each cluster's high-presence/high-lift cards as a draft signature, then named by hand. Every Wednesday `propose-rules.yml` re-mines the last 30 days and opens one pull request with mechanical proposals only — `NEW:` rules for unclassified clusters, trims of signature cards that fell out of their own deck, additions of cards that became ubiquitous in it — plus variant candidates in the PR text. It never renames, merges or deletes. A person names and merges; nothing changes until then. The job replaces only its own commits (a branch with a human commit is left alone), closes its PR when a later week finds nothing, and the twice-daily report names any proposal PR still open.

**Failure modes.** If no rules file applies to any list, the classify step exits non-zero instead of writing an empty table (lists that predate every rules file are skipped with a warning); the files are in git, so an accidental delete is a checkout. Leftover lists (staples only, no shared engine) are `Unclassified` and are reported with their most common cards.

## MTGO (the forecast input)

MTGO publishes every Modern Challenge, Preliminary, Showcase and League 5-0
list on `mtgo.com/decklists`. Unlike Melee there is nothing to scrape in the
HTML: each event page embeds the whole event as JSON
(`window.MTGO.decklists.data`) — decklists with card names, standings with
rank and tiebreakers, win/loss records, the top-8 bracket and the entrant
count. Discovery is the monthly index (`/decklists/YYYY/MM`); the site name in
each link (`modern-challenge-32-2026-11-07<id>`) gives kind, date and id.

* `sources/mtgo/discovery.py` — parse the month index into event refs
* `sources/mtgo/parse.py` — the embedded JSON to lists; `Wear/Tear` → `Wear // Tear`
* `sources/mtgo/fetch.py` — `bronze/mtgo/events/<site_name>/{page.html,manifest.json}`,
  append-only; a page served before its lists land is logged in `attempts.json`
  and retried (recorded as `empty` after 6 tries or once the event is a week
  old, reversibly). A month index that still times out after the client's
  long retries (30 s, 60 s, 120 s — a timeout is the site struggling, so the
  shared `PoliteClient` waits rather than hammering) is skipped with a
  warning and the other months run; if *no* index could be read the script
  prints "index unreachable, nothing fetched" and exits 0, because a day with
  nothing fetched costs nothing (bronze is resumed next run) and the health
  check already treats two failures in a row as the real signal. The 429 hard
  stop is untouched.
* `silver/mtgo.py` — `silver/mtgo/{events,decklists,decklist_cards,matches}`;
  the card table has the same shape as Melee's, so `classify_decklists.py` runs
  the same rules file over both sources (`silver/mtgo/decklist_archetypes`).
  `decklist_id` is `mtgo:<site_name>:<loginid>`, suffixed `:2`, `:3`, … when a
  page publishes the same loginid more than once (see "Repeated MTGO loginids"
  under "Coverage flags").
  `matches` is the published top-8 bracket of each challenge: both lists are on
  the same page, so every bracket match is a known archetype-vs-archetype
  result with no imputation. The Swiss rounds are not published.
* `gold/matrix.py` takes those bracket matches into the matchup matrix with
  `source = 'mtgo'` (paper rows are `source = 'paper'`); each pair and each
  archetype reports `mtgo_matches`. They never count toward meta share — a top
  8 is not the field — only toward win rates. One matrix, not two: there is not
  enough data to keep them apart, and the MTGO grinders are largely the same
  people doing well at the large paper events.
* `.github/workflows/mtgo-watcher.yml` — daily in the US morning, bronze only;
  the Melee watcher's noon run builds silver and gold for both sources

The MTGO field leads the paper field by a week or two (online players adopt
new decks first), which is what the forecast uses.

## Forecast

`gold/forecast.py` turns the weekly share series (paper = Melee lists; mtgo =
MTGO lists, counted plainly and weighted by finish) into next weekend's
expected paper field. Candidate models — last paper week, exponentially
weighted paper, recent MTGO (by lists or by results), paper/MTGO blends of
both kinds, and paper nudged by MTGO momentum — are backtested on every past
paper week with at least 150 lists (multinomial log-loss per list, plus total
variation distance), and the best one is used. The backtest table is in the
run summary and `reports/forecast.txt`, so the choice is visible.

Two beliefs about how paper players behave are encoded as candidates rather
than assumed, so the backtest can confirm or reject them:

* paper memory is long — people testing for a big event anchor on the last
  RC's top tables, not last week's lists: paper half-lives of 1, 2 and 4 weeks;
* MTGO signal is results-weighted, not volume-weighted — a random league 5-0
  is one data point, but a list that top-8s a Showcase and two more challenges
  in a fortnight is what people copy: the `results` series counts a challenge
  top 8 as 3, 9–16 as 2, other challenge lists 1, a league 5-0 as 0.5
  (`RESULT_WEIGHTS`), and `blend_r` models blend paper with it.

**Period-aware field, full-history backtest**
([#53](https://github.com/JordanSchutte/mtg-modern-meta-engine/issues/53)). A
B&R is a clean slate for the field: `run()` finds the current rules period from
the rules folder (`current_period`: newest `config/archetypes/modern-<date>.yml`
dated on or before today — a future-dated file is never current; the newest
period paper lists were classified under is only the fallback when no folder
exists) and drops every paper and MTGO week whose Monday is before that date
before the chosen model sees them (`period_series`). A week straddling the
start counts as new-period if its Monday is on or after the start. So until
paper events of the new period publish, the field is the MTGO field, and as
paper returns it blends back in under whatever model the backtest picked; the
`paper_recent`/`mtgo_recent` columns are computed over the same filtered weeks,
so the brief's "Paper, last 2 wks" means the new period. The **backtest keeps
all history**: it chooses *how* to blend (how much paper memory, how fresh the
MTGO signal), which is a property of player behaviour rather than of which
decks exist, scored weeks are scarce, and a new period has none. A field is
produced whenever paper *or* MTGO has lists in the period: `_blend` already
returns the MTGO field when the paper half is empty; with no backtest winner
the default `paper_ewma(2)` is replaced by `mtgo_recent(2)` when the period's
paper is empty; and if the winner is a paper-only model (`paper_last`,
`paper_ewma`, `momentum`) and yields nothing, `mtgo_recent(2)` stands in — the
rows' `model` column and the run summary say so. The earlier design ("the
field forecast is week-based and not period-aware; a dead deck's paper memory
fades over the EWMA half-life") assumed paper keeps publishing; while paper
is dark the half-life never runs, which is why the first post-ban briefs
forecast a banned deck at 8%. The reason it never runs: `paper_ewma`'s decay
is *relative* — the weights `0.5 ** ((ago - 1) / h)` are normalised across
the paper weeks it sees, so a lone stale paper week comes out at 100% of the
paper side however old it is, and a blend then gives that side its full
share. The period filter is what empties the paper side across a B&R; within
a period only new paper moves it, and until
[#50](https://github.com/JordanSchutte/mtg-modern-meta-engine/issues/50)
(staleness-aware candidates) the brief tells the reader how old that paper is
([#49](https://github.com/JordanSchutte/mtg-modern-meta-engine/issues/49),
below) rather than the model correcting for it.

`position_forecast` weights the current period's shrunk matchup matrix by the
forecast field: each archetype's expected match win rate against the field it
will actually meet, with `matchup_coverage` saying how much of that field has
a known matchup. The MCP tools `forecast()` and `recommend()` read these.

**Position drivers** (`gold/forecast.drivers`,
[#40](https://github.com/JordanSchutte/mtg-modern-meta-engine/issues/40)) say
*why* a deck is where it is: for each opponent in the forecast field with a
known matchup, its *contribution* is `points = 100 × share × (shrunk win rate −
50%)`, in percentage points. Summed over the known opponents they equal
`100 × matchup_coverage × (expected_wr − 50%)` — an exact decomposition of the
number already shown, with no new model or parameter; the mirror contributes 0
and is skipped. The function is pure (field rows, matchups rows of one period,
deck) and returns the `top` (3) most positive and most negative as
`{"positive": [...], "negative": [...]}` of `opponent, share, win_rate,
matches, points`. A match floor is the caller's (`min_matches`, default 0): the
brief and `recommend()` use none, so the lines add up to the edge shown; the
page's *Your deck* view and position table floor at `DECK_MIN_MATCHES` (#77,
below). Surfaces: one line per deck under
the brief's Best-positioned table (after a one-sentence explanation of
*contribution*), and an additive `drivers` key on each `recommend()` pick and
underplayed row (matrix of the newest period in `matchups`, as the brief uses).
Not a table column — nothing is written.

**Saturation share** (`saturation_share`, additive column on
`position_forecast`; `gold/forecast.saturation`,
[#31](https://github.com/JordanSchutte/mtg-modern-meta-engine/issues/31)) is
the share of the field at which a deck stops being favored, if the field
adapts *one for one*: hold the deck at share *s*; below its forecast share
*s₀* the rest of the field is today's forecast scaled to 1 − *s*; every point
of share above *s₀* comes out of that proportional slice and goes to the decks
that beat it (its predators, split by share × margin over 50%); the mirror
counts 50% as in `position`. The column is the smallest *s* on a 1-point grid
where expected win rate ≤ 50% (a deck everyone beats reads 0%), or `null` when
the deck is still favored at every share short of the whole field — a deck
nobody beats has no predator for the switchers to join. People see it as
"favored up to ~34% of the field" / "> 100%" in `recommend()`
(`favored_up_to` beside the number), the brief's Best-positioned table and the
page's position table, with the one-sentence explanation where the table first
appears. Why this definition: the roadmap's original "everything else
proportional" and the first "tilt the rest toward the predators" both leave the
deck's win rate against the rest of the field a constant *W*, so expected
WR(*s*) = 0.5·*s* + (1 − *s*)·*W* only crosses 50% at *s* = 100% — every
favored deck read "> 100%", every other 0%, nothing in between. The pull toward
the predators has to grow with the deck, and tying it one for one to the deck's
own growth does that with no tunable parameter (the hidden assumption is the
1:1 exchange rate). Hand-checkable example, in the tests: A beats B 60%, loses
to C 40%, forecast A 20% / B 50% / C 30% → expected WR(*s*) = 0.55 − 0.15·*s*,
50% at *s* = 1/3, 34% on the grid. On a thin period (the `2026-11-30` matrix
until paper returns) most decks will read 0% or "> 100%" because their
matchups sit near 50%; that is the data, not a bug.

### Forecast history

`field_forecast.parquet` is only ever the latest forecast, so `forecast.write`
also keeps a dated copy, `gold/melee/forecast/field_forecast/<target_week>.parquet`:
the same rows plus `generated_at` (UTC), one file per target week and
overwritten within it (a Monday run and a Thursday refresh of the same weekend
leave one file — the last forecast made before that weekend, which is the one
to score). That record is what out-of-sample scoring (below) compares against
the paper lists that actually land, and what the brief's movers can read
instead of the previous brief's marker.

Choices: the copies live under the gold prefix, so the watcher's existing
`rclone copy data/gold` pushes them and, because `copy` never deletes, they
accumulate in R2 even though every run rebuilds local gold from scratch; the
local sync script brings the whole directory down the same way. The watcher
pulls the prefix back down before the gold step ("Pull forecast history from
R2", the same pattern as the earlier briefs) so scoring can read it; the
brief's movers still use the previous brief. The MCP table `forecast_history` is one DuckDB
view over the directory's files (`read_parquet(..., union_by_name=true)`, so a
file written before a column existed still reads), mounted only when at least
one file is present; it is for `run_sql`, there is no dedicated tool yet.

### Forecast scoring

The backtest is *in-sample*: pretend-forecasts for past weeks made today, and
the candidate list itself was tuned on those weeks, so it can flatter the
model. `gold/scoring.py` (`scripts/score_forecasts.py`, run after
`build_forecast.py`) keeps the *out-of-sample* record: each dated history
file was written before its weekend, and once that target week has at least
`MIN_PAPER_LISTS` (150) classified paper lists in silver it is scored with
the same `forecast.score` — log-loss per list (how surprised the forecast
was by the lists that showed up; lower is better) and TVD (the share of the
field it put in the wrong place). Beside it, the naive baseline: `paper_last`
("same as the last paper week") *as the forecast's author could have computed
it*, i.e. the latest paper week whose events had all ended before
`generated_at`, so a forecast written on a Sunday is not compared against a
baseline that already knew that Sunday's event. Output is
`gold/melee/forecast/forecast_scores.parquet` (`target_week, generated_at,
model, forecast_lists, log_loss, tvd, baseline_log_loss, baseline_tvd,
events`), rebuilt from the history files + silver every run — nothing
accumulates that cannot be regenerated — and mounted for `run_sql` as
`forecast_scores` (no dedicated tool yet). The report is appended to the
forecast section of the run summary and `reports/forecast.txt`, with a
"beat the baseline" count and a line per file not scored, and why.

**Leak guard.** The watcher runs twice a day and overwrites the week's file
within the target week, so a file whose `generated_at` is on or after the
first event day of its target week was written with knowledge of the
weekend. Those are skipped (reason `leak`), never scored: the record is only
honest if every scored row was a real prediction. A file whose week has no
lists yet (`no_paper`) or too few (`too_few_lists`) simply waits for a later
run. The guard compares UTC dates: the midnight-Eastern run on a Saturday
(04:17 UTC) counts as the event day and is skipped, which errs toward
dropping a genuine Friday-night forecast rather than scoring a tainted one.

Choices here (Jordan may want to reverse): skipped files are reported, not
written as rows with a reason column, so the table holds only scored
forecasts and its schema is exactly the one #25 asked for; and when nothing
is scorable the file is not written at all (the view is absent, like the
other forecast tables before their first build). Scores are never fed back
into model choice, which stays with the backtest.

## Coverage flags

Events that were discovered but whose lists never published used to vanish
from every report: a zero-list event is just a short row in the per-event
coverage table. `silver/coverage.py` (`scripts/coverage_flags.py`) names them
and appends a section to `reports/coverage.txt`; the MCP `coverage()` tool
returns the same data. Four facts, each over silver only:

* **Unpublished Melee events** — start at least 3 days in the past and either
  no usable decklist or fewer usable lists than 10% of the players. Silver has
  no end date, so the grace window counts from the start; a two-day RC is
  therefore flagged a day or so earlier than "end + 3" would (the issue's
  wording), which only matters for events that do eventually publish. A list
  belongs to an event when one of that event's matches references it (not
  `first_tournament_id`), so a 75 reused from an earlier event still counts as
  published here.
* **Empty MTGO events** — manifest status `empty`: the page was fetched but
  never carried lists.
* **Unusable MTGO lists** — lists that did reach `silver/mtgo/decklists` but
  with a main deck under 60 cards (`usable = false`; the classifier's loader
  skips them, so they are the standing gap between silver's list count and
  `classify_decklists.py`'s). The `coverage()` tool returns the stock as
  `mtgo_unusable_lists` / `mtgo_unusable_events`; the per-event detail (day,
  kind, lists, unusable, the most common `main_count` — 0 means no cards
  parsed, 59 one card short) is in the `MTGO events in bronze` block of the
  silver report, newest first, capped at 20 rows, because that is where the
  build has the rows in hand. Diagnosis, not a fix: the 60-card rule and the
  parser are untouched by the report.
* **Repeated MTGO loginids** (#39) — one page can publish the same loginid
  twice (a league player with two 5-0 runs in one publication). Silver keys
  lists as `mtgo:<site_name>:<loginid>`, and the classifier's loader is a
  dict keyed by `decklist_id`, so two rows sharing an id collapsed into one
  merged "deck" (the cards join doubled it to 240 cards) and one
  `decklist_archetypes` row — the silent gap between silver's list count and
  the classifier's that the unusable stock did not explain. The second and
  later lists of a loginid on a page now get `:2`, `:3`, … appended to the
  id in `silver/mtgo.py build()`; the first occurrence keeps the plain id,
  which is the one `matches.decklist_a/b` point at (a bracket player has one
  list), and the `loginid` column stays raw, so no column changes and events
  without repeats get the same ids as before. Silver is rebuilt from bronze
  every run, so the ids on R2 change once and stay. The silver report prints
  `rows vs distinct decklist_id` (now always equal; a mismatch is flagged)
  and the repeated-loginid stock with a per-event table like the unusable
  one; `classify_decklists.py` prints one reconciliation line per source
  (`rows in silver, usable, loaded, classified`) with a marker when `loaded`
  falls short of `usable`, so the two reports can be read against each other.
* **Paper dark** — the most recent Melee event with ≥ 150 classified lists
  (`MIN_CLASSIFIED`, pinned by a test to the forecast's `MIN_PAPER_LISTS`) and
  how many days ago it was. When this passes a couple of weeks the forecast is
  running on MTGO alone.

Classified counts exist only after `classify_decklists.py`, so the section
cannot come from `build_silver.py`; the watcher runs the script after
classification and appends its output to the coverage report. The flag list
is not windowed: an event that never published stays listed, which is the
point (the total is the number to watch). The thresholds are module constants,
not configuration.

## Weekly brief

`gold/brief.py` (`scripts/build_brief.py`, last step of the watcher's gold
build) writes a short markdown report for people rather than tables for
queries: the forecast field and the model in words with its backtest score
against the paper-only baseline; the track record (below); movers against
last week's brief; the best-positioned decks (coverage ≥ 90%) and underplayed
ones (forecast share < 3%, expected win rate > 52%); new MTGO bracket matches
and matchup swings (pairs with ≥ 30 matches whose shrunk win rate moved ≥ 3
points); and data notes (paper lists this week vs last, MTGO events fetched,
the paper-dark line — the most recent Melee event with ≥ 150 classified lists
and how many days ago it was, from `silver/coverage.last_big_paper_event`,
the same query as `reports/coverage.txt` and the MCP `coverage()` tool — and
per-event flags for this week's paper events). Every statistical term is
explained where it first appears.

**Paper staleness** (section 1,
[#49](https://github.com/JordanSchutte/mtg-modern-meta-engine/issues/49)).
`describe_model` reads as if the paper weeks were recent, and the model cannot
say otherwise (the relative decay, above), so the brief does. `BriefInputs`
carries `paper_newest_week` / `paper_newest_lists`, read from the same series
the model consumed (`forecast.load_series`, cut to the current rules period by
`period_series` exactly as `forecast_field` cuts it, newest week strictly
before the target week with any lists), so the brief reports what the model
saw rather than what the events table holds. One pure helper,
`paper_status_sentence`, renders in both the markdown and the page, in three
states: the period has no paper week yet → "No paper event of the current
rules period (from <start>) has published lists yet, so this forecast is the
MTGO field alone (`<online model>`); paper blends back in as events publish",
where the online model is the blend's own MTGO part (`_blend` returns it when
paper is empty) or `mtgo_recent(2)` (the forecast's stand-in), whatever the
rows' `model` column says; the newest paper week is more than
`STALE_PAPER_WEEKS` (2, the "Paper, last 2 wks" window) before the target
week → the week, its list count, its age in weeks and that it does not move
until a paper event publishes ("effectively today's MTGO field plus October's
paper field"); fresh paper, or an MTGO-only model → nothing. The marker JSON
is unchanged.

**Track record** (section 2) is the out-of-sample counterpart to the
backtest sentence in section 1: it reads
`gold/melee/forecast/forecast_scores.parquet` (one row per recorded forecast
scored against the paper weekend it was written for — `target_week,
generated_at, model, forecast_lists, log_loss, tvd, baseline_log_loss,
baseline_tvd, events`; `gold/scoring.py` writes it) and prints one sentence
("N real weekends forecast and scored so far; the forecast beat the naive
'same as last paper week' guess in K of them" — K counts log-loss wins among
the rows that have a baseline, and the sentence says so when some don't) and
a table of the latest `TRACK_RECORD_ROWS` (8) scored weekends, oldest first.
While the file is missing or empty the section is exactly one line saying no
real weekend has been scored yet and the backtest is the only evidence; that
line is the point of the section until data exists, so the backtest never
reads as a track record. The MCP `forecast()` result carries the latest
scored row (or `null`) under the additive `track_record` key, read by path
(`forecast.scores_path`) rather than through a `TABLES` view. The brief
itself never scores anything.

Output is `gold/melee/brief/brief-<target_week>.md`, one per forecast target
week and overwritten within it (so a Monday brief and a Thursday refresh are
the same file), plus `brief.md` = latest. The watcher copies both to the
`reports` branch and the MCP tool `brief()` returns the latest. Two design
choices keep it self-contained:

* **Movers read the previous brief, not a history table.** Each brief ends
  with an HTML comment (`<!-- mtgmeta-brief {...} -->`) carrying its target
  week and forecast field as JSON; the next week's brief finds the newest
  dated brief before its own target week and diffs against that. The watcher
  rebuilds gold from scratch, so it pulls `gold/melee/brief/` back down from
  R2 first. The dated forecast history (#9, above) is the better source for
  movers once a run pulls it back down; the marker costs nothing to keep.
* **Matchup swings are recomputed, not stored.** The matrix is rebuilt from the
  same silver inputs without this week's matches (by event date) and compared
  to the full one. That is what last week's matrix was, up to any rules or
  imputation change since, and it needs no snapshot of gold.

**The page (#29).** `gold/report_html.py` renders the same `BriefInputs` as one
HTML file, `gold/melee/brief/report-<target_week>.html` plus `report.html` =
latest, written by `brief.write` in the same step and pushed by the same
`rclone copy data/gold`; nothing in the workflows changed. It is deliberately
not a markdown-to-HTML conversion: both renderers read the dataclass and share
the pure pieces (`movers`, `best_positioned`, `underplayed`, `swings`,
`track_record`, `describe_model`, the backtest, position, paper-status and
track-record sentences, the paper-dark line), so the two outputs cannot drift
apart. Everything is inline — one `<style>` block, no scripts (since #68, two
inline ones: the deck view's data blob and its behaviour; still nothing
fetched), fonts, images or links out — because the file is opened from disk after
`sync_local.py` (which prints its path) and is served as-is by GitHub Pages
(#66, below); a test asserts the only `http(s)://` on the rendered page are the
footer's repository links. Layout is a single column with horizontally scrolling tables,
light and dark via `prefers-color-scheme`. Differences from the markdown by
design: the position table lists every deck, with rows under 90% coverage
greyed rather than dropped (★ marks the markdown's best-positioned set); the
forecast-field table draws share bars as plain `<div>` widths on one hue and
one scale across its three share columns, with the value printed beside each
bar. The MCP `brief()` tool gained an additive `html_path` key (the local file,
or `null`).

**The public page (#66).** Roadmap item 5: the play group reaches the platform
through one URL, `https://jordanschutte.github.io/mtg-modern-meta-engine/`.
Nothing new runs: the watcher's publish step (above, *Reports*) copies
`report*.html` to the `reports` branch and writes the latest one as the branch
root's `index.html`, and GitHub Pages serves that branch's root (Settings →
Pages → branch `reports`, folder `/`), static files only. `index.html` is a
full copy of the report rather than a redirect so the page works with no
JavaScript. The page gained a "Past weeks" list near the bottom: the newest
`PAST_WEEKS` (8) dated reports found in the brief directory at render time
(`brief.past_weeks`, passed by `build_brief.py` into `render(past_weeks=…)`),
minus the page's own week. Its hrefs are sibling-relative
(`report-<week>.html`), which resolve correctly from the brief directory on
disk and from `reports/` on the branch, where the dated pages themselves live;
the root `index.html` is the one place a sibling href would miss, so the
publish step rewrites `href="report-` to `href="reports/report-` in that copy
alone (a `sed`, the only difference between `index.html` and
`reports/report.html`). The inline rule stands: no `http(s)://` in the page.

**The matchup heatmap (#30).** Section 5 of the page, "Matchups", is the
current period's matrix as an inline `<svg>` (no chart library, nothing
external): rows and columns are the top 12 archetypes by forecast share — the
`matrix()` tool's cut — so a deck's row reads against the field it will meet;
with no forecast the axes fall back to matches played in the period. The cell
is `win_rate_shrunk` of row vs column from `BriefInputs.matchups_now` (the same
rows the swings use; no new computation, no table), coloured on a diverging
scale in 5-point bands: blue = row favoured, orange = row unfavoured, neutral
grey within 2.5 points of 50%, the outer band open past ±17.5. Blue/orange is
the colour-blind-safe diverging pair; the steps are derived in OKLab from the
page's existing blue (`#257de0`) and the palette orange (`#f47230`) with the
text ink kept at ≥ 5:1 (light) / ≥ 4.8:1 (dark) on every step, and dark mode
is its own set of steps, not a flipped light one. Every cell prints the rate and
the match count; cells under 20 matches (the tool's `min_matches`) are hatched
and their text muted, so "no data" can never be mistaken for "even" — the
number stays printed. Mirrors are the diagonal in neutral with a dash. A pair
that never met is still a hatched cell ("no matches recorded"), never a hole.
Each cell carries a `<title>` (the browser tooltip) with the raw record and the
paper / MTGO split, because the one-matrix-with-a-`source`-column decision
means a cell can be mostly MTGO top-8 results. Below the grid: a legend of the
bands plus the hatched and mirror swatches, and the brief's shrinkage sentence.
The grid is a fixed-size SVG inside the page's horizontal-scroll wrapper, so on
a phone it scrolls rather than shrinking to unreadable.

**Trust header (#67).** Roadmap item 5, "make trust visible": before any
number, both outputs say how fresh and how dense the data behind it is. The
markdown opens with a short *Data behind this brief* list after the period
line; the page renders the same lines as one compact strip under the title
(`ul.trust`). Five lines, from one pure helper, `brief.trust_lines`: *Data as
of* — the build's UTC clock time (`BriefInputs.generated_at`, stamped only on a
real run; a replayed `--today` brief prints the date alone) and the run that
built it (`run_label`: `GITHUB_RUN_NUMBER`/`GITHUB_RUN_ID` from the environment,
else "local build"), plus "refreshes twice a day" (the Melee watcher's cron);
*Rules period* with a six-word gloss; *Paper data this period* — Melee events
whose start is on or after the period's first day, their usable lists, their
Modern Swiss matches with both decks known (silver's `modern_swiss_known`, the
only matches that feed the matrix) and the date of the last event with lists
(`load_period_counts`, DuckDB over silver `events`/`decklists`, guarded like
the other loaders; without a dated period it counts everything, as
`period_series` filters nothing then); *MTGO data* — complete events and lists
this week and in the period; *Matchup matrix* — unordered archetype pairs with
≥ 30 matches (`DENSE_MATCHES` = the swing floor) over pairs with any, from
`matchups_now` (`matrix_density`), and the share of the forecast field held by
decks with ≥ 90% coverage (`covered_share` over the position table), so "thin"
is visible without reading the heatmap. When the forecast has no paper week in
the period (`paper_dark`, state (a) of `paper_status_sentence`) the paper line
carries "Paper dark — MTGO only": bold in the markdown, a badge on the page
(the styling is page-only; the fact is shared). Next comes *What changed since
last week* as the first content block (`what_changed`): the movers against the
previous brief (the first four by size, then "and N more"), a model change and
a rules-period change against the previous brief's marker (`previous_marker`
now hands `load_inputs` the whole payload — `previous_model`,
`previous_period` — the marker JSON itself is unchanged), and this week's new
MTGO bracket matches; empty bullets are omitted and `nothing_changed` is the
one sentence when the list is empty. Movers' ties are broken by name so the
bullet is deterministic. The page's separate rules-period paragraph was folded
into the strip; the footer still names the period.

**Out of date notice (#75).** The strip promises "refreshes twice a day", but
GitHub Pages keeps serving the last page when the watcher stops (as it did for
three weeks after Nov 30, #45), so the page checks the promise itself. The
"Data as of" stamp is wrapped in `<time datetime="2026-12-20T20:17:00Z"
data-weekend="…">` (`report_html.build_time_iso`, `generated_at` in UTC; the
visible text is unchanged; `data-weekend` is the forecast's Saturday). The page
is static, so the age can only be computed in the reader's browser: a small
IIFE at the top of the existing behaviour script reads the `datetime`, compares
it with `Date.now()`, and when the page is older than `STALE_AFTER_HOURS` (36,
three missed runs; a module constant embedded into the script, the one place to
change it) inserts one line directly under the strip: an "Out of date" badge
(the existing `.badge` style) and "this page was built N days ago and should
refresh twice a day; the pipeline may have stopped. The forecast below is for
the weekend of <date>, not the coming one." (N in whole days, in hours under
two days). Nothing else is hidden or restyled: the numbers are still the best
available. It is its own IIFE, so it runs on a page with no position table,
where the deck half returns early. Under the threshold, with JavaScript off, or
with no `<time>` (a replayed `--today` brief has no clock time) the DOM is
exactly what it was. The inline rule is unchanged — still two script tags,
nothing fetched, no new URL — and the markdown brief is untouched (it has no
clock to compare against).

**Track record on the page (#46).** Section 2 of the page is the brief's
section 2 rendered from the same `BriefInputs.scores` rows: the record sentence
(`brief.track_record_sentence(track_record(scores))`), the log-loss / TVD /
"naive" explainer (`brief.track_record_explainer()`) and a table of the latest
`TRACK_RECORD_ROWS` scored weekends; with no scores, the brief's one honesty
line (`brief.TRACK_RECORD_EMPTY`) and no table. Those three strings were lifted
out of the brief's renderer into module-level pieces so the page imports them
rather than retyping them — the markdown output did not change. Section numbers
follow the brief's order: 1 forecast field, 2 track record, 3 movers, 4
position; the heatmap, which only the page has, is 5, and matrix changes and
data notes are 6 and 7 (the brief's 5 and 6).

**Method, glossary, feedback (#69).** Roadmap item 5 again ("should I trust
this", "dogfood and iterate"): the bottom of the page is for a reader who
wants to know how it was made and how to say it is wrong. *Method* is six
short paragraphs in the brief's voice — sources (Melee pairings and lists for
paper, MTGO published lists and top-8 brackets for online; MTGO never counts
toward meta share), deck naming by signature rules per rules period, the
matrix (shrunk win rates, mirrors at 50%, same-player imputation within 7
days), the forecast (candidates, backtest on weeks with ≥ 150 lists,
log-loss, period-aware field), positioning and saturation, and what the track
record shows — assembled from the brief's own helpers (`describe_model`, the
backtest sentence, `position_explainer`, `SATURATION_NOTE`,
`track_record_explainer`, `track_record_sentence`, `TRACK_RECORD_EMPTY`) so no
shared sentence is retyped; the one shrinkage sentence was lifted out of
`position_explainer` into `brief.SHRINKAGE` (the markdown output is
unchanged). *Glossary* is a `<dl>` of every statistical term on the page, one
sentence each in the brief's words: log-loss, TVD, shrunk win rate, expected
win rate, coverage, half-life, saturation share, naive, rules period,
paper-dark, imputed. The footer adds the data credit (Melee.gg, mtgo.com) and
the page's only three links out, all to the repository: *Feedback* opens a
GitHub issue form (`.github/ISSUE_TEMPLATE/feedback.yml`: which deck or
section, what you expected, what you saw, anything else; label `feedback`,
title prefix "Feedback: "), *Method and code* the repository, *Design record*
this file. The inline rule stands otherwise — no scripts, fonts, images or
tracking — and the test that forbade any `http(s)://` is now an allow-list of
exactly the repository URL prefix, with the three hrefs asserted verbatim. A
`feedback` issue is read by the weekly planner the way an `idea` issue is.

**Your deck view (#68).** Roadmap item 5, the second of the reader's three
questions — *how is my deck positioned and what beats it?* — as a section
between the position table and the heatmap, for a player who will not run
SQL. The pipeline embeds one JSON blob in the page,
`<script type="application/json" id="mtgmeta-data">` (`report_html.deck_data`):
one entry per positioned archetype (forecast share, expected win rate,
coverage, saturation share — the key is omitted when the table predates #31 —
and matches), the field's shares, the current period's non-mirror matchup rows
whose `a` is a positioned deck (`a`, `b`, `win_rate_shrunk`, `matches`,
`imputed_matches`, `mtgo_matches`, straight from `BriefInputs.matchups_now`),
and the thresholds the verdicts use, so the page and the script cannot
disagree on them. Since #77 each deck entry also carries `drivers`
(`report_html.deck_drivers`): `forecast.drivers(field, matchups, deck, top=3,
min_matches=DECK_MIN_MATCHES)` unchanged in shape (`{"positive": [...],
"negative": [...]}` of `opponent, share, win_rate, matches, points` — the
issue's draft said `for`/`against`; the merged #40 shape wins, not a fork),
`points` rounded to the 0.1 the page prints. `</` is written `<\/` and `<!--` as `\u003c!--` inside the
JSON so no archetype name can end the element; a test keeps a 60-deck period
with every pair met under 600 KB (the fixture's blob is under 2 KB), well
inside the 1 MB the issue allows, and nothing is ever fetched, so the page
works from Pages and from a local file alike. The section: a `<select>` of
every positioned deck (alphabetical) defaulting to the best-positioned deck
with ≥ 90% coverage, else the largest forecast share (`default_deck`); a
one-line summary (forecast share, expected win rate against the forecast
field, "favored up to", coverage with a note under 90%); the deck's matchups
sorted by the opponent's forecast share — every opponent in the field plus
every opponent it has a row against, an unmet field deck showing as 0 matches,
which is what coverage under 100% means — with the shrunk win rate, the
matches (imputed and MTGO counts as small text) and a plain-words verdict:
*favorable* ≥ 55%, *unfavorable* ≤ 45%, *even* between, *too few matches*
under 10; and, side by side (a two-column grid that stacks on a phone),
"What beats you" and "What carries you" (#77): the deck's three most negative
and three most positive drivers among matchups with ≥ 10 matches, each with
the points of expected win rate it costs or adds, read from the blob — an empty
side prints "None yet: …". The page no longer computes share × margin itself
(#68's `what_beats` and its script twin are gone), so the brief, `recommend()`
and the page share one decomposition. The position table (section 4) gained
one column, *Edge from*: the largest positive driver per row from the same
helper and floor ("Energy +1.4"), "—" when there is none; the floor is a
choice (the brief's driver lines use none), made so the table and the deck
view never name different decks. Progressive
enhancement: the default deck's view is rendered in Python (`deck_view`), so
the section reads with JavaScript off (a `<noscript>` note says which deck it
shows), and one inline script — no library, the page's second and last
`<script>` — re-renders the chosen deck from the blob on change, writes the
choice to the URL hash (`#deck=<name>`, `history.replaceState`) and restores
it on load so a link can be shared. The browser computes nothing statistical:
sorting and the three verdict thresholds only (since #77 the share × margin
product is precomputed in Python). The script's
`render` builds the same strings as the Python renderer — its percent
formatting reproduces Python's `.1f` rounding, exact halves to even — and the
headless-Chromium test asserts the two are equal string for string for every
deck in a 16-deck synthetic period (names with `&`, `'` and `<` included), that
changing the select re-renders and updates the hash, and that a hash on load
restores the deck; it skips when no Chromium is installed, as the Melee browser
tests do. The inline rule now reads: exactly two inline script tags (the blob
and the behaviour), no `src=` anywhere, the three footer links the only URLs.
The markdown brief is unchanged; the matrix, forecast and tables are untouched.

## Local refresh for the MCP server

The MCP server reads Parquet under `DATA_ROOT`; a laptop gets those tables by
copying the published `silver/` and `gold/` prefixes down from R2, never by
running the pipeline. `scripts/sync_local.py` (`mtgmeta/local_sync.py`) is
that copy as one command: a preflight (rclone on `PATH`, a remote named by
`Settings.rclone_remote` known to rclone through `rclone.conf` or
`RCLONE_CONFIG_<REMOTE>_*` variables — `.env` works, since `Settings` loads it
before the subprocess starts), then `rclone copy <remote>:<bucket>/<layer>
DATA_ROOT/<layer>` per layer, then a diff of local file snapshots (path, size,
mtime) taken before and after, printed with the newest `target_week` in
`field_forecast.parquet`.

Choices: it is `copy`, not `sync`, so a table that disappears from R2 lingers
locally rather than being deleted on a laptop (consistent with "nothing is
deleted"; `rm -r data/silver data/gold` and re-run is the reset). The remote
name and bucket became `Settings` fields (`RCLONE_REMOTE`, `R2_BUCKET`,
defaults `r2` / `mtgmeta-bronze`) so the script and the workflows agree on one
place for them; the workflows still set `BUCKET` in their own `env:` block.
`--dry-run` prints the commands and the local state without calling rclone,
which is also how the tests exercise the script; the copy path is tested
against a stand-in `rclone` on `PATH`.
