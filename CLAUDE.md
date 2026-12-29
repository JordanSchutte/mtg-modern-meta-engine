# CLAUDE.md — how to work in this repo

Project memory for any Claude session (chat, scheduled task, or `@claude` on
GitHub). Read this before touching anything. Jordan owns the repo; you open
pull requests, he merges.

## What this is

A data platform that forecasts the Magic: The Gathering **Modern** metagame.
Two scrapers (Melee.gg for paper, mtgo.com for online) feed an append-only
bronze layer in Cloudflare R2; DuckDB builds silver Parquet tables; gold holds
the matchup matrix, archetype shares and a backtested field forecast; an MCP
server (`mtgmeta-mcp`) exposes it all to Claude Desktop. `docs/architecture.md`
is the design record and is kept current — update it in the same PR as any
design change.

Source layout: `src/mtgmeta/{sources/melee,sources/mtgo,silver,gold,archetypes,mcp}`,
entry points in `scripts/`, tests in `tests/` (fixtures are trimmed real pages),
archetype rules in `config/archetypes/modern-<period>.yml`.

## Commands

```
pip install -e ".[dev,mcp]"
ruff check . && python -m pytest -q        # must pass before every commit
python scripts/build_silver.py             # bronze -> silver (needs data/bronze)
python scripts/classify_decklists.py       # silver -> decklist_archetypes
python scripts/build_gold.py               # matchup matrix + summary
python scripts/build_forecast.py --no-write
```

Data lives under `DATA_ROOT` (default `data/`), which is git-ignored. Sessions
usually have no data; tests use fixtures and never need it.

## Rules (not suggestions)

1. **Branch + PR, never push to `main`.** `main` is protected; CI must pass.
   Branch names: `agent/<issue-number>-<slug>`.
2. **Lint and tests gate every commit:** run
   `ruff check . && set -o pipefail && python -m pytest -q | tail -1` and
   commit only if it passes. A PR with a red check is not done.
3. **Bronze is append-only.** Nothing ever rewrites or deletes a fetched page.
   Retries leave their history (`attempts.json`); "empty" is a status, not a
   deletion.
4. **Sample first.** Before any long or expensive job (backfill, batch run,
   anything over a few minutes), prove the whole path end to end on a tiny
   sample (1–3 events) and check the output. Jordan has lost a 6-hour pull to
   an untested last step; don't repeat it.
5. **The data pipeline runs only in GitHub Actions.** Dev sessions do not
   write to R2 and do not run the watchers. Secrets exist only as Actions
   secrets and env vars; never paste a key, token or URL with credentials into
   a chat, commit, issue or PR.
6. **Be polite to the sources.** `PoliteClient`: one request at a time, fixed
   interval, hard stop on HTTP 429. Never add parallel fetching, never lower
   the interval, never bypass the client. No dependency on third-party
   decklist caches (own discovery only).
7. **Rules config stays human-editable.** Archetype rules are YAML Jordan
   edits by hand; keep the schema simple and never generate rules that a
   person couldn't read and reason about.
8. **Keep repo changes lean.** No generated data, large SQL dumps or scratch
   files in commits. One concern per PR.
9. **Never truncate, drop or rewrite a table as a "fix".** Changes to silver
   or gold are rebuilds from bronze, which is always possible.
10. **Merging.** A PR merges only with the `test` check **completed and
    successful on its current head** — never on "pending", never on a red
    check, never on the assumption that it will pass (the token bypasses
    branch protection, so this rule is the protection). Low-risk worker PRs
    merge themselves (see *Auto-merge* below); everything else waits for
    Jordan. Never force-push. Never edit a branch that has a human commit on
    it (open a new branch instead).

## Working from the backlog (scheduled sessions)

Work items are GitHub Issues. Only take an issue labeled **`ready`**; take the
oldest one that is not already referenced by an open PR — unless the run's
own instructions name a specific issue, in which case take that one. Then:

1. Comment on the issue: "Starting — plan: …" (two or three lines).
2. Branch from `main`, implement, add or update tests, update
   `docs/architecture.md` if the design changed.
3. Before pushing, `git fetch origin && git merge origin/main` (never
   rebase or force-push): if that conflicts, resolve it yourself, re-run the
   gate, and say so in the PR. Then run the lint+test gate. Push. Open a PR that references the issue
   (`Closes #N`), with a short description of what changed and how it was
   verified. Draft PR if anything is unfinished.
