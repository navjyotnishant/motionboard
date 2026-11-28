---
description: "Task list for the Production Dashboard"
---

# Tasks: Production Dashboard

**Input**: Design documents from `/specs/005-production-dashboard/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/studio.md

**Tests**: required by the brief. Vitest, Playwright, `tsc --noEmit`, `next build`; the engine suite once, unchanged.

**Status**: Implemented on 2026-11-28 after the owner's go-ahead, except T022 and T024 (partly done, see As built). `tsc --noEmit` clean; Vitest 44 pass (23 new in `production.test.ts`); `next build` passes; Playwright 17 pass (9 new in `i-dashboard.spec.ts`), on four of five full runs; the fifth had one `c-queue` failure, see As built. No engine file changed, so the engine suite was not rerun on this branch. Nothing is committed.

## Format: `[ID] [P?] [Story] Description`

`[P]` can run in parallel with its neighbours (different files, no dependency).

## Phase 1: Foundation (blocks all stories)

- [x] T001 Resolve research R1: change `.gitignore` `projects/` to `/projects/`; add `studio/src/app/api/projects/route.ts` and `[id]/route.ts` as they are at the baseline. Skip if the owner has fixed the baseline; then rebase onto it instead
- [x] T002 Types in `studio/src/lib/production.ts`: `ProductionFacts`, `BriefFacts`, `Stage`, `AttentionItem`, `Production`, `Activity` (data-model.md)
- [x] T003 Test first, `studio/tests/unit/production.test.ts`: a facts builder and one table-driven case per row of the stage table and the attention table, each with a hand-written expectation; ordering, grouping, no double counting, status precedence, next action, resume target (SC-001, SC-003)
- [x] T004 Implement `stages()`, `attention()`, `status()`, `next()`, `production()` in `production.ts` until T003 passes (FR-001 to FR-005, FR-024 to FR-027)

## Phase 2: Production Home (US1, US2) P1

- [x] T005 `productions()` in `studio/src/lib/data.ts`: grouped queries for all projects (research R9), artwork rule (FR-008), facts per project, `briefFacts` stubbed to unavailable until T019 (depends on T004)
- [x] T006 `GET /api/projects` returns `Production[]` (contracts/studio.md) (depends on T001, T005)
- [x] T007 [P] `StatusBadge` and `StageLine` in `studio/src/components/production/` with text alternatives (FR-028, FR-034)
- [x] T008 `ProjectCard`: artwork or title panel, metadata, status, stage line, count only when above zero, next action, Resume Production or Open Project (FR-007, FR-012) (depends on T007)
- [x] T009 `ProductionHome`: header, filters with counts, sort, grid, loading, empty and error states, live reload from events; `app/page.tsx` uses it; remove `ProjectBin.tsx` (FR-006, FR-009, FR-010, FR-013, FR-033)
- [x] T010 Deep links in `studio/src/components/board/BoardView.tsx`: read `view` and `shot` once on load, select and open the shot, ignore invalid values, leave the saved preference alone (FR-014 to FR-016)
- [x] T011 Seed three projects in `studio/tests/e2e/serve.sh`: plates waiting for review; a failed clip job; final approved. Use engine commands and the stub backend only
- [x] T012 `studio/tests/e2e/i-dashboard.spec.ts` part 1: cards show the seeded states and counts; no counter on a clean project; filters and sort; Resume lands on the right view and shot for each seeded kind; Open Project on the completed film; a chat change updates a card without reload; 360 px wide has no horizontal scroll (SC-002, SC-006)

**Checkpoint**: the home is usable alone. Stop and show it.

## Phase 3: Project Overview (US3) P2

- [x] T013 `overview` on the board response: facts from the rows `board()` already loads, latest jobs, delivery, chosen concept; `activity()` in `production.ts` with unit cases (FR-022, FR-023) (depends on T004)
- [x] T014 `Overview` component: Film Identity, Art Direction (reusing `statusOf` and `palette`), Production Pipeline as stage links, Recent Activity; section loading, empty and error states (FR-018 to FR-023, FR-033)
- [x] T015 Fourth tab in `BoardView.tsx`: order Overview, Grid, Story, Art; default Overview only when nothing is saved and the URL names no view; shortcuts inactive on Overview; Grid, Story and Art code paths untouched (FR-017)
- [x] T016 Browser tests part 2: Overview is the default in a fresh browser; a saved view still wins; each section shows seeded state; each stage link opens its view; existing specs a to g pass (update only a selector that names the old "Projects" heading)

## Phase 4: Shared attention (US4) P2

- [x] T017 `AttentionList`: full form on the Overview (title, shot or stage, reason, severity, link), summary form on the card; no action other than navigation (FR-024, FR-028, FR-029)
- [x] T018 Parity test: for every seeded project the card's count equals the Overview's error plus warning items and the card's next action is the first item (SC-003); an item disappears when its cause is fixed from chat

## Phase 5: Creative brief integration (US5) P3

- [x] T019 `briefFacts()` in `data.ts`: table detection, status, version, confirmed entries only, defensive read (FR-030, FR-031)
- [x] T020 Creative Foundation section with its four states; Brief stage states; `brief_review` attention item (US5 scenarios)
- [x] T021 Tests: unit cases for the adapter over both shapes; a fixture SQL file that adds 004's `creative_brief` table and rows to a copy of the test database; the feature's suites pass with and without it (SC-004, FR-032)

## Phase 6: Polish and acceptance

- [ ] T022 [P] Keyboard and focus pass on both screens; screen reader text for stage lines and badges (FR-034)
- [x] T023 [P] Perf test: 40 projects, one with 80 shots, home ready under 1 s, query count fixed (SC-005)
- [ ] T024 `quickstart.md` walked through by hand on the test database; screenshots of both screens for the review
- [x] T025 Full runs recorded here: `tsc --noEmit`, Vitest, `next build`, Playwright, engine `ruff` and `pytest` (no engine diff expected)
- [x] T026 Diff review against the spec and constitution; confirm no constant, sample or guessed value reaches the screen (SC-007); report anything not run and why. No commit, push or PR without the owner's word

## Dependencies

- T001 before T006. T002 before T003 before T004. T004 before T005, T013.
- Phase 2 before Phases 3 and 4 (they reuse `StageLine` and the facts). Phase 5 needs only Phase 1 and T014.
- T010 before any Resume test in T012.
- Feature 004: no task depends on it.

## Parallel opportunities

T007 with T005. T022 with T023. Phase 5 with Phase 4 once T014 exists.

## MVP

Phases 1 and 2: the dashboard with grounded status and correct Resume links. Everything after adds a front page per film.

## As built

- **T001**: `.gitignore` now ignores `/projects/` at the root only; the two `api/projects` routes are added to this branch. The same defect is still in the Feature 003 and 004 branches.
- **T007, T017**: `StatusBadge`, `StageLine` and `AttentionList` live in one file, `components/production/parts.tsx`. `ProjectCard` is in `ProductionHome.tsx`.
- **T010, T015**: the Overview hides the film strip, timeline and shot panel, and passes no shortcut handlers. Choosing a tab removes `view` and `shot` from the URL so a reload keeps the creator's choice.
- **Default tab side effects**: `StartFlow` now opens a newly drafted board at `?view=grid`, and the test helper `openBoard` and `f-perf.spec.ts` name `?view=grid`. Without that they would land on the Overview. No other existing test changed.
- **T011**: the three seeded films are built with engine commands up to stub clips. A failed render and an approved final stage are then set with SQL in the throwaway test database, because the stub backend cannot fail a render and finishing needs the real finishing tools.
- **T019 to T021**: the adapter is tested in the browser suite against a `creative_brief` table created from Feature 004's migration text and dropped again, not with a separate SQL fixture file or unit cases (the adapter needs a database).
- **T022**: tab order, focus and screen reader text for stage lines are tested. A full manual screen reader pass was not done.
- **T023**: 40 films list in about 10 ms and the page is ready in under 100 ms on the development Mac. The query count is fixed at eleven, whatever the number of films.
- **T024**: screenshots are in `screenshots/`. The quickstart was not walked by hand; the browser suite covers its steps. Its `project-review` file name is correct.
- **Card layout**: the attention line and "Next:" are on separate lines, so neither is cut on a narrow card.
- **`c-queue` (existing test)**: passed 4 of 5 full runs on this branch. The one failure saw 1 of 4 clips ready after 60 s; the next runs passed with no change. Not caused by a dashboard read as far as found; recorded as an open flake.

## Rebased onto Feature 004 (2026-11-28)

On a local branch `005-on-004`. Conflicts in `studio/src/lib/data.ts`, `tests/e2e/serve.sh` and `tests/unit/art.test.ts` were both sides adding fields or seed steps; both are kept. With 004's tables present, a film without a brief shows its Brief stage as "not used" and the Creative Foundation section as "No creative brief yet". The brief browser test now writes rows into the real `creative_brief` table. The table-absent check covers only the dashboard's own adapter, because the Studio requires schema 5 since 004. Combined runs: `tsc` clean, Vitest 76, `next build`, Playwright 24 (both features' specs).
