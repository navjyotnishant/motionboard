# Data Model: Creative Briefing and Discovery

Proposed migration `engine/src/motionboard/db/migrations/0005_creative_brief.sql`. Extends 001 (`project`, `song_analysis`, `concept`) and 003 (`art_direction`, `critique`). No existing column changes meaning. Nothing here is implemented yet.

## New table: creative_brief

| field | type | notes |
|---|---|---|
| id | text PK | |
| project_id | text FK project, cascade | |
| version | integer >= 1 | unique per project |
| status | text | `draft`, `in_review`, `approved`, `superseded` |
| body | text, default `{}` | JSON, see below; validated against `contracts/creative-brief.schema.json` |
| note | text | what changed and why |
| based_on | text FK creative_brief, set null | the approved version a revision started from |
| changes | text, default `{}` | changes from `based_on`, stored when saved and frozen on approval (research R1) |
| created_at, updated_at | text | |
| created_via | text | `chat`, `studio` |
| approved_at | text, nullable | |
| approved_via | text, nullable | `chat`, `studio` |

Partial unique indexes: one `approved` per project; one open (`draft` or `in_review`) per project. Approved and superseded rows are never updated except `status` on supersede.

State: `draft` ⇄ `in_review` → `approved` → `superseded`. `mb brief discard` deletes an open version that was never approved.

### Brief body (JSON)

Twelve sections. Sections 2 to 12 are lists of entries unless noted.

| key | section | shape |
|---|---|---|
| `identity` | 1. Project identity and source material | object: `title`, `format` {aspect, platform, target_duration}, `supplied` {song, lyrics, idea}, `references` [{id, kind: image, note, link; path or text; note}], `measured` (engine-written snapshot, research R8) |
| `intention` | 2. Creative intention | entries |
| `audience` | 3. Target audience and intended experience | entries with `aspect`: `who`, `experience`, `platform`, `discovery` (understood at once or discovered gradually) |
| `emotion` | 4. Emotional architecture | object: `start` entry, `stages` [stage], `resolution` {type: `resolved`, `unresolved`, `open`; entry}, `aftertaste` entry |
| `direction` | 5. Selected narrative and concept direction | object: `concept_id`, `approach`, entries |
| `metaphor` | 6. Central metaphor and visual opportunities | entries with `aspect`: `central`, `opportunity` |
| `characters` | 7. Characters and relationships | entries |
| `boundaries` | 8. Creative boundaries and non-negotiables | entries with `kind`: `non_negotiable`, `avoid` |
| `preferences` | 9. Strong preferences and creative freedom | entries with `kind`: `strong_preference`, `creative_freedom` |
| `production` | 10. Production constraints and risks | entries with `kind`: `constraint`, `risk` |
| `open_questions` | 11. Outstanding questions | entries (a skipped question lands here with the turn it came from) |
| `rationale` | 12. Rationale behind major choices | entries with `about`: the entry or concept id the reason belongs to |

**Entry**

| field | notes |
|---|---|
| id | stable inside the project across versions, so changes can be tracked |
| text | the statement or decision |
| provenance | `confirmed`, `inferred`, `recommended`, `rejected` |
| reasoning | required for `inferred` and `recommended` (the rationale) |
| confidence | `low`, `medium`, `high`; `inferred` only |
| turn | the `brief_turn.seq` it came from, when it came from conversation |
| kind, aspect, about | per section, as above |
| reject_reason | optional, `rejected` only |
| updated_at | |

**Stage** (an entry plus): `order`, `label` (the emotion), `from`, `to` (seconds in the segment, optional), `change` (what changes here), `peak` (boolean; at most one).

Rules enforced on save (research R3, R4):

- Creator commands may write any provenance. Ingested model output may write only `inferred` or `recommended`; anything else is downgraded and reported.
- Ingested output never changes a `confirmed` or `rejected` entry; a contradicting proposal becomes a new `recommended` entry with `about` set to that entry.
- `identity`, `direction.concept_id` and `direction.approach` are written by creator commands and the engine only.
- In `open_questions`, provenance says who left the decision open: `confirmed` when the creator skipped or left it open, `recommended` when Motionboard flags it. A question the creator resolves keeps its row with `resolved` and `resolved_by`, so it stays in the history.
- A model's statement about song structure (verse, chorus, where it lifts) and any time range it proposes are `inferred` entries. They never enter `identity.measured`.
- Approval, export and import change no provenance.
- A `recommended` or `inferred` entry without `reasoning` is refused.
- At most one stage has `peak`. One stage alone is stored as `start`, not as stages (FR-021).
- `identity.measured` is written by the engine only.
- Approval needs one `confirmed` entry in `intention` and one in `audience` with `aspect = experience`.

