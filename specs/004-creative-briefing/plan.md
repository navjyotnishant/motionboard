# Implementation Plan: Creative Briefing and Discovery

**Branch**: `004-creative-briefing` | **Date**: 2026-11-27 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/004-creative-briefing/spec.md`

**Base**: `003-creative-direction-system` at `05fadf494a47c1fee2aa786f60bf3306253e512d`. `main` does not contain Feature 003. Decided 2026-11-28: Feature 003 merges first, then this branch is rebased onto `main` and its pull request targets `main`. Migration numbering assumes 003's `0003` and `0004`; `0005` is kept unless `main` has taken it at rebase.

**Depends on**: 001 (engine, schema, `mb`, song analysis, concepts), 002 (Studio, start flow, brainstorm), 003 (Art Direction Bible, critiques, crew skills).

**Phase of this document**: planning only. No code is written until the spec, plan and tasks are reviewed.

## Summary

Add a versioned, approvable Creative Brief to the shared database, with provenance on every entry, built through a stored, resumable discovery conversation. Extend concepts into full creative directions with a Director's Recommendation and explicit selection. Keep measured song facts apart from interpretation. Hand the approved brief to the crew and to the Bible's identity section without merging the two artifacts. Keep the Template and Quick Start paths working.

The engine owns the data, the rules, the prompts and the validation of model replies. The Studio and the chat skill are two transports over the same commands.

## Technical Context

**Language/Version**: Python 3.12 (engine), TypeScript 5 on Node 20+ (Studio).

**Primary Dependencies**: existing only: typer, PyYAML (engine); Next.js 16, React 19, better-sqlite3, Drizzle, zod (Studio). No new dependencies. The model is the creator's local `claude` command, already used by the brainstorm. Brief calls run it with tools, MCP servers and skills disabled (`--tools ""`, `--strict-mcp-config`, `--disable-slash-commands`, `--no-session-persistence`; present in the installed 2.1.284) and fail closed when a restriction cannot be applied (research R19).

**Storage**: the shared SQLite file; migration `0005_creative_brief.sql`; `creative-brief.md` generated into the project folder; reference images as files under `references/`.

**Testing**: pytest (unit, integration, acceptance) with `MB_BACKEND=stub` and recorded model replies; ruff; Vitest; Playwright with `MB_CLAUDE_BIN` pointed at a reply script; `tsc --noEmit`. No test calls a real model. A stand-in command without the restriction flags proves the fail-closed path. A behavioural security test with planted canaries proves the restrictions work; its live form is opt-in and needs the owner's authorization (research R19).

**Target Platform**: Apple Silicon Mac, local only.

**Project Type**: CLI engine plus local web app plus Claude skills.

**Performance Goals**: every `mb brief` command except `prompt` under 300 ms on a 200-turn conversation; `prompt` under 500 ms; the Brief workspace interactive under 2 s. A model reply takes as long as the local Claude takes (three-minute timeout, as today).

**Constraints**: no network use by Motionboard itself, no new provider, no hosted service, no streaming; existing CLI JSON shapes only gain keys; no storyboard is drafted by this feature.

**Scale/Scope**: one creator; conversations up to a few hundred turns; briefs up to about 150 entries; up to about 30 concepts per project.

## Constitution Check

| Principle | How this plan complies | Status |
|---|---|---|
| I. Storyboard First | Strengthened: a brief-led project gets no storyboard before the brief is approved; exploration never returns shots. The storyboard stays the first production artifact. | Pass |
| II. Local First, Free by Default | No new service. Every Claude-assisted call, Quick Start included, uses the creator's own local Claude only after explicit per-project consent that shows what is sent (FR-042 to FR-044, FR-050). Text and numbers only; no audio, images or paths leave the Mac. The brief is fully usable by hand without it. | Pass |
| III. Never Crash the Machine | No heavy job. Model calls keep the existing timeout and buffer limit. | Pass |
| IV. No Weights, Licences | No weights. Realistic-people flag unchanged. | Pass |
| V. Review Gates | Brief approval is explicit and versioned. It is a review before the storyboard for projects that have a brief, not a fifth stage (research R2). `STAGES` is unchanged and the Creative Brief is optional. | Pass. Decided 2026-11-28: no amendment |
| VI. Honest Verification | Measured values are labelled with how they were measured; derived values say what they derive from; sections are reported as not measured. Reports state that interpretations are not facts, that concept distinctness and quality are not verified, and which entries were downgraded or refused. | Pass |
| VII. Simple and Portable | One database; Markdown is a generated view; references are plain files; export and import carry everything. | Pass |
| VIII. One Source, Two Ways In | Chat and Studio use the same `mb brief` commands, prompts and ingest, and the same consent state through `mb assist`. The conversation, the brief and the consent are the same rows on both. | Pass |

Constraints section: secrets are not involved (no key is read or sent); commits carry no AI attribution; licences unchanged.

Post-design re-check: Pass. No constitution amendment is required by this plan.

## Major decisions (detail in [research.md](./research.md))

1. Versioned `creative_brief` rows with a JSON body, following the `art_direction` pattern (R1).
2. Brief approval is not a new stage; "brief-led" is derived from the rows (R2).
3. Provenance is enforced by two separate write paths in the engine (R3).
4. Approval needs confirmed intention and confirmed intended experience, nothing more (R4).
5. Engine owns prompts and ingest; surfaces own the model transport (R5).
6. Deterministic coverage drives which questions may be asked (R6).
7. Conversation in `brief_turn` rows; prompts carry state plus recent turns (R7).
8. Measured facts read from the existing analysis; loudest passages derived; sections not measured (R8).
9. `concept` extended, plus `concept_set` for an exploration and its recommendation (R9, R10, R11).
10. Challenges are `critique` rows; the table is rebuilt to add a stage and a role (R12).
11. Brief seeds the Bible's identity through a starter file; the Bible records its brief version (R13).
12. One new skill, `mb-creative-development`; seven skills learn to read the brief (R14).
13. Explicit per-project consent, stored and enforced in the engine; manifest by default, full prompt inspectable; text and numbers only (R16).
14. Confirmation in the Studio or in chat, only on the creator's explicit instruction (R18).
15. Discovery calls run with no tools, MCP or skills, and fail closed (R19).
16. No session object: turns are the conversation; pending turn, one reply per turn, all-or-nothing ingest (R20).
17. Creative Brief first, Template and Quick Start as alternatives (R21). 003 merges first, 004 rebases onto `main` (R22).
18. Quick Start and Creative Discovery share one safe invocation policy and one way to call the model; the Quick Start prompt moves into the engine (R23).
19. The restrictions are proven by a behavioural security test in an isolated environment; its live form runs only with the owner's authorization (R19).
20. No constitution amendment; song sections stay unmeasured (R2, R8).
21. One consent state for every entry point; chat skills check it first and get material only through `mb assist context`; consent in chat is recorded with the creator's words and never granted by model output; text only everywhere (R24).

## Project Structure

### Documentation (this feature)

```text
specs/004-creative-briefing/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── tasks.md
├── checklists/requirements.md
└── contracts/
    ├── cli.md
    ├── studio.md
    ├── handoff.md
    └── creative-brief.schema.json
