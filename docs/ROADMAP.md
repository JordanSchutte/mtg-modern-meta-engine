# Roadmap

What "1.0" means, what is left to get there, and what is deliberately after
it. The planning agent reads this to propose work; Jordan edits it to change
direction. Work items themselves live in GitHub Issues (see CLAUDE.md).

## Who it is for

First, a public demonstration of the stack, built for a problem Jordan
cares about; second, a tool for a small testing team (and possibly a
Riftbound equivalent later). Code and outputs are both public: the
forecasts, briefs and matrix on the `reports` branch and in run summaries
are fine where they are. If a team ever needs exclusivity, that is a
post-1.0 change, not a 1.0 requirement.

## 1.0 definition

Someone on the team, on a Thursday, see what next
weekend's paper field is forecast to be, which decks are best positioned
against it and why, and how well past forecasts did — and the platform keeps
itself running and reporting without anyone touching it.

### Done

- Melee and MTGO ingestion, append-only bronze in R2, daily watchers
- Silver/gold in DuckDB Parquet; rules-based archetype classification with
  weekly proposal PRs
- Matchup matrix from paper Swiss pairings (with same-75 imputation) and MTGO
  top-8 brackets, one matrix with a `source` column
- Backtested field forecast (paper/MTGO blends; results-weighted MTGO
  candidates), position against the forecast field
- MCP server for Claude Desktop; weekly written brief
- CI, branch protection, nightly backlog worker, morning health check
- Coverage flags (#7): events whose lists never published, and the
  "most recent paper week with ≥150 lists" indicator
- Format-period rollover: runbook and `new_period.py` tests (#33), exercised
  for the Nov 30 2026 B&R (#48, `modern-2026-11-30.yml`; Broodscale Combo
  rule dropped by hand)
- Docs current: architecture.md describes what runs (#32)
- Saturation share (#31): for each positioned deck, the share of the field
  at which it stops being favored if the field adapts one for one — every
  point of share the deck gains above its forecast share comes out of a
  proportional slice of the rest of the field and goes to the decks that beat
  it (split by share × margin over 50%); the smallest *s* on a 1-point grid
  where expected WR ≤ 50%, "> 100%" if never. `saturation_share` on
  `position_forecast`, "favored up to ~34%" in `recommend()` and the brief.
  (Decided Dec 17: the Nov 26 "tilt" definition had no finite answer.)

### Remaining for 1.0

1. **Out-of-sample scoring.** Keep every forecast on record (#9) and, once a
   paper weekend's lists land, score the forecast that was made for it
   (log-loss and TVD, same as the backtest) and show the running record in
   the brief. Until one real weekend has been forecast and scored, the
   headline claim is untested.
2. ~~Private outputs~~ — decided against (Nov 26): outputs stay public.
3. **A page to look at.** An HTML report built each run from gold (brief,
   forecast field, position table, matrix heatmap), committed to the
   `reports` branch beside the markdown brief. Hosting it (GitHub Pages) is
   after 1.0.
4. ~~Saturation share~~ — done (#31, one-for-one switch; see Done).
8. Ops: gzip bronze pages when the bucket passes ~5 GB. (The `mtgmeta-local`
   R2 token has been rotated — done.)

## After 1.0

- Flex-slot tuning: split each archetype into core and flex slots and score
  flex choices against the forecast field (personal to the deck you play).
- Hosted page: the HTML report on GitHub Pages from the `reports` branch.
- Exclusive outputs for a team, if it ever matters: reports to R2 only plus
  a page behind access control.
- MTGO result-weight tuning by backtest once ≥10 paper weeks are scored (#10).
- Metagame-equilibrium solve (the field where no deck has an edge) if the
  tool ever gets a public audience.
- MTGO Preliminaries and Showcase events if they publish separately.

## How the planner uses this

Weekly, the planning agent compares this file, the open issues, the Status
thread and the latest brief, and opens `proposed` issues for gaps — each
small enough for one nightly session. It may mark an issue `ready` itself
when it is **small**: one PR, no new workflow, no change to table schemas
the MCP tools read, no new external surface, no change to R2 layout.
Anything larger stays `proposed` until Jordan promotes it. Ideas from Jordan
arrive as issues labeled `idea`; the planner breaks them into `proposed`
items and links them back.