## New table: brief_turn

| field | type | notes |
|---|---|---|
| id | text PK | |
| project_id | text FK project, cascade | |
| seq | integer | unique per project, the order of the conversation |
| speaker | text | `creator`, `motionboard` |
| kind | text | `question`, `answer`, `skip`, `proposal`, `note`, `explore`, `challenge` |
| topic | text | `intent`, `emotion`, `story`, `visual`, `audience`, `boundaries`, `concepts`, `other` |
| text | text | |
| questions | text, default `[]` | Motionboard turns: the questions asked, `[{topic, text}]`, at most two; a skip names one by position |
| proposals | text, default `[]` | ids of the entries or concepts this turn proposed |
| reply_to | integer, nullable | Motionboard turns: the `seq` of the creator turn answered; unique per project, so one reply per turn |
| model | text, nullable | which model replied, as the surface reported it |
| surface | text | `chat`, `studio` |
| created_at | text | |

The conversation belongs to the project, not to a brief version: it continues across versions and survives `mb brief discard`. There is no session object: resuming is reading these rows. A creator turn with no reply is the pending turn (derived).

## New table: project_assist

One row per project, created the first time the creator is asked. Holds the single consent and pause state for every Motionboard-controlled AI workflow of the project, at every entry point: the Studio's discovery and Quick Start, and the chat skills (research R23, R24). A project needs no brief to have this row. Only `mb assist` writes it; no model output can.

| field | type | notes |
|---|---|---|
| project_id | text PK, FK project, cascade | |
| assist | text, default `not_asked` | `not_asked`, `allowed`, `declined` (declined also records a withdrawal after `allowed`) |
| paused | integer, default 0 | assisted calls stopped for now |
| allowed_at | text, nullable | when the creator consented |
| allowed_via | text, nullable | `chat`, `studio`: where the last consent change was made |
| note | text, default `''` | for a change made in chat: the creator's instruction, in their words |
| updated_at | text | |

Not exported and not imported: consent belongs to this creator on this machine, so an imported project starts at `not_asked` and needs fresh consent. Consent is never set by anything but `mb assist --allow`, run on the creator's explicit yes in the Studio or in chat. Changing this row never touches `creative_brief`, `brief_turn`, `concept` or any file.

Sections of a song have no column anywhere: they are not measured (research R8). A structural label or time range from a model exists only as a brief entry with provenance `inferred`.

## Changed table: concept

| field | type | notes |
|---|---|---|
| body | text, default `{}` | the full direction (FR-025): `interpretation`, `emotional_experience`, `narrative_structure`, `approach`, `visual_hook`, `central_metaphor`, `motifs` [], `characters`, `environments`, `key_moments` [], `visual_language`, `complexity`, `risks` [], `fit` |
| status | text, default `explored` | `explored`, `shortlisted`, `rejected`, `selected` |
| parents | text, default `[]` | `[{id, took}]`: the concepts it was combined from or is an alternative to, and what was taken from each; set by the engine from the request |
| set_id | text FK concept_set, set null | the exploration it belongs to |
| origin | text, default `brainstorm` | `brainstorm`, `brief`, `combined`, `alternative`, `creator` |
| reject_reason | text, default `''` | |
| created_at | text, nullable | null on rows from before 0005 |

`title`, `premise`, `hero_image_idea`, `sample_shots`, `chosen` are unchanged. `status = selected` and `chosen = 1` always agree; `project.concept_id` keeps pointing at the chosen concept. Migration sets `status = 'selected'` where `chosen = 1`.

## New table: concept_set

