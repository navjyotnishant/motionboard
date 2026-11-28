# Specification Quality Checklist: Creative Briefing and Discovery

**Purpose**: Validate the spec, plan and tasks before implementation.
**Feature**: [spec.md](../spec.md)
**Reviewed**: 2026-11-27 (first pass), 2026-11-27 (contract review), 2026-11-28 (owner's decisions applied). No code exists yet.

## Content quality

- [x] Each user story is independently testable and states why it has its priority
- [x] Requirements say what, not which library; implementation detail lives in plan, research and data-model
- [x] No open [NEEDS CLARIFICATION] markers; the owner's thirteen decisions of 2026-11-28 are recorded in the spec and in research R2, R8 and R18 to R24
- [x] Out of scope matches the brief's scope boundaries (dashboard, downstream agents, Bible replacement, media generation, storyboard generation)

## Numbering

- [x] Requirements are FR-001 to FR-054 with no gap and no duplicate
- [x] Success criteria are SC-001 to SC-018 with no gap and no duplicate
- [x] Tasks are T001 to T058, in file order, with no gap and no duplicate
- [x] Research decisions are R1 to R24; R13 and R16 are revised in place and say what they replace; R23 replaces the scope note of R19
- [x] Every requirement and success criterion maps to at least one task (tables below)

## Requirement coverage

Generated from the requirement citations in `tasks.md`.

| Requirement | Tasks |
|---|---|
| FR-001 | T013 |
| FR-002 | T012, T013 |
| FR-003 | T011 |
| FR-004 | T011, T026 |
| FR-005 | T012 |
| FR-006 | T019, T021 |
| FR-007 | T018, T021 |
| FR-008 | T017 |
| FR-009 | T017 |
| FR-010 | T021, T050 |
| FR-011 | T043, T050 |
| FR-012 | T002, T003 |
| FR-013 | T003, T009 |
| FR-014 | T003, T009, T021, T040 |
| FR-015 | T005, T006, T047 |
| FR-016 | T001, T004, T005 |
| FR-017 | T005, T009 |
| FR-018 | T005, T009 |
| FR-019 | T003, T005 |
| FR-020 | T025 |
| FR-021 | T025 |
| FR-022 | T027 |
| FR-023 | T021, T027 |
| FR-024 | T036, T041 |
| FR-025 | T029, T030 |
| FR-026 | T029 |
| FR-027 | T030, T031 |
| FR-028 | T018, T030 |
| FR-029 | T030 |
| FR-030 | T031, T032 |
| FR-031 | T033 |
| FR-032 | T031 |
| FR-033 | T040, T041 |
| FR-034 | T036 |
| FR-035 | T037 |
| FR-036 | T038 |
| FR-037 | T020, T031, T043, T052 |
| FR-038 | T001, T008 |
| FR-039 | T007, T035 |
| FR-040 | T047, T048 |
| FR-041 | T006, T021 |
| FR-042 | T007, T015, T019, T020, T040, T050 |
| FR-043 | T015, T019, T020, T050 |
| FR-044 | T016, T019, T020, T043 |
| FR-045 | T015, T050 |
| FR-046 | T011, T021, T026, T050 |
| FR-047 | T017, T021, T048 |
| FR-048 | T043, T044, T045 |
| FR-049 | T052 |
| FR-050 | T015, T020, T043, T044, T048, T052 |
| FR-051 | T015, T041 |
| FR-052 | T016, T040, T041, T042 |
| FR-053 | T015, T040 |
| FR-054 | T016, T041, T042 |

## Success criteria coverage

| Criterion | Verified by |
|---|---|
| SC-001 | T014, T054 |
| SC-002 | T023 |
| SC-003 | T023 |
| SC-004 | T010 |
| SC-005 | T034 |
| SC-006 | T023, T054 |
| SC-007 | T008, T057 |
| SC-008 | T014, T054 |
| SC-009 | T039 |
| SC-010 | T024 |
| SC-011 | T023, T054 |
| SC-012 | T024 |
| SC-013 | T044, T054 |
| SC-014 | T045, T057 |
| SC-015 | T024, T044, T054 |
| SC-016 | T024 |
| SC-017 | T042 |
| SC-018 | T024 |

## Agreement across documents

| Topic | Rule | Stated in |
|---|---|---|
| Provenance | Three kinds plus rejected; one per entry; never upgraded by approval, export, import or time | spec FR-013, FR-014; research R3; data-model "Rules"; schema description; cli "Two write paths" |
| Model output | Writes only inferred or recommended; cannot change confirmed or rejected entries, the selection, identity, or close a question | spec FR-014; cli "Rules: Provenance"; data-model "Rules"; schema description |
| Confirmation | Studio or chat, only on the creator's explicit instruction | spec FR-014; research R18; cli "Two write paths"; task T040 |
| Consent | One state per project for every entry point (Studio, command line, chat skills); explicit; never implied in chat; fresh after import; one consent covers all workflows with no repeat question; pause and withdrawal keep everything; never granted by model output | spec FR-042, FR-045, FR-050 to FR-053; research R16, R23, R24; data-model `project_assist`; cli "Consent"; studio "Consent"; handoff "Consent in chat skills" |
| What is given to a model | Manifest by default, full prompt inspectable; text and numbers only at every entry point; no audio, images, media or local paths; skills load no media into chat | spec FR-043, FR-044, FR-054; research R16, R24; cli manifest table, `mb assist context`; studio "Consent"; handoff "Consent in chat skills" |
| Tool restrictions | No coding, filesystem or MCP access on any call; fail closed; proven by a behavioural test, live only with authorization | spec FR-048, SC-013, SC-014; research R19; cli "Tool restrictions"; studio "Routes"; plan "Technical Context"; tasks T043, T044, T045 |
| Conversation recovery | Rows per turn, pending turn, one reply per turn, all-or-nothing ingest, retry | spec FR-009, FR-047; research R7, R20; data-model `brief_turn`; cli "Rules"; studio response table |
| Skipped questions | Stay open questions through approval and handoff until the creator resolves them | spec FR-008; data-model "Rules"; cli `turn --skip`, `resolve`, `approve`; handoff "How entries bind" |
| Concept selection | Only `select` or `choose`; one selected; recommendation and agreement select nothing | spec FR-027, FR-032; research R9; data-model `concept`, `concept_set`; cli "Concept rules"; studio "Concepts tab" |
| Approval | Confirmed intention and confirmed intended experience are mandatory; other sections may stay open | spec FR-017; research R4; data-model "Rules"; cli "Rules: Versions"; schema description |
| Versioning | Approved versions immutable; revision is a new draft; changes listed by entry id | spec FR-016, FR-018; research R1; data-model `creative_brief`; cli "Rules: Versions" |
| Handoff to 003 | Starter from confirmed entries of the approved brief only; one file, no Bible row; staleness reported, nothing regenerated | spec FR-034, FR-035; research R13; handoff "Brief to Bible"; cli "Changed commands" |
| Storyboard gate | Only a project with a brief and none approved; legacy and template projects unaffected | spec FR-036, FR-037; research R2; cli `mb draft`; handoff "Storyboard" |
| Migration | Critique rebuild preserves rows, ids, columns, keys, checks, index; rolls back whole | data-model "Changed table: critique (rebuilt)"; plan "Migration safety"; task T001, T008 |
| One safe invocation policy | Quick Start and Creative Discovery share consent, manifest, content limits and the single restricted call; no unrestricted path exists | spec FR-050, SC-015; research R23; cli `mb concepts prompt`; studio "Routes", "Consent"; plan "Integration and migration"; tasks T020, T043, T052 |
| Song sections | Not measured; a model's section or time range is a Motionboard reading and never a measured marker | spec FR-046, SC-008, A4; research R8; data-model "Rules", `project_assist` note; cli "Rules: Conversation"; studio "Emotional architecture" |
| Constitution | No amendment; the Creative Brief is optional and is not a stage | spec A3; research R2; plan "Constitution Check" |
| Chat skills | Check consent first, material only through the gated command, shared step word for word, conformance test over every skill | spec FR-051, FR-052, SC-016, SC-017; research R24; handoff "Consent in chat skills"; cli `mb assist check`, `mb assist context`; tasks T016, T040, T041, T042 |

## Consistency with Features 001, 002 and 003

- [x] 001: engine owns schema and rules; one JSON report per command; `mb concepts`, `mb draft`, export and import keep working; stages unchanged
- [x] 002: Studio writes only through whitelisted `mb` actions; localhost, token and same-origin rules; start flow preserved; the existing brainstorm (now Quick Start) keeps its result and gains consent, the manifest and the restricted call
- [x] 003: same version and approval pattern as the Bible; critiques reused; the Bible's content is unchanged and gains only a link to its brief version; the two artifacts are not merged
- [x] Brief approval is not a fifth stage, as Bible approval is not (research R2, 003 R2)

## Constitution

- [x] I Storyboard First: no storyboard from exploration; brief-led projects wait for approval
- [x] II Local First: no new service; the creator's own Claude, only after explicit consent, for discovery and Quick Start alike; fully usable by hand
- [x] V Review Gates: explicit, versioned approval; stages unchanged
- [x] VI Honest Verification: measured, derived and not measured are labelled; unverified judgments are stated
- [x] VII One database, generated Markdown, files on disk, JSON export
- [x] VIII One source, two ways in: one set of commands, prompts and ingest for chat and Studio
- [x] No amendment (decided by the owner 2026-11-28)

## Usability review

- [x] Starting needs two inputs (SC-001); everything else can come in conversation
- [x] Creative Brief is offered first; Template and Quick Start remain one click away; briefing is optional
- [x] At most two questions per turn; skip and "leave open" always available
- [x] The creator is never forced to select a concept or to approve; nothing is selected by showing concepts
- [x] An abandoned brief does not trap the project (discard returns to the quick path)
- [x] Declining or withdrawing consent leaves a fully usable brief by hand
- [x] The creator is asked for consent once per project, whichever of the Studio or a chat skill they use first
- [x] Works with no Claude command (brief by hand)

## Decided by the owner (2026-11-28)

1. Explicit per-project consent; not implied in chat; fresh after import; pause and withdrawal.
2. Confirmation in the Studio or in chat, only on the creator's explicit instruction; a model never confirms its own suggestions.
3. Discovery calls have no coding, filesystem or MCP tool access; verified against the installed command; fail closed.
4. Manifest by default, complete prompt inspectable; no audio, images, media or local paths.
5. Approval needs confirmed intention and confirmed intended audience experience; other sections may stay open.
6. Creative Brief first, Template and Quick Start as alternatives; briefing optional.
7. Skill name `mb-creative-development`.
8. Based on Feature 003 at `05fadf4`; 003 merges first, then 004 rebases onto `main`.
9. Discovery stays fail closed; a behavioural security test in an isolated environment proves tool and MCP access are unavailable; no real Claude call without explicit authorization.
10. Quick Start follows the same per-project consent, prompt transparency and restricted invocation as Creative Discovery.
11. No constitution amendment; the Creative Brief stays optional.
12. Song sections stay unmeasured; a model's interpretation is labelled a Motionboard reading and never shown as a measured marker.
13. One consent state for every entry point, chat skills included; skills check before reading project material; consent in chat only on the creator's explicit instruction, recorded as chat; model output never grants it; text only everywhere; one active consent covers all workflows with no repeat question.

## Still open

1. **The live behavioural security test has not been run.** It makes one real Claude call and needs the owner's explicit authorization (task T045). Until it passes on the target machine, the assisted features stay disabled.

## Stated limits (not open questions)

- A skill is instructions to a model. The engine enforces consent on its commands and a test checks every skill's text, but nothing can physically stop a chat model from opening a file with its own tools (spec A10, research R24).
- Under the text-only rule the cinematographer and editor skills no longer view plates, contact sheets or clips in chat; they open them for the creator (research R24).
- Before a project exists there is nothing to consent for; a skill then uses only what the creator types or pastes into the chat (spec A9).
