# Acceptance Checklist: Production Dashboard

**Purpose**: what must be true before this feature is called done. Each line is checked against a test or a named manual step.

**Created**: 2026-11-28

## Specification quality

- [x] Every requirement names its data source or says the thing is not built
- [x] No requirement needs Feature 004 to be merged
- [x] Differences from the mockup are listed with a decision (research R11)
- [ ] Owner has reviewed assumptions A1 to A6 and the R1 decision

## Grounded in real state

- [ ] Cards render from project rows; no sample or constant value on screen (SC-007)
- [ ] A project with no shots, no artwork and no analysis renders safely
- [ ] Stage states equal hand-worked values for every fixture (SC-001)
- [ ] A missing approval is never shown as complete
- [ ] No percentage appears anywhere
- [ ] No zero counter and no placeholder alert

## Resume Production

- [ ] Plates to review: opens Grid on the first such shot, panel open
- [ ] Failed render: opens the failed shot with the reason visible
- [ ] Art direction in review: opens Art
- [ ] Stage ready to approve: opens Overview; approval stays on the gate bar
- [ ] Nothing pending: opens Overview
- [ ] Completed film: button reads Open Project
- [ ] A stale shot number in a link opens the project without error

## Project Overview

- [ ] Overview is the first tab and the default in a fresh browser
- [ ] A saved view still wins; a view in the URL wins over both
- [ ] Grid, Story and Art pass their existing tests unchanged
- [ ] Shortcuts do not fire on Overview
- [ ] Art Direction section matches the Art view's status and version
- [ ] Every pipeline stage opens its existing workflow
- [ ] Recent Activity shows only stored timestamps, or says there is none

## Attention

- [ ] Home count equals Overview errors plus warnings (SC-003)
- [ ] Errors first, then warnings, then information
- [ ] Each item links to the correct project, shot or stage
- [ ] An item disappears when its cause is fixed, with no reload
- [ ] No item offers an approving or destructive action
- [ ] Severity is readable without colour

## Creative brief

- [ ] No brief table: "not available", nothing fails (baseline schema)
- [ ] Table, no brief: "No creative brief yet"
- [ ] Draft with inferred entries only: no intention text shown
- [ ] Approved brief: confirmed entries only
- [ ] Suites pass with and without 004's tables (SC-004)

## Quality

- [ ] Loading, empty and error states on the home and each section
- [ ] Keyboard reaches every action; focus is visible
- [ ] No horizontal scroll at 360 px
- [ ] Home under 1 s with 40 projects (SC-005)
- [ ] `tsc --noEmit`, Vitest, `next build`, Playwright pass; engine suite unchanged
- [ ] Anything not run is reported with the reason

## Boundaries

- [ ] No migration, table, column or engine command added
- [ ] Feature 004's branch, worktree and spec untouched
- [ ] No commit, push, merge or PR without the owner's approval