| field | type | notes |
|---|---|---|
| id | text PK | |
| project_id | text FK project, cascade | |
| brief_id | text FK creative_brief, set null | the brief version explored from |
| distinct_ok | integer | result of the distinctness check (research R10) |
| notes | text, default `[]` | what the check reported |
| recommendation | text, default `{}` | `concept_id`, `summary`, `criteria` {originality, emotional_impact, storytelling, feasibility} |
| recommendation_state | text, default `proposed` | `proposed`, `accepted`, `rejected` |
| reject_reason | text, default `''` | |
| forced | integer, default 0 | explored on the creator's choice although discovery was thin (FR-028) |
| created_at | text | |

## Changed table: art_direction

| field | type | notes |
|---|---|---|
| brief_id | text FK creative_brief, set null | the approved brief version this Bible version was built on; null for Bibles made without a brief |

## Changed table: critique (rebuilt)

`stage` gains `brief`; `role` gains `creative_developer`. SQLite cannot widen a CHECK in place, so the migration rebuilds the table. What must be identical afterwards, and how the migration keeps it so:

| Thing | Today (0003) | After 0005 |
|---|---|---|
| Columns, order, types, defaults, NOT NULL | 12 columns: `id, project_id, stage, role, verdict, summary, findings, checked, not_checked, art_direction_id, created_at, resolved_at` | the same 12, same order and definitions |
| Primary key | `id` text | the same; every id copied unchanged |
| `project_id` | FK `project(id)` ON DELETE CASCADE, NOT NULL | the same |
| `art_direction_id` | FK `art_direction(id)` ON DELETE SET NULL | the same |
| CHECK `stage` | concept, art_direction, plate, rough_cut | those four plus `brief` |
| CHECK `role` | director, production_designer, cinematographer, editor, emotion_editor, creator | those six plus `creative_developer` |
| CHECK `verdict` | ready, revise, blocked | the same |
| Index | `critique_by_project (project_id, stage, created_at)` | recreated with the same name and columns |
| Rows | n | n, every column value equal |

Steps, inside the migration's single transaction: create `critique_new` with the definition above; `INSERT INTO critique_new (<12 columns named>) SELECT <the same 12> FROM critique`; `DROP TABLE critique` (this also drops its index); `ALTER TABLE critique_new RENAME TO critique`; `CREATE INDEX critique_by_project ...`. Columns are named explicitly, never `SELECT *`.

Checked on the 003 branch: no table has a foreign key to `critique`, and there are no triggers or views in any migration, so the drop and rename break no reference. `change_event` rows point at critiques by `entity_id` text, which stays valid because ids are copied. If any step fails the transaction rolls back and the database stays at schema 4.

## Unchanged

`project` (including `idea`, which seeds a new brief and is not rewritten by it), `song_analysis`, `shot`, `character`, `character_reference`, `plate_request`, `stage_approval`. `STAGES` stays `storyboard, plates, clips, final`.

## Derived values (computed, not stored)

- **Brief-led project**: has at least one `creative_brief` row.
- **Pending turn**: the last creator turn with no Motionboard turn whose `reply_to` is its `seq`.
- **Assisted discovery allowed**: `project_assist.assist = 'allowed'` and `paused = 0`.
- **Storyboard gate**: brief-led and no approved version → `mb draft` refuses (research R2).
- **Coverage**: per topic and boundary kind, counts of confirmed, inferred and open entries and whether skipped (research R6).
- **Measured song facts**: read from `song_analysis` and `project`; loudest passages derived from `loudness` (research R8).
- **Bible built on an older brief**: `art_direction.brief_id` is not the approved brief.
- **Changes between versions**: entries added, removed, changed (text, provenance, kind) by section, matched by entry id.

## Files in the project folder

- `creative-brief.md`: generated view of the approved version, then any pending revision. Never read back.
- `references/`: reference images the creator supplied.
- `concepts/`: unchanged (Quick Start's files).

## Migration and existing data

- Additive, except the `critique` rebuild, which copies rows unchanged.
- No project gets a brief. No `concept` row loses a value.
- Export format gains `creative_brief`, `brief_turns`, `concept_sets`, the new concept fields and `art_direction[].brief_version`. Missing keys import as empty (older exports). `project_assist` is not exported.
- A migration test on a populated schema-4 database is required before implementation is accepted (plan, "Migration safety"; task T008). The rebuild steps were run by hand on a scratch schema-4 database on 2026-11-28 and preserved rows, ids, columns, both foreign keys, the index and the CHECKs, and rolled back whole on an injected failure.
- The Studio's minimum schema becomes 5.