4. Comment on the issue with the PR link and any open questions.
5. **Auto-merge, if the PR qualifies** (decided by Jordan, Dec 19 2026). A
   worker PR qualifies when **all** hold: it closes an issue labeled
   `ready`; it is not a draft; no file it changes is on the risky list
   below; and the `test` check on its head commit is `completed` /
   `success`. Then merge it yourself (`gh api -X PUT
   repos/<repo>/pulls/<n>/merge -f merge_method=merge`), wait for CI first
   (poll the head's check-runs; up to 20 minutes), and append one line to
   the issue comment: "Auto-merged: <paths touched>". Branch protection is
   binding for every token (no admin bypass since Dec 19 2026) and requires
   the branch to be up to date: if the PR's `mergeable_state` is `behind`,
   run `gh api -X PUT repos/<repo>/pulls/<n>/update-branch` (a merge commit
   from `main`, never a rebase), wait for the new head's check to pass, then
   merge; a merge refused with HTTP 405 means a check is missing or the
   branch is behind — never retry around it. If the check is red,
   fix it on the same branch if the cause is yours, otherwise leave the PR
   open and say why. If the PR touches a risky path, leave it open and
   write "Needs Jordan's review: <risky path>" in the PR description's
   first line.

   **Risky list — never auto-merged:** `.github/workflows/**` (what runs in
   production); `config/archetypes/*.yml` (Jordan's rules — the period
   rollover included); `src/mtgmeta/sources/melee/http.py` (politeness
   pacing); `src/mtgmeta/sources/*/fetch.py` and anything that changes the
   bronze layout or R2 prefixes; `pyproject.toml` dependencies;
   `src/mtgmeta/mcp/**` (what Claude Desktop reads); `CLAUDE.md`,
   `docs/ROADMAP.md`; any PR that adds or renames a column in a table the
   MCP tools read (`position_forecast`, `field_forecast`, matchup and
   summary tables) even if no listed path is touched — say so and leave it.
   Everything else (brief and report text, forecast candidates, coverage,
   parsers and discovery with fixture tests, docs, tests) is low-risk.

If you cannot finish, push what you have as a draft PR and say what is left.
If a decision is needed that you can't make from this file, the code or the
issue, **do not guess**: write the question as a comment on the issue, add
the label **`needs-jordan`**, remove `ready`, and stop. Do the preparatory
work first so the question is concrete.

**One issue per session, then stop.** Once the PR is open (and merged, if it
qualified) and the issue has its comment, the session is finished — do not start a second issue even if
time remains. Do not refactor beyond what the issue needs.

When an issue leaves a design choice open and you can make a reasonable call,
make it, state it in the PR description and in `docs/architecture.md`, and
say in the issue comment that it is a choice Jordan may want to reverse. Ask
first (label `needs-jordan`) only when the choice is hard to undo or changes
what other issues assume.

## Planning (scheduled sessions)

When asked to plan: read `docs/ROADMAP.md` (the 1.0 definition and what is
after it), the open issues, the latest Status comment and the latest brief
on the `reports` branch. Then:

- For each roadmap gap with no open issue, and for each issue labeled
  **`idea`**, write one or more issues labeled **`proposed`**, each sized for
  one nightly session and shaped like the existing ones: what, where in the
  code, how to verify, what it must not touch. Link them to the roadmap item
  or the `idea` issue; on the `idea` issue, comment the breakdown and remove
  the `idea` label.
- Mark a proposed issue **`ready`** yourself only when it is small by the
  roadmap's definition (one PR; no new workflow; no change to table schemas
  the MCP tools read; no new external surface; no change to R2 layout).
  Everything else stays `proposed` for Jordan.
- Do not duplicate: search open and recently closed issues first. Do not
  reopen decisions recorded in `docs/architecture.md` or the roadmap.
- Finish with one comment on the Status issue: what you proposed, what you
  marked ready, what needs Jordan's call.

## Health check (scheduled sessions)

When asked to check on the platform:

- Last 24 h of runs for `melee-watcher.yml`, `mtgo-watcher.yml`, `ci.yml`,
  `propose-rules.yml` (`gh api .../actions/workflows/<file>/runs`).
- The `reports` branch: `reports/{coverage,matchups,forecast,archetypes}.txt`
  (`git fetch origin +refs/heads/reports:refs/remotes/origin/reports`).
- Open bot PRs on `archetype-proposals`.
- The open **`outage`** issue, if any (the repair ledger, below): which step,
  since when, attempts so far, whether the breaker has tripped.

Post one comment on the standing issue titled **"Status"** (create it if
missing): green/red per workflow, anything that failed and why (read the
log), counts from the reports, the chosen forecast model and any flip, the
PRs that **auto-merged** since the previous Status comment (number, title,
paths — Jordan reads this digest instead of each PR), the PRs waiting for
his review, and what needs Jordan. If nothing is wrong, one line. A transient network
timeout that the next run recovered from is not a problem; a run that failed
twice in a row is.

## Repair (scheduled sessions)

The sources change under us (Melee rewrote its search twice in Nov–Dec 2026
and the platform was dark for three weeks, then a week). Decided by Jordan,
Dec 29 2026: when a watcher breaks, a scheduled **repair** session fixes it
without waiting for him, inside the limits below. It fires every 6 hours; the
check is cheap and almost always ends in seconds.

**1. Is there an outage?** For `melee-watcher.yml` and `mtgo-watcher.yml`,
read the last two *completed* runs (`gh api .../actions/workflows/<file>/runs`;
a run still `in_progress` does not count). An outage is both runs `failure`
at the **same step**. One failure, or two at different steps, is not (the
health check will mention it). If there is no outage and no open `outage`
issue, stop with one line. If there is no outage but an `outage` issue is
open, the platform recovered: comment the green run on the issue, close it,
and stop.

