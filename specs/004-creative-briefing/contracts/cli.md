# CLI contract: Creative Briefing

Every command accepts `--json` and prints one report (`ok`, `data`, `verified`, `not_verified`, `next`, `error`). Existing commands keep their shapes and only gain keys. `-p` is the project id.

## Two write paths

The engine keeps two write paths apart (research R3). They are the only ways a brief changes.

| Path | Commands | May write provenance |
|---|---|---|
| Creator | `set`, `edit`, `confirm`, `reject`, `remove`, `resolve`, `emotion`, `turn`, `mb concepts select\|status\|recommendation`, `approve` | any, including `confirmed` |
| Model | `ingest` | `inferred` and `recommended` only |

A confirmation can be made in the Studio or in chat, and in both only on the creator's explicit instruction (research R18). In the Studio that is the creator's own click or edit on that entry. In chat the skill runs a creator command only when the creator said so in that conversation, naming what to confirm, exactly as it does for `mb approve` today; proposing and confirming are never the same turn. Every creator-path write records its surface (`chat` or `studio`). The engine separates the two paths; it cannot see who typed a command, which is why the rule is also written into the skill.

## Consent, pause and what is sent

One policy and one consent state for every Motionboard-controlled AI workflow of a project, at every entry point: the Studio (discovery, exploration, challenge, Quick Start), the command line, and chat skills (research R23, R24). `mb assist` is a project command; the project needs no brief.

| Command | Does | Key data |
|---|---|---|
| `mb assist -p ID --status` | The project's consent state for Claude-assisted calls. | `assist`: `not_asked`, `allowed`, `declined`; `paused`; `allowed_at`; `sends` |
| `mb assist -p ID --allow` | Records the creator's consent for this project, after they were shown what is sent. | same |
| `mb assist -p ID --decline` | Declines, or withdraws consent given earlier. Nothing saved is deleted. | same |
| `mb assist -p ID --pause` / `--resume` | Pauses or resumes assisted calls. | same |
| `mb assist check -p ID` | For skills and scripts: succeeds when consent is active, otherwise fails with `CONSENT_REQUIRED` and lists what would be given to the model. Never prompts and never changes state. | `assist`, `paused`, `sends`, `disclosure` |
| `mb assist context -p ID --for ROLE` | The only way a skill obtains project material. Refuses with `CONSENT_REQUIRED` unless consent is active. Returns a text-only bundle for that role: title, idea, format, lyrics text, measured song numbers, the approved brief, the approved Bible as text, storyboard text fields. No media; recognisable local paths are filtered out (not guaranteed for a bare file name or a relative folder with no file name; see `assist.disclosure()`). | `material`, `sends`, `disclosure`, `role` |

- `mb brief prompt` and `mb concepts prompt` run the same check and refuse with `CONSENT_REQUIRED` unless `assist` is `allowed` and the project is not paused. The report lists what would be sent. No prompt text is returned on refusal.
- Declining or pausing changes nothing else: the conversation, the brief, the concepts and the references stay, and the brief stays editable by hand with every creator command.
- Consent is explicit and per project. It is never implied: not by `mb brief start`, and not by working in a chat with Claude, where the skill asks first and runs `--allow` only on the creator's yes.
- Consent is per machine. It is not exported or imported, so an imported project starts at `not_asked` and needs fresh consent.
- After withdrawal, `--allow` restores assisted discovery and it continues from the same pending turn.
- `--allow`, `--decline`, `--pause` and `--resume` accept `--note TEXT`. From chat the note is required and holds the creator's instruction in their words; the change is recorded with `chat` as its source. From the Studio the source is `studio`.
- Only these four options change consent. `ingest`, every prompt command and every other command leave it untouched, so model output can never grant it.
- One active consent covers every workflow of the project. `check` and the gated commands never ask; a skill asks only when `check` fails, and not again while consent is active.
- `mb brief context` uses the same check as `mb assist context` and the prompt commands.
- ROLE is one of `writer`, `composer`, `emotion-editor`, `director`, `production-designer`, `cinematographer`, `editor`, `creative-development`.
- `sends` is the manifest of a prompt: each kind of content and whether it is included. `disclosure` comes with it: what is never sent, what is filtered, what the filter cannot catch, and what the creator must keep out of their text.