```

### Source Code (repository root), proposed

```text
engine/src/motionboard/
├── db/migrations/0005_creative_brief.sql      # new
├── briefing/                                   # new package
│   ├── __init__.py
│   ├── creative_brief.schema.json              # copy of the contract, kept equal by a test
│   ├── model.py        # body shape, entries, provenance rules, profile check, Markdown view
│   ├── store.py        # approved, open, versions, gate problem
│   ├── service.py      # start, set, edit, confirm, reject, emotion, submit, approve, diff, discard
│   ├── sources.py      # supplied and measured facts, derived loudest passages, references
│   ├── coverage.py     # topic coverage and readiness for concepts
│   ├── turns.py        # the conversation
│   ├── assist.py       # project consent, pause, withdrawal, the manifest; one check used by every prompt command
│   ├── prompts.py      # discover, concepts, combine, challenge prompts and reply shapes
│   ├── ingest.py       # validate replies; the only path for model output
│   ├── concepts.py     # sets, distinctness, statuses, parents, select, recommendation
│   └── handoff.py      # Bible starter, brief version on a Bible, staleness
├── cmd_brief.py                                # new: mb brief ...
├── cmd_storyboard.py                           # mb concepts additions and mb concepts prompt; mb draft gate; mb approve --stage brief
├── cmd_assist.py                               # new: mb assist (consent, pause, withdrawal, manifest, check, the gated text-only context)
├── cmd_direction.py                            # mb art seed; brief_version in reports
├── direction/service.py                        # record brief_id on a Bible draft
├── storyboard/board.py                         # choose_concept mirrors status; draft gate helper
├── storyboard/io_json.py                       # export and import
└── cli.py                                      # import cmd_brief

engine/tests/
├── unit/test_brief_model.py, test_brief_cli.py, test_brief_ingest.py, test_brief_coverage.py, test_assist.py,
│        test_brief_concepts.py, test_brief_handoff.py, test_brief_sources.py, test_skills_consent.py, test_migration_005.py
├── acceptance/test_briefing_almost_yours.py
└── fixtures/briefing/                          # recorded replies, a scripted conversation, arc.json

