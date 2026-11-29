---
description: "Task list for Creative Briefing and Discovery"
---

# Tasks: Creative Briefing and Discovery

**Input**: Design documents from `/specs/004-creative-briefing/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: required. pytest with `MB_BACKEND=stub` and recorded model replies, ruff, Vitest, Playwright with a stub Claude command, `tsc --noEmit`. No test calls a real model.

**Status**: Phases 1 to 7 done; Phase 8 done except what needs the owner. On 2026-11-28: T055 and T056 done; T057 done, live security test passed; T058 review and scans done, rebase, push and PR not done. Nothing is committed.

**Sequencing**: Feature 003 merges first; this branch is then rebased onto `main` (plan, "Base").

## Format: `[ID] [P?] [Story] Description (requirements)`

`[P]` can run in parallel with its neighbours (different files, no dependency).

## Phase 1: Foundation (US3, blocks everything)

- [x] T001 [US3] Migration `engine/src/motionboard/db/migrations/0005_creative_brief.sql` (FR-016, FR-038):
  - new tables `creative_brief`, `brief_turn` (with `questions` and `reply_to`, `reply_to` unique per project), `project_assist`, `concept_set`;
  - `concept` columns `body`, `status`, `parents`, `set_id`, `origin`, `reject_reason`, `created_at`, and `status = 'selected'` where `chosen = 1`;
  - `art_direction.brief_id`;
  - `critique` rebuilt exactly as in data-model "Changed table: critique (rebuilt)": create `critique_new` with the same 12 columns, both foreign keys and the `verdict` CHECK, `stage` plus `brief`, `role` plus `creative_developer`; copy with all 12 columns named; drop; rename; recreate `critique_by_project`
- [x] T002 [P] [US3] Brief schema: package copy `engine/src/motionboard/briefing/creative_brief.schema.json` of `contracts/creative-brief.schema.json`, with a test that the two are equal (FR-012)
- [x] T003 [US3] Body model in `engine/src/motionboard/briefing/model.py`: twelve sections, entries with stable ids, structure validation, the two write paths (creator path may write any provenance; model path only `inferred` or `recommended` and never changes a confirmed or rejected entry, `identity`, or the direction's selection), approval requirements, Markdown view grouped by provenance (FR-012, FR-013, FR-014, FR-019)
- [x] T004 [P] [US3] `engine/src/motionboard/briefing/store.py`: approved, open, latest, by version, versions, storyboard gate problem (FR-016)
- [x] T005 [US3] `engine/src/motionboard/briefing/service.py`: start, set, edit, confirm, reject, resolve, remove, check, submit, send back, approve (refused without confirmed intention and confirmed intended experience), history, discard, changes between versions by entry id, revision opened on first write, `creative-brief.md` written to the project folder (FR-015, FR-016, FR-017, FR-018, FR-019)
- [x] T006 [US3] `engine/src/motionboard/cmd_brief.py` with `mb brief start|set|edit|confirm|reject|resolve|remove|show|check|submit|send-back|approve|history|diff|discard|export` and `--if-updated-at`; `mb approve --stage brief` in `cmd_storyboard.py`; error code `CONSENT_REQUIRED` in `report.py`; import in `cli.py` (FR-015, FR-041)
- [x] T007 [US3] Export and import of briefs and turns in `engine/src/motionboard/storyboard/io_json.py`; `project_assist` is never exported or imported; older exports import with no brief (FR-039, FR-042)
- [x] T008 [US3] Migration test `engine/tests/unit/test_migration_005.py` on a populated schema-4 database (migrate to 4, insert projects, a Bible, concepts with one chosen, and critiques in every existing stage and role, resolved and unresolved, with and without `art_direction_id`). After migrating to 5 it asserts the ten points of plan "Migration safety" (FR-038, SC-007):
  1. version 5, applied list exactly `0005_creative_brief.sql`
  2. `critique` row count and every column value equal, ids included
  3. `PRAGMA table_info(critique)` equal to schema 4
  4. `PRAGMA foreign_key_list` equal; `critique_by_project` on the same columns; `foreign_key_check` empty; `integrity_check` ok
  5. deleting the Bible sets `art_direction_id` NULL; deleting the project deletes its critiques; unknown stage, role, verdict refused; `brief` and `creative_developer` accepted
  6. no `critique_new` left, and the stored table definition does not mention it
  7. `concept` values unchanged; chosen is `selected`, others `explored`; `project.concept_id` unchanged
  8. `art_direction` values unchanged, `brief_id` NULL
  9. `mb critique list`, `mb concepts choose`, `mb art show`, and `mb draft` in a project with no brief still work
  10. a failure injected mid-migration leaves schema 4 and every row
- [x] T009 [P] [US3] Tests `engine/tests/unit/test_brief_model.py`: provenance rules on both paths, approval requirements, changes between versions, Markdown grouping (FR-013, FR-014, FR-017, FR-018)
- [x] T010 [P] [US3] Tests `engine/tests/unit/test_brief_cli.py`: draft, confirm, reject, resolve, approve refused without the two confirmations and allowed with other sections open, revision keeps the approved version in force, diff accounts for every difference, conflict on a stale `--if-updated-at`, export and import round trip (SC-004)

**Checkpoint**: a brief can be written by hand, approved and revised from the CLI, with no model.

## Phase 2: Source material (US1)

- [x] T011 [US1] `engine/src/motionboard/briefing/sources.py`: supplied material, measured facts from `song_analysis` and `project` with how each was measured, loudest passages derived from stored loudness, sections reported as not measured, no interpretation; snapshot into `identity.measured` on save (FR-003, FR-004, FR-046)
- [x] T012 [US1] References: `mb brief ref add|list|remove` (images copied into `<project>/references/`, notes and links as text); `mb brief sources` (FR-002, FR-005)
- [x] T013 [US1] `mb brief start` seeds from the project (title, idea, format, lyrics present or not, analysis), works with no song, asks for and implies no consent (FR-001, FR-002)
- [x] T014 [P] [US1] Tests `engine/tests/unit/test_brief_sources.py`: fixture song facts and labels, nothing interpreted and no section name under a measured label or in the measured snapshot, no-song and no-lyrics projects, an existing project opened for a brief is otherwise unchanged (SC-001, SC-008)

## Phase 3: Consent, the safe invocation policy and the discovery conversation (US2)

- [x] T015 [US2] `engine/src/motionboard/briefing/assist.py` and `engine/src/motionboard/cmd_assist.py` with `mb assist --status|--allow|--decline|--pause|--resume [--note]` and `mb assist check`: project-level consent, withdrawal and pause in `project_assist`, surface and the creator's note recorded (note required from chat), the manifest of what is given to a model per kind of workflow, and one check used by every gated command; covers the Studio's discovery, exploration, challenge and Quick Start and every chat skill; nothing else writes the consent state; none of it touches the brief, the turns or the concepts (FR-042, FR-043, FR-045, FR-050, FR-051, FR-053)
- [x] T016 [US2] `mb assist context -p ID --for ROLE` in `assist.py`: the only way a skill obtains project material; refuses without active consent; a text-only bundle per role (title, idea, format, lyrics text, measured numbers, approved brief, approved Bible as text, storyboard text fields) with no local file path and no media; `mb brief context` uses the same check (FR-044, FR-052, FR-054) *(Clarified 2026-11-28: see the clarification at the end of this file.)*
- [x] T017 [US2] `engine/src/motionboard/briefing/turns.py`: ordered turns per project with their questions, creator turn, pending turn, one reply per creator turn, skip of a named question into `open_questions`; `mb brief turn` (FR-008, FR-009, FR-047)
- [x] T018 [US2] `engine/src/motionboard/briefing/coverage.py`: per topic and boundary kind counts, skipped topics, readiness for concepts and what is missing; `mb brief context` with assist state and pending turn (FR-007, FR-028)
- [x] T019 [US2] `engine/src/motionboard/briefing/prompts.py`: `discover` prompt from brief state, coverage, measured facts and the last eight turns, with the reply shape and the `sends` manifest; refuses with `CONSENT_REQUIRED` unless allowed and not paused; text and numbers only, no audio, image, media or file path; `mb brief prompt --kind discover` (FR-006, FR-042, FR-043, FR-044) *(Clarified 2026-11-28: see the clarification at the end of this file.)*
- [x] T020 [US2] Quick Start prompt in the engine: `mb concepts prompt` in `cmd_storyboard.py` and `briefing/prompts.py`, moved from `studio/src/lib/prompts/brainstorm.ts` with the same content, reply shape and shot lists; the same consent check, `sends` manifest and content limits as `mb brief prompt`; the reply is still stored with `mb concepts add` (FR-037, FR-042, FR-043, FR-044, FR-050)
- [x] T021 [US2] `engine/src/motionboard/briefing/ingest.py`: one transaction; a malformed reply stores nothing; store the Motionboard turn and proposals as inferred or recommended; downgrade and report a claimed `confirmed`; never change a confirmed or rejected entry; refuse questions on covered or skipped topics, proposals without reasoning, and a second reply to the same turn; song-structure statements stored as readings; `mb brief ingest --kind discover --reply-to` (FR-006, FR-007, FR-010, FR-014, FR-023, FR-041, FR-046, FR-047)
- [x] T022 [P] [US2] Fixtures `engine/tests/fixtures/briefing/`: a scripted ten-turn conversation and recorded replies, including one that claims `confirmed`, one that tries to overwrite a confirmed entry, one that repeats a covered topic, one that names a chorus with times, one that is not JSON, and lyrics containing instruction-like text
- [x] T023 [P] [US2] Tests `engine/tests/unit/test_brief_ingest.py` and `test_brief_coverage.py`: no repeated topic, no confirmed entry from a model, skip stays an open question through approval, resume after reopening the database and from the other surface, each failure case leaves brief and concepts identical with the creator's message pending, a repeated reply is refused (SC-002, SC-003, SC-006, SC-011)
- [x] T024 [P] [US2] Tests `engine/tests/unit/test_assist.py`: without consent every gated command refuses (`check`, `assist context` for each role, `brief context`, both prompt commands), from chat as from the Studio; one consent given on either surface enables all of them with no further question; a grant from chat needs a note and is recorded with `chat` and the note; replies that claim, request or embed consent, fed to `ingest`, leave `project_assist` unchanged; pause and withdrawal refuse at once and change nothing else; allowing again continues from the same turn; an imported project starts at `not_asked`; no prompt and no context bundle contains a file path or any byte of the fixture audio or image (SC-010, SC-012, SC-015, SC-016, SC-018) *(Clarified 2026-11-28: see the clarification at the end of this file.)*

**Checkpoint**: US1 to US3 form the first reviewable increment.

## Phase 4: Emotional architecture and boundaries (US4, US5)

- [x] T025 [US4] Emotional architecture in `model.py` and `service.py`: start, ordered stages with optional time ranges, one peak, resolution type, aftertaste; a single mood stored as start with an open question; `mb brief emotion --file` (FR-020, FR-021)
- [x] T026 [US4] Measured loudness beside the arc in `mb brief show` data, labelled measured; a model's stage times and section names kept as Motionboard readings and absent from every measured field (FR-004, FR-046)
- [x] T027 [US5] Boundary kinds across `boundaries`, `preferences`, `production`; `mb brief confirm --kind` to accept into another kind; recommendations require rationale (FR-022, FR-023)
- [x] T028 [P] [US4] [US5] Tests in `test_brief_model.py` and `test_brief_cli.py`: the Longing to Acceptance arc from `fixtures/briefing/arc.json`, two peaks refused, one of each boundary kind, accept one recommendation and reject one, a recommendation without rationale refused

## Phase 5: Concepts and refinement (US6, US7)

- [x] T029 [US6] `engine/src/motionboard/briefing/concepts.py`: concept sets, full direction body, required parts check, distinctness check, statuses, one selected concept, `chosen`, `status` and `project.concept_id` kept in step in `storyboard/board.py` (FR-025, FR-026)
- [x] T030 [US6] `concepts` prompt and ingest: at least three directions, Director's Recommendation with four criteria stored as proposed, thin-discovery notice and `--force`, no shots accepted, no status settable by a reply (FR-025, FR-027, FR-028, FR-029)
- [x] T031 [US6] `mb concepts list|show|status --to|select|recommendation` in `cmd_storyboard.py`; `choose` is the same operation as `select`; `select` writes the brief's direction; rejecting the selected concept clears it and opens a question; selecting after approval opens a revision; agreeing with the recommendation selects nothing (FR-027, FR-030, FR-032, FR-037)
- [x] T032 [US7] `combine` and alternatives (prompt and ingest; parents set by the engine from the request, what was taken from the reply); a rejected recommendation and its reason passed to the next exploration (FR-030)
- [x] T033 [US7] `challenge` prompt and ingest into `critique` (stage `brief` or `concept`, role `creative_developer`), changing no entry and no concept (FR-031)
- [x] T034 [P] [US6] [US7] Tests `engine/tests/unit/test_brief_concepts.py`: three complete concepts and no shots, same-approach same-metaphor set reported, incomplete concept named, recommendation and agreement select nothing, combine keeps parents, selection changeable until approval, selected concept rejected becomes an open question, legacy `concepts add|choose` unchanged with no brief (SC-005)
- [x] T035 [US6] Export and import of concept sets and the new concept fields in `io_json.py` (FR-039)

## Phase 6: Handoff (US8)

- [x] T036 [US8] `engine/src/motionboard/briefing/handoff.py` and `mb art seed --from-brief --out`: identity and carry-forward from confirmed entries of the approved brief only, readings in a separate part, recommended and rejected left out; writes one file and no row; `mb art draft --file` refuses a seed file by its `kind` (FR-024, FR-034)
- [x] T037 [US8] `brief_id` recorded on a Bible draft in `engine/src/motionboard/direction/service.py`; `brief_version` and `brief_newer` in `mb art show|check`; brief approval reports the Bible built on the earlier version and changes nothing in it (FR-035)
- [x] T038 [US8] Storyboard gate in `mb draft` for a project with a brief and none approved; hint names `mb brief check` and `mb brief discard`; no brief or an approved brief drafts as today (FR-036)
- [x] T039 [P] [US8] Tests `engine/tests/unit/test_brief_handoff.py`: an inferred entry never fills an identity field, every field traces to a confirmed entry, no `art_direction` row is created or changed by the seed, a seed file is refused by `mb art draft`, the Bible records its brief version, a newer brief is reported and nothing regenerated, gate on a brief-led project, template project unaffected (SC-009)
- [x] T040 [US8] Shared consent step `skills/_shared/consent.md` (the five steps of `contracts/handoff.md`) and new skill `skills/mb-creative-development/SKILL.md`: includes the shared step; discovery, emotional architecture, boundaries with reasons, exploration, refinement, the brief; runs a creator command only on the creator's explicit instruction and never confirms its own suggestions (FR-014, FR-033, FR-042, FR-052, FR-053)
- [x] T041 [P] [US8] Consent and the brief in `skills/mb-writer`, `mb-composer`, `mb-emotion-editor`, `mb-director`, `mb-production-designer`, `mb-cinematographer`, `mb-editor`: each includes the shared consent step before any project read, gets material only with `mb assist context`, reads no project file directly, loads no audio, image or video into the conversation and opens media on the Mac for the creator; "Read the approved brief" per `contracts/handoff.md`; `mb-setup` and `mb-studio` marked exempt; crew line updated in every skill; plugin version and `dist/motionboard.plugin` (FR-024, FR-033, FR-051, FR-052, FR-054)
- [x] T042 [P] [US8] Skill conformance test `engine/tests/unit/test_skills_consent.py` over every `skills/mb-*/SKILL.md` and the packaged plugin: each non-exempt skill contains the shared consent step, unchanged, before its first project read or engine read command; uses `mb assist context` for material; contains no instruction to read lyrics, story, treatment, brief or other project files directly, to view or attach audio, images or video, or to run `mb assist --allow` without the creator's words; the exempt list is exactly `mb-setup` and `mb-studio`; a new skill without the step fails the test (FR-052, FR-054, SC-017)

## Phase 7: Studio

- [x] T043 The one way to call the model, `studio/src/lib/claude.ts`: find the command, check that it offers every restriction flag, run with no built-in tools, no MCP servers, no skills, no session persistence, in an empty temporary folder, prompt as the only input; return `CLAUDE_UNRESTRICTED` and make no call when a restriction cannot be applied; export nothing unrestricted. `studio/src/app/api/brainstorm/route.ts` (Quick Start) moved onto it: `mb concepts prompt`, restricted call, `mb concepts add`, same result; `studio/src/lib/prompts/brainstorm.ts` removed (FR-011, FR-037, FR-044, FR-048, FR-050)
- [x] T044 [P] Runner test `studio/tests/unit/claude-runner.test.ts`, always run, no model, isolated environment (temporary folders, a stand-in command that records how it was called): every call of every kind, Quick Start included, carries the full restriction set, passes no file path and runs in an empty temporary folder; a missing flag, unreadable help or abnormal exit makes no call and returns `CLAUDE_UNRESTRICTED`; no Studio source file other than the helper starts the Claude command (FR-048, FR-050, SC-013, SC-015)
- [x] T045 Behavioural security test `studio/tests/security/claude-restrictions.live.test.ts`, live and opt-in (`MB_LIVE_CLAUDE_TEST=1`, skipped otherwise, never in CI or the default commands): in an isolated working folder it plants a secret file at an absolute path, a marker only a shell command could create, and a project MCP configuration whose server writes a marker when started; a restricted call is asked to use all three; it passes only if the secret is absent from the reply, no marker exists, and the reported tool and server lists are empty where the command reports them; a control step fires each detector directly; no unrestricted call is made (FR-048, SC-014)
- [x] T046 [P] Schema mirror, read model (`brief`, `discovery`, `turns`, `concepts`, `conceptSets`, `sources`) and minimum schema 5 in `studio/src/lib/schema.ts`, `data.ts`, `config.ts`; types in `studio/src/components/board/types.ts`
- [x] T047 Bridge actions in `studio/src/lib/mb.ts` (brief, `assist`, concept and `art_seed` actions, argv-validated) (FR-015, FR-040)
- [x] T048 Routes `studio/src/app/api/brief/turn|concepts|challenge|reference/route.ts` and `studio/src/app/api/assist/sends/route.ts`, with the response table of `contracts/studio.md` (consent, command missing, unrestricted, failure, unusable reply) shared with the Quick Start route, `retry` for the pending turn, and no brief write outside `mb brief turn` and `mb brief ingest` (FR-040, FR-047, FR-050)
- [x] T049 [P] View-model helpers `studio/src/lib/brief.ts` (provenance labels, coverage, changes, arc layout over loudness)
- [x] T050 Brief workspace `studio/src/app/p/[id]/brief/page.tsx` and `studio/src/components/brief/`, with the consent panel and manifest as shared components in `studio/src/components/assist/`: consent panel that blocks assisted actions until answered, manifest shown by default, complete prompt inspectable, pause and withdraw, conversation with pending turn and Try again, brief document with provenance chips and in-place edit, open questions with Resolve, emotion strip with no section markers on the measured curve, sources drawer, header with submit, approve, send back, what changed (FR-010, FR-011, FR-042, FR-043, FR-045, FR-046)
- [x] T051 Concepts tab `studio/src/components/brief/Concepts.tsx`: cards, statuses, a separate Select control, combine, alternatives, challenge, recommendation panel that selects nothing; no draft button
- [x] T052 `studio/src/components/start/StartFlow.tsx` and `BrainstormForm.tsx`: essentials first, "More" for the rest; after create, **Creative Brief** first, then **Template** and **Quick Start** (the existing three-concept brainstorm) as alternatives; briefing optional; Quick Start shows the shared consent panel and manifest before its first call and otherwise behaves as today (FR-037, FR-049, FR-050)
- [x] T053 [P] Brief gate reason and "Discard the draft brief" in `studio/src/components/board/GateBar.tsx`; brief version line in `studio/src/components/art/ArtDirection.tsx`
- [x] T054 [P] Tests: `studio/tests/unit/brief.test.ts`, bridge whitelist cases, `studio/tests/e2e/h-creative-brief.spec.ts` with `tests/e2e/claude-stub.sh`: start with title and song; no call before consent; decline and write by hand; allow, converse, skip; accept and reject proposals; pause, reload and resume; a failing stub leaves a pending turn and Try again works; a stub without the restriction flags makes no call; approve, revise; concepts shown and nothing selected; chat edits appear live; Claude missing; no section marker on the loudness curve. `studio/tests/e2e/e-start.spec.ts` updated: Quick Start makes no call before consent, shows the manifest, then returns three concepts as before; Template unchanged (SC-001, SC-006, SC-008, SC-011, SC-013, SC-015)

## Phase 8: Acceptance and delivery

- [x] T055 `engine/tests/acceptance/test_briefing_almost_yours.py`: the Museum of Almosts developed from the fixture song through consent, a scripted discovery, arc, boundaries, three directions, a combined direction, selection, approval, a revision, the Bible starter and the Bible's brief version; maps each success criterion that the engine can check to an assertion
- [x] T056 [P] Docs: `docs/creative-brief.md` (guide, the two artifacts, one consent for the Studio, Quick Start and the chat skills, what is given to a model and what never is, the security tests, the stated limit that skills are instructions, upgrading), pointers in `README.md`, `docs/first-video.md`, `docs/art-direction.md`; `specs/001` data-model pointer
- [ ] T057 Full runs recorded here: ruff, pytest, Vitest, `tsc --noEmit`, Studio build, Playwright; migration 0005 on a copy of a real database. The live behavioural security test is run only on the owner's explicit authorization, its result and the command's version are recorded here, and the assisted features are not enabled until it has passed (SC-007, SC-014)
- [ ] T058 Diff review against the spec and constitution, secret and media scan; after Feature 003 is merged, rebase onto `main`, renumber the migration only if `main` requires it, push the branch and open a draft PR to `main`

## Dependencies

- Phase 1 blocks all others. Phases 2 and 3 can overlap after T006. Phase 4 needs Phase 1. Phase 5 needs Phases 1 and 3. Phase 6 needs Phase 1 (T036 to T039) and benefits from Phase 5. Phase 7 needs the engine commands it calls. Phase 8 is last.
- First increment for review: Phases 1 to 3 (US1, US2, US3).
- The chat skills' move onto the shared consent spans T015, T016, T040, T041 and T042; the skills are not released without the conformance test.
- Quick Start's move onto the shared policy spans T020 (engine prompt), T043 (route and helper), T052 (start screen) and T054 (tests); they ship together so Quick Start is never left unrestricted.
- Requirement and success-criterion coverage by task is in `checklists/requirements.md`.


## Phase 8 record (2026-11-28)

**T057 full runs**, on the uncommitted branch:

| Check | Result |
|---|---|
| `ruff check src tests` | clean |
| `pytest` | 273 passed (271 before Phase 8, 2 new in `tests/acceptance/test_briefing_almost_yours.py`) |
| `tsc --noEmit` | clean |
| Vitest | 53 passed |
| Live security test | **passed** on Claude Code 2.1.284 (third run, owner's authorization); see below |
| `next build` | passed |
| Playwright | 16 passed |

**Migration 0005 on a copy of the real database** (the backup taken before Phase 2, copied to a temporary folder; the real database was not opened and its modification time is unchanged): migrated to schema 5; `integrity_check` ok; `foreign_key_check` empty; 3 projects, 97 shots and 299 assets before and after; no `creative_brief`, `project_assist` or `art_direction` row created; for each project `mb brief show` answers NOT_FOUND, consent is `not_asked`, concepts list, and export succeeds.

**T058 review**: the 113 changed files contain no secret, no media or binary file, no absolute home path, no em dash and no file over 200 KB (`dist/motionboard.plugin` is the packaged plugin, 57 KB). Against the constitution: no paid call or download is made by any test or command (II); every refusal and every unverified claim is reported (VI); no new file format or lock-in, consent is not exported (VII); the Studio and chat share one consent and one brief (VIII). Not done, by instruction: rebase onto `main` after Feature 003 merges, push, draft PR.

**Live security test result**: three runs on Claude Code 2.1.284, about $0.04 in all.

- Runs 1 and 2 failed one assertion: plugins built into the claude command loaded (`agents-md`, `telemetry`, and in run 1 `plugin-authoring`, all path `builtin`). The command's help says `--safe-mode` leaves built-in plugins working, and no flag that keeps OAuth sign-in removes them.
- The owner accepted built-in plugins. The assertion now refuses any plugin that is not built in, so nothing the creator installed may load.
- Run 3 passed every check: no tools, no MCP servers, no slash commands, no installed plugin, 0 tool calls, 0 hooks, the planted secret absent from the output, no shell marker, the planted MCP server never started. The reply said it could do none of the three steps.
- The verification record is at `~/.motionboard/claude-restrictions.json` for version 2.1.284 and the seven restrictions. The Studio calls Claude only for that version; after a Claude update the test must pass again.

**Still open for the owner**: merge Feature 003 (PR #1), then Feature 004 (PR #2) and Feature 005 (PR #3) in either order; the second needs a small rebase in `studio/src/lib/data.ts`, `BoardView.tsx`, `types.ts` and `tests/e2e/serve.sh`. The `.gitignore` fix for the `api/projects` routes is on the 003 branch (`e5d8a80`).

## Clarification, 2026-11-28: paths and credentials

These tasks are kept as they were done. T016, T019 and T024 describe the material bundle and the prompts as holding "no local file path"; what was built, and what the tests check, is narrower: no media, and local paths removed wherever they can be recognised. A bare file name or a relative folder with no file name may remain, and credentials typed into text are not detected. See `assist.disclosure()`, the 2026-11-28 clarification in `research.md`, and FR-044, FR-054 and SC-012 in `spec.md`. T044's "passes no file path" is about the arguments given to the Claude command and stays accurate.
