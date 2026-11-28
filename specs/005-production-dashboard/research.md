# Research and Design Decisions: Production Dashboard

Findings from reading the baseline (`05fadf4`) before any design. Each ends in a decision.

## R1. The project list and board routes are not in the repository (defect in the baseline)

`.gitignore` line 32 is `projects/`, meant for local project folders. It also matches `studio/src/app/api/projects/`. `git check-ignore` confirms it, and `git ls-files studio/src/app/api` lists nine routes, none of them `projects`. The files `api/projects/route.ts` and `api/projects/[id]/route.ts` exist only in the owner's working folder. A fresh clone, PR #1 and this worktree do not have them, so the home and every board would fail to load there.

**Decision**: this feature needs both routes, so its first task restores them and narrows the ignore rule to `/projects/` at the repository root. Because the same defect is in Feature 003's PR, the owner should decide whether to fix it there first. If it is fixed on the baseline, this branch takes it from there and drops its own copy. Nothing is changed on another branch by this feature.

## R2. What status can be grounded

| Mockup | In the database | Decision |
|---|---|---|
| In Production | shots and stage approvals exist | Derived: has shots, not completed, no error, no warning |
| In Review | plates or clips `*_ready`, art direction `in_review` | Derived, named "Needs review" |
| On Hold | nothing | Not built. No filter |
| Completed | `stage_approval` final with `approved_at` | Derived |
| (none) | failed jobs, blocked critiques | Added: "Blocked", because the brief asks for blocked work to be visible first |

## R3. Stages and their authority

| Stage | Authority | States it can take |
|---|---|---|
| Brief | Feature 004 `creative_brief` (absent at baseline) | unavailable, not_started, in_progress, waiting, complete |
| Art | `art_direction` rows, read through the existing `artDirectionOf` | not_used, in_progress (draft), waiting (in review), complete (approved), blocked is not used |
| Storyboard | shots exist; `stage_approval` storyboard | not_started, waiting (drafted, not approved), complete |
| Plates | shot states; `stage_approval` plates; art `required` | not_started, blocked (waits for art, or a failed request), in_progress, waiting, complete |
| Clips | shot states; `render_job`; `stage_approval` clips | not_started, in_progress, blocked (failed), waiting, complete |
| Final | `stage_approval` final; `delivery` | not_started, in_progress (finish job), waiting, complete |

A stage is `complete` only from an approval row with `approved_at`, or for Art from an approved version. Counts of approved shots alone never make a stage complete: that matches the engine's gates.

Art is `not_used` when the project has no Bible. The engine requires one only when the latest version is a full profile and unapproved, which already surfaces as `required`.

## R4. Artwork

There is no artwork field. Candidates that exist: `delivery.cover_path` (made by finish), the active plate of the first shot (today's hero), character reference images. **Decision**: cover, then first active plate, then a title panel. Reference images are of characters, not of the film, so they are not used.

## R5. Length and format

`project.segment_start` and `segment_end` give the length of the cut. `aspect` gives the format. `mode` and `visual_look` are slugs with display names in `/api/modes`. The mockup's "Music Film" label is not data. **Decision**: show aspect, length as m:ss when both segment values exist, and the mode name when set.

## R6. Activity

`change_event` has `at`, `entity`, `entity_id`, `kind`, `actor` and no project id or description. Attributing it means joining every entity type to its project, deletes cannot be attributed at all, and a row says only that something changed. **Decision**: Recent Activity is built from rows that already carry a meaning and a timestamp: `stage_approval.approved_at`, `art_direction.created_at` and `approved_at`, `review_note.at`, `render_job.ended_at` with its state, `critique.created_at`, and the project's `created_at`. `change_event` stays the live update signal only. An activity table is out of scope.

## R7. Deep links

The workspace keeps the view in `localStorage` (`mb.view`) and the selected shot in component state. Nothing in the URL selects a view or a shot, so "resume at the right step" cannot be a link today. **Decision**: read `view` and `shot` from the query string once on load. `shot` is the shot number, which is what the creator sees and what the engine's commands take. Unknown values are ignored. This is the only change to existing workspace behaviour.

## R8. Where the logic lives

**Decision**: `studio/src/lib/production.ts`, pure functions from a plain read model to `Production`, `Stage[]`, `AttentionItem[]` and an activity list. `data.ts` gains `productions()` (aggregate SQL for the home) and reuses `board()` for the Overview. Both feed the same functions through one small normalised input type, so the home and the Overview cannot disagree. Components only render.

Rejected: an engine command `mb dashboard`. It would be the right home if chat needed the same summary, and it would cost a process start per refresh for forty projects. The Studio already reads the database directly for the board; this follows that pattern. If chat later needs it, the pure module is the specification to port.

## R9. Home query cost

`board()` runs about a dozen queries and loads every asset. Calling it per project does not scale. **Decision**: a fixed set of grouped queries for all projects at once: shot state counts, latest job per shot with state, failed plate requests, approvals, art direction rows without bodies, open critiques, delivery, first plate. About nine queries regardless of project count.

## R10. Independence from Feature 004

004 adds migration 0005 and five tables. 005 adds no migration, so the two cannot collide on a migration number. The brief adapter checks `sqlite_master` for `creative_brief` and returns `unavailable` when it is absent. It reads three things when present: `status`, `version`, and from the body the entries with provenance `confirmed` in `intention`, `audience` (aspect `experience`) and `emotion`. Those names are from 004's data model as written on its branch. They are read defensively: an unexpected shape yields status and version only.

Files both features touch: `studio/src/lib/data.ts`, `studio/src/components/board/BoardView.tsx`, `studio/src/components/board/types.ts`, `studio/src/components/board/GateBar.tsx` (004 only), `studio/tests/e2e/serve.sh`. Whichever merges second rebases. 005 keeps its additions in new files where it can (`production.ts`, `components/production/`, `i-dashboard.spec.ts`) to keep that rebase small. 004 states in its own contract that the dashboard is a follow-up, so there is no overlap in scope.

## R11. Mockup against the application

| Mockup | Application | Decision |
|---|---|---|
| Left navigation rail with Templates, Assets | Top bar only; no such screens | Not built |
| Purple palette | Studio tokens (`accent`, `s1` to `s3`, `ok`, `warn`, `bad`) | Use the tokens |
| "Music Film · 4:32" | No type field | Aspect, length, mode |
| On Hold filter | No such state | Not built |
| Grid and list toggle | Grid only today | Grid only |
| "Completed · 2 days ago" | `stage_approval.approved_at` | Built |
| Overflow menu on cards | No project-level actions exist (no delete, no archive) | Not built |
| Overview "Visual Style: cinematic, natural light" | Bible body, when one exists | From the Bible's own fields, else omitted |
| "View all activity" | No log | Not built |
| Stage order Brief, Art, Story, Plates, Clips, Final | Engine: storyboard gate first; art gates plates | Mockup order kept as a display order (A3) |

## R12. Testing approach

Unit tests carry the weight: `production.ts` is pure, so every state in R2 and R3 and every attention source is a table-driven case with a hand-written expected value. Browser tests cover what only a browser can: the home renders seeded projects, Resume lands on the right view and shot, Overview is the default, Grid, Story and Art still work, and the layout holds at 360 px. The existing perf test pattern (`f-perf.spec.ts`) is extended for SC-005.