studio/src/
├── lib/claude.ts                               # new: the only way the Studio calls the model: check restriction flags, run restricted, fail closed
├── lib/brief.ts                                # new: view-model helpers (provenance, coverage, changes)
├── lib/schema.ts, data.ts, mb.ts, config.ts    # mirror, read model, bridge actions, MIN_SCHEMA 5
├── app/api/brief/{turn,concepts,challenge,reference,sends}/route.ts   # new
├── app/api/brainstorm/route.ts                 # Quick Start: consent, engine-built prompt and manifest, restricted call; same result
├── lib/prompts/brainstorm.ts                   # removed: the prompt moves to the engine (mb concepts prompt)
├── app/p/[id]/brief/page.tsx                   # new
├── components/brief/{BriefWorkspace,Conversation,BriefDocument,EntryCard,EmotionStrip,Sources,Concepts}.tsx  # new
├── components/start/StartFlow.tsx              # essentials first; Creative Brief, then Template and Quick Start
└── components/board/GateBar.tsx                # brief gate reason

studio/tests/unit/brief.test.ts, studio/tests/unit/claude-runner.test.ts, studio/tests/e2e/h-creative-brief.spec.ts,
studio/tests/e2e/claude-stub.sh, studio/tests/security/claude-restrictions.live.test.ts

