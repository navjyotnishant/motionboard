# Implementation Plan: Production Dashboard

**Branch**: `005-production-dashboard` | **Date**: 2026-11-28 | **Spec**: [spec.md](spec.md)

**Baseline**: `05fadf494a47c1fee2aa786f60bf3306253e512d` (Feature 003 head), separate worktree at `../motionboard-005`.

## Summary

Replace the project grid with a Production Dashboard and add an Overview tab to the workspace. Both are views over one pure module, `studio/src/lib/production.ts`, which turns existing database rows into a status, six stage states, a list of attention items and a next action. Resume Production is a link built from the first attention item; the workspace learns to read `view` and `shot` from its URL so that link can land on a shot. No engine change, no migration, no stored dashboard state.

## Technical Context

**Language/Version**: TypeScript 5, React 19, Next.js 16 (Studio). No Python changes.

**Primary Dependencies**: none added. better-sqlite3 (reads), zod, Tailwind tokens already in the Studio.

**Storage**: the engine's SQLite database, read only from this feature.

**Testing**: Vitest (pure module), Playwright (two screens, deep links, regression of Grid, Story, Art), `tsc --noEmit`, `next build`. The engine suite is run once to confirm nothing moved (expected: no engine diff).

**Target Platform**: localhost Studio on the creator's Mac.

**Performance Goals**: home ready under 1 s with 40 projects (SC-005), fixed query count.

**Constraints**: no second source of truth; no percentages; works without Feature 004; Grid, Story and Art unchanged.

**Scale/Scope**: about 1 new library module, 6 components, 2 routes changed, 1 workspace file touched, 2 test files.

## Constitution Check

| Principle | Result |
|---|---|
| I. Storyboard first | Unaffected. The dashboard starts no generation |
| II. Local first, free | No model, no network, no cost |
| III. Never crash the machine | Guard stops are shown with their stored reason; nothing is queued from the dashboard |
| IV. No bundled weights | Unaffected |
| V. Review gates | The dashboard links to gates. It contains no approve, revoke or discard control |
| VI. Honest verification | Seven explicit stage states; unknown is shown as unknown; no percentage |
| VII. Simple and portable | No schema change; export and import untouched |
| VIII. One source of truth | Read model only; chat changes appear through the existing event stream |

No violations. Complexity Tracking is empty.

## Project Structure

### Documentation (this feature)

```text
specs/005-production-dashboard/
├── spec.md
├── research.md
├── plan.md
├── data-model.md
├── contracts/studio.md
├── checklists/requirements.md
├── quickstart.md
└── tasks.md
```

### Source Code (repository root)

```text
.gitignore                                   # T001 only: projects/ becomes /projects/
studio/src/
├── app/
│   ├── page.tsx                             # Production Dashboard
│   └── api/projects/route.ts, [id]/route.ts # restored (R1), then extended
├── lib/
│   ├── production.ts                        # NEW: facts to stages, attention, status, next, activity
│   └── data.ts                              # productions(), facts from board(), briefFacts()
├── components/
│   ├── production/                          # NEW: ProductionHome, ProjectCard, StageLine, AttentionList,
│   │                                        #      Overview, StatusBadge
│   ├── board/BoardView.tsx                  # fourth tab, view and shot from the URL
│   ├── board/types.ts                       # Board gains overview
│   └── bin/ProjectBin.tsx                   # removed
└── tests/
    ├── unit/production.test.ts              # NEW
    └── e2e/i-dashboard.spec.ts, serve.sh    # NEW spec; seeds three more projects
```

**Structure Decision**: Studio only. The derivation is a pure library so it is unit tested without a browser and cannot drift between the two screens.

## Phases

1. **Foundation** (blocks everything): restore the two routes (R1); `ProductionFacts`, stage rules, attention rules, status and next action in `production.ts`, test first.
2. **P1 Production Home** (US1, US2): `productions()` aggregates, the route, cards, filters, sort, live updates, deep links in the workspace.
3. **P2 Project Overview** (US3): the tab, six sections, activity.
4. **P3 Shared attention** (US4): the list on the Overview and the summary on the card from the same items; count parity test.
5. **P4 Brief integration** (US5): the adapter and the Creative Foundation states, tested against both schemas.
6. **Polish and acceptance**: responsive pass, keyboard pass, perf test, full runs, diff review.

P3 is mostly proven in Phase 1 because the items are computed there; its phase is the two presentations and the parity test.

## Dependencies on other work

- **Baseline defect R1** must be resolved one way or the other before P1 can run in a clean checkout. This plan resolves it inside the branch unless the owner fixes the baseline first.
- **Feature 004**: none at build or test time. After both exist, one rebase touches `data.ts`, `BoardView.tsx`, `types.ts` and `serve.sh` (research R10). P4's second test run needs a database with 004's tables; it is built by a fixture SQL file in this feature's tests, not by 004's code, so the test does not need 004's branch.

## Risks

| Risk | Mitigation |
|---|---|
| A stage rule disagrees with an engine gate | Rules quote the gate conditions in `GateBar.reasons` and the engine's approve checks; a unit case per rule; the gate bar stays the authority and the only place to approve |
| Default tab change surprises existing users | A saved view still wins (A4); only a browser with nothing saved sees Overview first |
| Deep link selects the wrong shot after a re-order | `shot` is the shot number at link time; links are built at render from current data, so they are stale only across an edit, where the fallback is no selection |
| 004's brief body shape changes | One adapter, defensive read, falls back to status and version |
| Home query cost grows | Grouped queries, perf test with 40 projects |
| Mockup expectations (rail, On Hold, list view) | Listed as differences for review before any code (research R11) |

## Complexity Tracking

None.