**2. Is it ours to fix?** Repair only when the failing step talks to a source
or runs our code: *Discover recent events*, *Update watchlist*, *Fetch new
events*, the MTGO fetch, or a build step whose traceback is in `src/mtgmeta`.
A failed *Install*, *Pull … from R2*, *Check R2 is writable* or `rclone` step
is infrastructure (apt, secrets, Cloudflare): open the ledger, say what the
log shows, label it `needs-jordan`, notify, and stop. Never repair those.

**3. The ledger.** One open issue labeled **`outage`**, titled
`Outage: <workflow> — <step> (since <first failure date>)`. Create it on the
first attempt; on every later firing read it first and continue from what it
records, never from zero. Each attempt appends one comment: what the log and
the capture showed, what was tried, the PR, the result. The ledger is also
where the breaker state lives (below).

**4. The breaker — when to stop trying.** Do not attempt a repair when any of
these hold; instead write why on the ledger, label it `needs-jordan`, notify
Jordan once, and on later firings only do step 1 (close the ledger if it
recovers) until he removes `needs-jordan`:

- three repair attempts (three firings that pushed a fix) have not produced
  a green run;
- the first failure is more than **72 hours** old;
- the diagnosis says there is nothing in our code to fix: the source's *own*
  client fails too in the hub capture, the site answers 403/429, a bot
  challenge or a login wall, DNS or TLS fails, or the page is gone;
- the fix would need a risky path (`sources/melee/http.py`, the workflows,
  bronze/R2 layout, a new dependency): open the PR with "Needs Jordan's
  review" as its first line and stop there.

That is the cap: at most three sessions per outage, then a human. A source
that dies is reported once and left alone.

**5. One attempt** (one firing; it may push up to two fix PRs if the first
exposes a second change, as Dec 29 did):

1. Read the failed step's log (`gh api repos/<repo>/actions/jobs/<job_id>/logs`).
   Discovery logs `search page state at failure` and `core SignalR capture at
   failure`: the page's own hub calls with their arguments and outcomes, the
   messages it received, and ours beside them. Diff the two.
2. Reproduce on a runner — a dev session cannot reach the sources — with the
   manual probes, dispatched on `main` (`gh api -X POST
   repos/<repo>/actions/workflows/<file>/dispatches -f ref=main`):
   `melee-discovery-probe.yml` for discovery or the watchlist,
   `melee-probe.yml` with a small finished tournament id for the fetch,
   `mtgo-probe.yml` for MTGO. They write nothing to R2.
3. Branch `agent/outage-<ledger issue>-<slug>`; fix; add or extend a fixture
   test from the capture (the fake hub in `tests/test_melee_discovery_browser.py`
   must require the new shape, so the fix is proven offline); update
   `docs/architecture.md`; the lint+test gate; PR referencing the ledger.
4. Merge exactly as the worker's step 5 does — `test` completed/success on
   the head, branch up to date, no risky path — then run the probe on `main`
   again to prove it live.
5. **Backfill and verify.** Dispatch the watcher (`melee-watcher.yml` with
   `since` = the day before the last green run when the outage is older than
   12 days — discovery looks back 14 — else default; MTGO needs no input, its
   month index covers the gap). Wait for it (poll the run; up to 60 minutes).
   Green through the failed step: comment "Recovered" with the run number,
   close the ledger, notify. Red at the same step: record what the new log
   says; a second PR is allowed only if the log names a different cause;
   otherwise the attempt is over.
6. End with one line on the ledger: what would have made this outage faster
   to diagnose. If it is code (a capture that was missing, a message not
   logged), open it as a `proposed` issue; that is how the capture earns its
   keep.

**Never, whatever the outage:** lower `MELEE_REQUEST_INTERVAL`, add parallel
fetching, bypass `PoliteClient`, retry through a 429, write to R2 from the
session, merge a risky-path PR, force-push, or edit a branch with a human
commit. The worker's two-open-PRs brake does not apply to repair sessions;
a repair PR left open for Jordan still counts toward it, which is intended.

## How to reach Jordan

Comments on the relevant issue, or the "Status" issue. Keep questions
concrete: what you found, the options, what you'd pick and why. He reads
PRs in the morning (US Eastern); don't expect same-session answers.

## Context worth knowing

- Paper Modern data is bursty (large events cluster at the end of RCQ
  seasons); MTGO is daily. The forecast exists to bridge the gaps.
- Jordan is a data engineer and plays Modern; he is not a statistician.
  Explain any modeling term the first time it appears (log-loss, EWMA, TVD).
- Design decisions already made (don't relitigate without a reason): one
  matchup matrix with a `source` column, not separate paper/online matrices;
  MTGO lists never count toward meta share; rules-based classification, not
  clustering; model choice by backtest, never hand-picked.