skills/_shared/consent.md                         # new: the consent step every creative skill includes, word for word
skills/mb-creative-development/SKILL.md           # new
skills/mb-{writer,composer,emotion-editor,director,production-designer,cinematographer,editor}/SKILL.md  # read the brief
docs/creative-brief.md                          # new guide; README, docs/first-video.md, docs/art-direction.md pointers
```

**Structure Decision**: a new `briefing` package beside `direction`, mirroring its layout so the two artifacts stay separate in code as in the product. `direction` gains only the brief link.

## Integration and migration

| Existing thing | What happens |
|---|---|
| `/new` start form | Same route and engine calls. The form shows essentials first; other fields move under "More". Behaviour of create and analyse unchanged. Afterwards Creative Brief is offered first, Template and Quick Start as alternatives. |
| Template path | Unchanged. No brief is created. |
| Three-concept brainstorm (`/api/brainstorm`), labelled Quick Start | Same output, shots included, and same storage. Deliberate change: it follows the shared safe invocation policy (research R23): consent once per project, manifest shown, prompt built by the engine, restricted fail-closed call. Its concepts get `origin = brainstorm`. The existing Playwright start test gains the consent step. |
| `concept` rows | Keep every value. Gain defaults. `chosen = 1` rows get `status = selected`. |
| `mb concepts add`, `choose` | Unchanged; `choose` also sets the status. |
| `project.idea` | Seeds a new brief; never rewritten by the brief. |
| `song_analysis` | Read only. No new column. |
| `art_direction` rows | Gain `brief_id`, null for existing Bibles. |
| `critique` rows | Copied unchanged into the rebuilt table. |
| Writer's `brief.md`, `concepts.json`, `story.md` | Still read by the skills. With a Creative Brief present, the writer's skill reads the brief first. No file is migrated or deleted. |
| `emotion.md` | Stays the emotional editor's reading. The brief's emotional architecture is the creator's intention; the two may differ and the review says where. |
| Existing projects | Open as before. None is brief-led until the creator starts a brief. |
| Exports | Older exports import with no brief. New exports carry the new data. |
| Studio | Minimum schema 5; an older database gets the existing "run mb db migrate" message. |

## Migration safety

Migration `0005_creative_brief.sql` is additive except for one step: `critique` is rebuilt to widen two CHECK constraints (data-model, "Changed table: critique (rebuilt)").

What the rebuild must preserve: every row and id, all 12 columns with their order, types, defaults and NOT NULL, the primary key, both foreign keys with their actions (`project_id` CASCADE, `art_direction_id` SET NULL), the `verdict` CHECK, the widened `stage` and `role` CHECKs, and the index `critique_by_project`.

Verified on the 003 branch before planning the rebuild: nothing references `critique` by foreign key; no migration defines a trigger or a view; the migration runner applies a file in one `BEGIN IMMEDIATE` transaction and rolls back on any error; `PRAGMA foreign_keys` is ON, and it does not need to change because `critique` is only a child table.

**Checked on 2026-11-28 without writing the migration**: the five rebuild steps were run by hand on a scratch schema-4 database (built by the engine's own migrations, six critiques across every stage and role). Columns, both foreign keys and their actions, the index, and all six rows with their ids were identical afterwards; `foreign_key_check` was empty and `integrity_check` was `ok`; the stored table definition no longer mentioned `critique_new`; the new stage and role were accepted and unknown values refused; SET NULL and CASCADE still fired; and a failure injected after the drop rolled everything back to the original table. This validates the plan, not the migration file, which does not exist yet.

**Required before the migration is accepted**: a test on a populated schema-4 database (`engine/tests/unit/test_migration_005.py`, task T008), built by migrating to version 4 and inserting real rows, that asserts after migrating to 5:

1. Schema version is 5 and the applied list is exactly `0005_creative_brief.sql`.
2. `critique`: the same row count; every row equal column by column, ids included; rows in each existing stage and role, resolved and unresolved, with and without `art_direction_id`.
3. `PRAGMA table_info(critique)` equals the schema-4 result (names, order, types, NOT NULL, defaults, primary key).
4. `PRAGMA foreign_key_list(critique)` equals the schema-4 result; `PRAGMA index_list` shows `critique_by_project` on the same columns; `PRAGMA foreign_key_check` returns nothing; `PRAGMA integrity_check` is `ok`.
5. Behaviour of the constraints: deleting the linked Bible version sets `art_direction_id` to NULL; deleting the project deletes its critiques; an unknown stage, role or verdict is still refused; `stage = 'brief'` and `role = 'creative_developer'` are accepted.
6. No temporary table is left (`critique_new` does not exist) and the stored definition of `critique` does not mention it.
7. `concept`: every existing value unchanged; a chosen concept has `status = 'selected'`, others `explored`; `project.concept_id` unchanged.
8. `art_direction`: every existing value unchanged, `brief_id` NULL.
9. The existing engine commands still work on the migrated database: `mb critique list`, `mb concepts choose`, `mb art show`, `mb draft` in a project with no brief.
10. A failure injected in the middle of the migration leaves the database at schema 4 with all rows.

The same migration is also run on a copy of a real database before delivery (task T057), as was done for 0003 and 0004.

Remaining risks:

- A database edited by hand, or by a branch build, whose `critique` columns differ from 0003: the named-column copy fails and the migration rolls back with the database unchanged. The error must name the table.
- The Studio's schema mirror (`studio/src/lib/schema.ts`) must be updated with the migration; an old Studio against schema 5 keeps working because no column it reads is removed.
- A Studio or worker holding the database open during migration waits on the write lock (5 s busy timeout); `install.sh` already runs migration with the Studio stopped.

## Contract review corrections (2026-11-27)

A review of the four contracts against the spec, research and data model, before any code. `research.md` (R13 and R16 revised, R18 to R24 added) and `tasks.md` (T001 and the migration test corrected, consent, restriction and recovery tasks added) were brought into line on 2026-11-28, together with the owner's decisions of that day (thirteen). All Feature 004 documents now state the same design.

| Finding | Correction | Where |
|---|---|---|
| The Bible starter carried an inferred value in an identity field | Identity and carry-forward come from confirmed entries only; readings are kept apart; recommended and rejected are left out. Supersedes the example in research R13. | `contracts/handoff.md`, spec FR-034 |
| A one-time notice is not consent | Explicit per-project consent, stored, with pause and opt out, and a manifest of what is sent. `mb brief prompt` refuses without it. Supersedes research R16. | `contracts/cli.md`, `contracts/studio.md`, data-model `project_assist`, spec FR-042 to FR-045 |
| Nothing said what a prompt may contain | Text and numbers only; no audio, images, media or paths; model run without file access | `contracts/cli.md`, spec FR-044 |
| A skip could not say which of two questions it skipped; open questions could vanish | Turns store their questions; a skip names one; resolved questions are kept; open questions are reported at check and approval | `contracts/cli.md`, data-model `brief_turn`, schema |
| No rule stopped model output from overwriting a confirmed entry, selecting a concept, or resolving a question | Ingest cannot change confirmed or rejected entries, the selection, identity, or open questions | `contracts/cli.md`, schema, spec FR-014 |
| A failed or repeated reply had no defined effect | Ingest is one transaction; one reply per creator turn (`reply_to`); pending turn and retry | `contracts/cli.md`, `contracts/studio.md`, spec FR-047 |
| `--set` meant both a concept set and a new status | Status uses `--to`; `selected` only through `select` | `contracts/cli.md` |
| `choose` and `select` could disagree; rejecting a selected concept was undefined | One operation; rejecting clears the selection and opens a question; selecting after approval opens a revision | `contracts/cli.md` |
| Model replies could not propose emotional stages | Proposals for the emotion section carry stage fields; model time ranges are readings | `contracts/cli.md` |
| Sections named by a model could look measured | Stored as readings; never in sources; the emotion strip does not draw them as measured | `contracts/cli.md`, `contracts/studio.md`, spec FR-046 |
| Emotion listed "intended audience experience" twice | It lives in section 3 only; emotion holds the aftertaste | spec FR-020 |
| The critique rebuild was described in one sentence | Preservation table, steps, and a required populated schema-4 test | data-model, "Migration safety" above |

Tasks as of 2026-11-28: T001 adds `project_assist`, the `brief_turn` columns and the exact rebuild steps; T008 is the ten-point migration test; T015, T019, T020, T024 and T050 cover consent and the manifest for discovery and Quick Start; T017, T021, T023 and T048 cover the pending turn and retry; T036 and T039 cover the confirmed-only starter; T043 is the single restricted way to call the model, T044 its always-run test and T045 the live behavioural security test.

## Phases

1. **Foundation**: migration 0005, brief model and provenance rules, versions and approval, changes between versions, Markdown view, `mb brief` core commands, export and import, migration tests. (US3, part of US1)
2. **Sources**: supplied and measured facts, derived loudest passages, references. (US1)
3. **Conversation**: turns, coverage, prompts, ingest for `discover`, skip and open questions. (US2)
4. **Emotion and boundaries**: emotional architecture, boundary kinds, recommendations with rationale. (US4, US5)
5. **Concepts**: sets, full directions, distinctness, recommendation, statuses, combine and alternatives, challenge as a review, select. (US6, US7)
6. **Handoff**: Bible starter, brief version on the Bible, staleness reports, storyboard gate, crew skills and the new skill. (US8)
7. **Studio**: shared Claude helper, read model, routes, Brief workspace, start flow, gate bar, tests.
8. **Acceptance and delivery**: scripted Almost Yours briefing end to end, docs, full runs, diff review.

Each phase leaves the engine tests green. US1 to US3 are the first reviewable increment: a brief can be started, discussed, edited by hand, approved and revised before concepts exist.

## Risks

- **Scope**: eight stories. Mitigation: phases 1 to 3 deliver a usable brief; concepts and the Studio workspace follow; the dashboard is excluded.
- **Model replies vary**: questions repeat or proposals are thin. Mitigation: coverage-based refusal, one retry, recorded-reply tests; quality is reported as not verified.
- **Brief gate surprises**: a creator starts a brief, abandons it, and finds `mb draft` refused. Mitigation: the refusal names `mb brief discard` and the Studio shows the same choice.
- **Two emotional documents** (`emotion.md` and the brief's arc) confuse the crew. Mitigation: the handoff contract and the skills say which is the creator's intention and which is a reading.
- **Rebase after 003 merges**: 003 is still a draft PR and merges first. Mitigation: 004 touches 003 files in three small places (`direction/service.py`, `cmd_direction.py`, `io_json.py`); the migration number is the only hard dependency.
- **Skills are instructions, not code**: the engine cannot stop a chat model from opening a file with its own tools. Mitigation: material only through the gated `mb assist context`, one shared consent step, and a test over every skill's text (research R24). Stated in the reports as a limit.
- **Production skills stop looking at images in chat**: the cinematographer and editor open plates and clips for the creator instead of viewing them. Mitigation: they work from prompts, review notes and measured checks; the creator's eye was already the approval.
- **Quick Start asks first**: creators used to one click now see a consent panel once per project. Mitigation: one panel, shared with discovery; the answer is remembered for the project.
- **The live security test is not run by default**: it needs a real call. Mitigation: the always-run runner test covers the policy; the live test is a release condition recorded in the tasks, run on the owner's authorization.
- **Prompt size** on long conversations. Mitigation: state plus the last eight turns (R7).

## Complexity Tracking

| Addition | Why needed | Simpler alternative rejected because |
|---|---|---|
| `brief_turn` table | Resumable conversation across two surfaces, ordered | A blob on the brief conflicts on concurrent writes and belongs to one version |
| `concept_set` table | The recommendation and the distinctness result belong to one exploration, not to a concept | Fields on `concept` would repeat per row and disagree |
| Prompts in the engine | One prompt and one validation for both surfaces | Studio-side prompts cannot be reused by chat (today's brainstorm prompt cannot) |
| `critique` rebuild | Reviews of a brief need their own stage and role | Filing them as director concept reviews mislabels them |
| `project_assist` table | Consent and pause must be stored per project and must not travel in exports | A global setting cannot be per project; a column on `creative_brief` would be versioned and exported |
| New `briefing` package | Keeps the brief separate from the Bible | Adding to `direction` blurs two artifacts the product keeps apart |