| Content | In a prompt |
|---|---|
| Title, idea, format, intended audience | yes |
| Lyrics text | yes, when supplied |
| Measured song facts (numbers: duration, tempo, beat count, line times, loudest passages) | yes |
| Brief entries with their provenance, recent turns | yes (brief calls) |
| Quick Start answers (mood, world, characters, look), mode and look names | yes (Quick Start) |
| Reference notes and links (the creator's text) | yes |
| Song audio, any audio file | never |
| Reference images, plates, clips, any media file | never |
| Local file paths and the project folder | filtered: removed from the text wherever they can be recognised; a bare file name or a relative folder with no file name may be sent as written |
| Passwords, API keys or tokens typed into text | not detected: sent as written if the creator typed them; Motionboard never adds its own keys or session token |

`never` means guaranteed by construction: no prompt or bundle reads audio or another media file. Path filtering is not a guarantee, and typed credentials cannot be detected, so neither is listed as `never`. The canonical wording is `assist.disclosure()` (`never`, `filtered`, `limits`, `caution`), reported as `disclosure` next to every `sends` manifest, refusals included (clarified 2026-11-28).

There is no option in this feature to send audio or images. The manifest is shown to the creator by default, and the complete prompt of the next call can be inspected (`mb brief prompt` returns it; the Studio shows it on request).

### Tool restrictions (research R19)

Every Claude-assisted call, for the brief or for Quick Start, has no coding, filesystem or MCP tool access. The surface that makes the call runs the local command with built-in tools disabled (`--tools ""`), no MCP servers (`--strict-mcp-config` with no `--mcp-config`), skills disabled (`--disable-slash-commands`), no session persistence (`--no-session-persistence`), in an empty temporary working folder, with the prompt as the only input. These flags were read from the installed command, version 2.1.284.

Fail closed: the surface checks that the installed command offers these flags before calling it. If any is missing, or the command cannot be run that way, no call is made and the error is `CLAUDE_UNRESTRICTED` with the reason. There is no unrestricted fallback. The brief stays editable by hand.

## mb brief

| Command | Does | Key data |
|---|---|---|
| `mb brief start -p ID` | Opens draft version 1 for a project, seeded from its title, idea, format and analysis. Refuses when a brief exists. Does not ask for or imply consent. | `version`, `status`, `sources` |
| `mb brief sources -p ID` | What was supplied and what was measured, kept apart. Never contains interpretation. | `supplied`, `measured` [{name, value, how}], `derived` [{name, value, from}], `not_measured` [] |
| `mb brief ref add -p ID --file IMG \| --note TEXT \| --link URL [--about TEXT]` | Adds a reference (images are copied into `references/`). | `reference` |
| `mb brief ref list \| remove --id R` | | `references` |
| `mb brief context -p ID` | State for a development partner: brief, coverage, recent turns, sources, assist state, and any creator turn still waiting for a reply. | `brief`, `coverage`, `turns`, `assist`, `pending_turn`, `ready_for_concepts`, `missing` |
| `mb brief turn -p ID --text T [--topic X]` | Stores the creator's message. | `turn` |
| `mb brief turn -p ID --skip [--question N] [--leave-open]` | Skips question N (1 or 2) of the last Motionboard turn. The question is copied into `open_questions` with the turn it came from. | `turn`, `entry` |
| `mb brief prompt -p ID --kind discover\|concepts\|combine\|challenge [--concepts A,B] [--about ENTRY\|CONCEPT] [--force]` | The prompt and reply shape for one model call (research R5). For `discover` it answers the pending creator turn. Writes nothing. | `prompt`, `reply_shape`, `kind`, `reply_to`, `sends` |
| `mb brief ingest -p ID --kind K --file reply.json [--reply-to SEQ] [--model NAME]` | Validates a reply and stores it. `discover`: a Motionboard turn and its proposals. `concepts`, `combine`: concepts and a set. `challenge`: a review. | per kind; always `downgraded` [] and `refused` [] |
| `mb brief set -p ID --section S --text T [--kind K] [--aspect A] [--about X]` | The creator adds a confirmed entry. | `entry` |
| `mb brief edit -p ID --entry E --text T` | The creator rewrites an entry; it becomes confirmed. | `entry` |
| `mb brief confirm -p ID --entry E [--kind K]` | Accepts an inferred or recommended entry (optionally into another boundary kind). | `entry` |
| `mb brief reject -p ID --entry E [--reason T]` | Keeps the entry as rejected. | `entry` |
| `mb brief resolve -p ID --entry Q [--by E]` | The creator closes an open question, optionally naming the entry that answers it. | `entry` |
| `mb brief remove -p ID --entry E` | Removes an entry from the open draft. | |
| `mb brief emotion -p ID --file arc.json` | Sets the emotional architecture as the creator's (start, stages, peak, resolution, aftertaste). | `emotion` |
| `mb brief idea -p ID --text T [--if-updated-at TS]` | *(2026-11-29)* The creator sets the project's idea. The project and the brief's `identity.supplied.idea` change in one transaction; an approved brief gets a revision. Empty text clears it. Without a brief, only the project changes. | `idea`, `previous`, `brief` |
| `mb brief suggest -p ID --for field --section S [--kind K] [--aspect A] [--draft T]` | *(2026-11-29)* The prompt for one field suggestion, or an enhancement of the creator's draft. Writes nothing. Refuses without consent. | `prompt`, `reply_shape`, `section`, `field_kind`, `aspect`, `mode`, `sends`, `disclosure` |
| `mb brief suggest -p ID --for idea [--draft T]` | The prompt to enhance the idea (the draft, else the saved idea), or to suggest one when it is empty. Works before a brief exists (the idea belongs to the project); field and emotion suggestions refuse with `NOT_FOUND` until `mb brief start`. | `prompt`, `original`, `mode`, ... |
| `mb brief suggest -p ID --for emotion` | The prompt for a proposed emotional architecture. | `prompt`, `segment_s`, ... |
| `mb brief suggest ... --reply FILE` | The same arguments plus the model's reply: checks consent again and checks the reply against the requested suggestion. Writes nothing. | field: `section`, `field_kind`, `aspect`, `text`, `reasoning`; idea: `original`, `idea`, `kept`, `changed`, `reasoning`; emotion: `arc` (the `mb brief emotion` shape), `reasoning`, `times`, `dropped_times` |
| `mb brief show -p ID [--version N] [--pending] [--markdown]` | The approved brief, a version, or the open one. | `body` or `markdown`, `status`, `pending` |
| `mb brief check -p ID` | What blocks approval, every unconfirmed entry, every open question. | `errors`, `unconfirmed`, `open_questions` |
| `mb brief submit -p ID` / `mb brief send-back -p ID --note T` | Draft to review and back. | `status` |
| `mb brief approve -p ID [--via studio]` | The creator approves the open version. Also `mb approve --stage brief`. | `version`, `superseded`, `changes`, `unconfirmed`, `open_questions`, `bible` |
| `mb brief history -p ID` / `mb brief diff -p ID [--from N] [--to M]` | Versions; changes between two. | `versions`; `added`, `removed`, `changed` by section |
| `mb brief discard -p ID` | Deletes an open version that was never approved. The conversation is kept. | |
| `mb brief export -p ID --out FILE [--markdown]` | Writes the brief to a file. | `file` |

Creator-path commands that change an entry accept `--if-updated-at TS` and refuse with a conflict when the open draft changed since then (as shot edits do).

### Rules

**Provenance**

- `ingest` never writes `confirmed` or `rejected`. A reply entry claiming either is stored as `inferred`, listed in `downgraded`, and named in `not_verified`.
- `ingest` never changes an existing `confirmed` or `rejected` entry. A proposal that contradicts one is stored as a new `recommended` entry with `about` set to the entry it would change.
- `ingest` cannot write `direction.concept_id`, `direction.approach`, `identity`, or resolve an open question. Those change only through creator commands.
- An `inferred` or `recommended` proposal without `reasoning` is refused.
- Approval, export, import and the passage of time change no provenance.

**Conversation**

- A creator turn with no Motionboard turn after it is the pending turn. `prompt --kind discover` answers it and returns its `seq` as `reply_to`.
- `ingest --kind discover` refuses when `--reply-to` already has a reply, so a repeated or late reply cannot be stored twice.
- `ingest --kind discover` refuses a question on a topic that already has a confirmed entry or that the creator skipped (`refused`), unless the creator's pending turn reopened it.
- Song sections are not measured. A statement about the song's structure (a verse, a chorus, where it lifts) or a time range in a reply is a Motionboard reading: it is stored as an `inferred` entry, shown with that label, and never appears in `sources`, in `identity.measured`, or as a measured musical marker in any report.

**Safety of saved state**

- `ingest` is one transaction. A reply that is not valid JSON or does not match the reply shape stores nothing and returns an error; the creator's pending turn stays pending and can be answered again.
- A valid reply may be stored in part: items in `refused` are left out, everything else is stored, and the report names both.
- `prompt` writes nothing, so a model call that fails, times out or is interrupted leaves the brief and the conversation exactly as they were.

**As built (Phases 1 to 3, 2026-11-28)**

- `ingest` runs the consent check too. A reply produced before a pause or withdrawal is not stored after it, and a chat skill cannot write a reply into a project without consent.
- `turn --skip` closes the topic until the creator returns to it. `turn --leave-open` records the question the same way and leaves the topic askable.
- `ingest --kind discover` data also has `readings`: stored proposals that spoke of the song's structure or gave a time range, each with what the model said.
- A stale `--if-updated-at` is refused with `INVALID_INPUT` and `data.conflict: true`.
- `brief diff` reports a change in the measured snapshot as the field `identity.measured`.
- `prompt` and `ingest` accept only `--kind discover` until Phase 5 adds `concepts`, `combine` and `challenge`.

**Versions**

- A revision of an approved brief is made with the same commands; the first write (creator or ingest) opens version N+1 as a draft copied from the approved version, with the same entry ids. The approved version stays in force until the creator approves the revision.
- `approve` refuses unless `intention` has a confirmed entry and `audience` has a confirmed entry with `aspect = experience`. Rejected entries do not count.
- `approve` reports `changes` from the previous version (entries added, removed and changed by section, including provenance and kind changes), every entry still unconfirmed and every open question.
- When an Art Direction Bible exists, `approve` reports under `bible` the Bible version, the brief version it was built on, and which changed brief sections its identity drew from. It changes nothing in the Bible.

**Suggestions the creator asks for (2026-11-29)**

- `suggest` is a preview path, apart from `prompt` and `ingest`: it stores nothing (no entry, no version, no turn, no idea) whether it builds the prompt or checks a reply. The creator keeps a suggestion only with `set`, `idea` or `emotion`, which are creator-path commands.
- Saving a suggestion takes `--if-updated-at` with the version's timestamp from when the suggestion was asked for (`set`, `idea`, `emotion`), so a brief changed in the meantime is reported as a conflict, not saved over.
- The section, kind and aspect come from the request. A reply cannot change them; extra keys in a reply (a claimed provenance, another section) are ignored.
- Field sections: `intention`, `audience`, `metaphor`, `characters`, `boundaries`, `preferences`, `production`, `rationale`. `boundaries`, `preferences` and `production` need the creator's selected `--kind`; `audience` and `metaphor` take an optional `--aspect`; the others take neither.
- Consent is checked when the prompt is built and again when the reply is checked, so a reply that arrives after a pause or withdrawal is refused (`CONSENT_REQUIRED`).
- A reply that is not a JSON object, lacks the shape, or is too long is refused with `INVALID_INPUT`. An arc needs 2 to 8 labelled stages and exactly one peak, and must pass the rules of `mb brief emotion`; a stage time outside the working segment, or an empty range, is dropped and listed in `dropped_times`, and kept times are reported as a reading of the sung lines, not a measured marker.


Reports of `prompt` and `ingest` state in `not_verified` that interpretations are not facts and that reply quality was not checked.

## mb concepts (extended)

| Command | Does |
|---|---|
| `mb concepts add` | Unchanged. |
| `mb concepts prompt -p ID [--mood T] [--world T] [--characters T] [--look L]` | The Quick Start prompt (three concepts with shot lists, as today), its reply shape and its `sends` manifest. Refuses with `CONSENT_REQUIRED` like `mb brief prompt`. Writes nothing; the reply is stored with `mb concepts add` as today. |
| `mb concepts list -p ID [--set S] [--status X]` | Concepts with status, origin, parents, set. |
| `mb concepts show -p ID --concept C` | One concept in full. |
| `mb concepts status -p ID --concept C --to shortlisted\|rejected\|explored [--reason T]` | The creator sorts concepts. `selected` is reached only through `select`. |
| `mb concepts select -p ID --concept C` | The creator selects the direction: `chosen = 1`, `status = selected`, any other selected concept returns to `shortlisted`, and the open brief's `direction` records the concept, its approach and the surface. |
| `mb concepts choose` | The existing command. Same operation as `select`. With no brief it behaves exactly as before. Template and Quick Start keep using it. |
| `mb concepts recommendation -p ID --set S --accept \| --reject [--reason T]` | The creator's answer to the Director's Recommendation. |

Concept rules:

- One concept per project is `selected`. `status = selected`, `chosen = 1` and `project.concept_id` always agree.
- Nothing but `select` or `choose` selects a concept. Ingesting a set, a recommendation, or accepting a recommendation selects nothing; accepting records only that the creator agrees with the argument.
- Setting a selected concept to `rejected` clears the selection and adds an open question to the brief's direction.
- With an approved brief and no open draft, `select` opens a revision; the approved brief keeps its direction until the revision is approved.
- A combined or alternative concept gets `parents` from the request (`prompt --kind combine --concepts A,B`), not from the reply; the reply says what it took from each. The parents are unchanged.
- Exploring, combining and alternatives go through `mb brief prompt` and `mb brief ingest`, so they need consent like discovery.

## Changed commands

- `mb draft`: refuses with `GATE_NOT_APPROVED` only when the project has a brief and none is approved; the hint names `mb brief check` and `mb brief discard`. A project with no brief, or with an approved brief (even with a revision open), drafts as today.
- `mb art seed -p ID --from-brief --out FILE` (new): a starter for the Bible identity section from the approved brief's confirmed entries only (see `handoff.md`). It writes one file and no database row. The file is not a valid Bible file, so `mb art draft --file` refuses it.
- `mb art draft`: records the approved brief version on the Bible version. `mb art show|check`: data gains `brief_version` and `brief_newer` (boolean).
- `mb approve --stage brief`: routes to brief approval, as `art_direction` does. `--revoke` is refused, as for the Bible.
- `mb export`, `mb import`: carry briefs, turns, concept sets and the new concept fields. Consent state is not carried.

New engine error code: `CONSENT_REQUIRED`. `CLAUDE_UNRESTRICTED` is returned by the surface that runs the model, not by the engine.

## Reply shapes (what `prompt` asks for and `ingest` accepts)

`discover`:

```json
{"reply": "text shown to the creator",
 "questions": [{"topic": "emotion", "text": "..."}],
 "proposals": [{"section": "intention", "text": "...", "provenance": "inferred",
                "reasoning": "...", "confidence": "medium", "kind": null, "aspect": null, "about": null,
                "stage": null}]}
```

- At most two `questions`. `provenance` is `inferred` or `recommended`.
- For `section: "emotion"`, `stage` is `{"slot": "start|stage|resolution|aftertaste", "label": "...", "order": 2, "from": 12.0, "to": 20.5, "change": "...", "peak": false, "resolution": "resolved|unresolved|open"}`. Time ranges proposed by a model are its reading, stored `inferred`.

`concepts` and `combine`:

```json
{"concepts": [{"title": "...", "premise": "...", "approach": "metaphorical story", "interpretation": "...",
               "emotional_experience": "...", "narrative_structure": "...", "visual_hook": "...",
               "central_metaphor": "...", "motifs": ["..."], "characters": "...", "environments": "...",
               "key_moments": ["..."], "visual_language": "...", "complexity": "low|medium|high",
               "risks": ["..."], "fit": "...", "took": {"<parent concept id>": "what was taken"}}],
 "recommendation": {"concept": 0, "summary": "...",
                    "criteria": {"originality": "...", "emotional_impact": "...", "storytelling": "...",
                                 "feasibility": "..."}}}
```

No `shots` field exists; one is dropped if sent (research R11). No field can set a status: ingested concepts are `explored`.

`challenge`:

```json
{"verdict": "ready|revise|blocked", "summary": "...",
 "findings": [{"observation": "...", "audience_impact": "...", "implication": "...", "recommendation": "..."}]}
```

Stored as a review. It changes no entry and no concept.

### Suggestion reply shapes (2026-11-29)

```json
{"text": "the entry", "reasoning": "what it rests on"}
{"idea": "two to four sentences", "kept": "what of the creator's intent it keeps", "changed": "what it sharpens", "reasoning": "..."}
{"start": "...", "stages": [{"label": "...", "change": "...", "peak": false, "from": null, "to": null}],
 "resolution": {"type": "resolved|unresolved|open", "text": "..."}, "aftertaste": "...", "reasoning": "..."}
```
