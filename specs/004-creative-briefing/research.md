# Research: Creative Briefing and Discovery

Decisions taken while planning, each with why and what was rejected. Facts about the current code were read on branch `003-creative-direction-system` at `05fadf4`.

## R1. Where the brief lives

**Decision**: a versioned `creative_brief` table in the shared SQLite file, body as JSON, shaped like `art_direction` (draft, in_review, approved, superseded; one approved and one open version per project; approved rows immutable). A readable `creative-brief.md` is generated into the project folder and never read back.

**Why**: Constitution VII and VIII. Feature 003 proved the pattern (versions, approval, Markdown view, export) and the Studio already mirrors it. The writer's `brief.md` is a file only one surface can see.

**Rejected**: Markdown as the source (cannot hold provenance per entry or be edited from the Studio safely); one table per section (twelve tables for one document, heavy migrations for a shape that will change).

## R2. Is brief approval a new stage gate?

**Decision**: no fifth stage. Brief approval is a review inside the storyboard stage, as the Bible approval is inside the plates boundary (003 R2). A project is brief-led when it has a brief; while it has one and none is approved, `mb draft` refuses. Discarding the open draft (`mb brief discard`) returns the project to the quick path. Existing shots are never touched by the rule.

**Why**: Principle V names four stages, and the template quick start must stay a quick start. Deriving "brief-led" from the rows avoids a mode flag that can disagree with the data.

**Rejected**: a required brief for every project (breaks the template path and existing projects); a `project.start_path` column (a second source of truth); adding a stage to `STAGES` (changes gate order for every project and the Studio gate bar).

**Decided by the owner, 2026-11-28**: no constitution amendment. The Creative Brief is optional, and its approval is a review inside the storyboard stage for projects that have one.

## R3. Provenance model

**Decision**: every entry carries `provenance` in `confirmed`, `inferred`, `recommended`, `rejected`. The engine has two write paths and they cannot cross: creator commands (`set`, `edit`, `confirm`, `reject`) may write `confirmed`; the ingest path for model output writes only `inferred` or `recommended` and downgrades anything else, reporting that it did. Editing the text of an inferred entry by the creator makes it confirmed (the creator wrote it). Approval changes no provenance.

**Why**: "Never silently convert an inference or recommendation into a confirmed creative decision" has to be a property of the storage layer, not of a prompt. It is also the defence against instructions hidden in lyrics or notes: the worst a manipulated reply can do is add a proposal the creator sees as a proposal.

**Rejected**: trusting a `provenance` field in model output; a boolean `confirmed` (loses the difference between an interpretation and a proposal, which the brief treats differently on handoff).

## R4. What approval requires

**Decision**: approval needs at least one creator-confirmed entry in creative intention and one in intended audience experience. Everything else may be inferred, recommended, open or empty, and the approved brief shows it so. `mb brief check` lists every unconfirmed entry before approval. Confirmed by the owner on 2026-11-28.

**Why**: the brief gives the creator the right to skip and to leave decisions open, so a "complete everything" gate would contradict it. Intention and intended experience are the two things every downstream role needs to be the creator's own.

**Rejected**: requiring all twelve sections confirmed (forces fake certainty); requiring nothing (an approved brief could be entirely the model's).

## R5. Who writes the prompts and who calls the model

**Decision**: the engine owns the prompts and the validation; the surface owns the transport.

- `mb brief prompt --kind discover|concepts|combine|challenge` returns the prompt text, the reply shape and the manifest of what the prompt contains, built from the brief state, coverage, measured facts and the recent turns. It refuses without the project's consent (R16).
- `mb brief ingest --kind ... --file reply.json` validates the reply and stores turns, proposals, concepts or a review.
- The Studio runs the creator's local `claude -p` between the two, with the code the brainstorm route already has, moved into one helper.
- In chat, the `mb-creative-development` skill is the model: after the creator's consent it reads `mb brief context` and writes through the same ingest and creator commands (R18).

**Why**: Principle VIII. If the Studio built prompts in TypeScript and the chat skill improvised, the two surfaces would produce different briefs. One ingest path is also the only place provenance has to be enforced.

**Rejected**: the engine spawning `claude` itself (a second integration beside the Studio's, and useless inside a chat session); keeping prompts in `studio/src/lib/prompts/` (chat cannot reuse them).

## R6. Adaptive questions

**Decision**: the engine computes a coverage map, deterministically, over five topics (intent, emotion, story, visual, audience) and the boundary kinds: for each, how many confirmed, inferred and open entries, and whether the creator skipped it. The prompt gives the model the coverage and the rule: ask at most two questions, only on topics without a confirmed entry, never one marked skipped unless the creator reopens it. The engine rejects a reply whose question is tagged with a covered topic and reports it; the turn is retried once by the surface, then shown as is with a note.

**Why**: "do not ask the creator to repeat information" must be checkable (SC-002). A deterministic map gives tests something to assert and the model something concrete to follow.

**Rejected**: a fixed question list (the long form in disguise); leaving it wholly to the model (not testable).

## R7. Conversation storage and context size

**Decision**: `brief_turn` rows, numbered per project, each with speaker, kind, topic, text, the entry ids it proposed, the model name and the surface. The prompt carries the brief's current state plus the last eight turns, not the whole transcript.

**Why**: the brief is the memory; the transcript is the record. A long transcript in every prompt is slow and drifts.

**Rejected**: storing the transcript as one JSON blob on the brief (no resumable ordering across surfaces, write conflicts); sending everything every turn.

## R8. Measured facts and derived values

**Decision**: measured song facts are read from `song_analysis` and `project` at the time of use: duration, tempo, beat count, timed lines and whether they were matched to the voice. From the stored loudness curve the engine derives the loudest passages (top windows by mean loudness, with times) and labels them "derived from measured loudness". Sections are reported as not measured. A small snapshot of these facts is written into the brief's identity section by the engine when a version is saved, so an approved brief stays readable if the song is re-analysed. Decided by the owner, 2026-11-28: sections stay unmeasured. A model's statement about structure, and any time range it proposes, is a Motionboard reading with provenance; it never enters `sources` or `identity.measured` and is never drawn as a measured marker.

**Why**: the brief asks for sections and energy peaks "where available" and forbids a second analyser. Loudness is already stored; a windowed maximum is arithmetic on a measurement, not a new analysis.

**Rejected**: detecting sections (a new analyser, out of scope); letting the model describe the song's structure as if measured.

## R9. Concepts: extend, do not replace

**Decision**: add columns to `concept` (`body`, `status`, `parents`, `set_id`, `origin`, `created_at`) and a `concept_set` table for one exploration: the brief version it was made for, the distinctness check, and the Director's Recommendation with its four-criteria argument and its state (proposed, accepted, rejected with reason). `status = selected` mirrors the existing `chosen = 1` and `project.concept_id`, as `reference_image` mirrors the primary reference in 003. Existing rows become `origin = brainstorm`, `status = explored` or `selected`.

**Why**: Quick Start (the existing three-concept brainstorm), `mb concepts add|choose`, export and the Studio read `concept` today. New columns with defaults keep all of them working.

**Rejected**: a new `brief_concept` table (two concept lists per project); dropping `chosen` (breaks older readers and exports).

## R10. Distinctness

**Decision**: each concept declares an `approach` (literal narrative, metaphorical story, performance, mood piece, experimental) and a `central_metaphor`. A set is flagged "not meaningfully different" when all concepts share the approach and their metaphors match after normalising words. The report always adds that real distinctness is a creative judgment Motionboard did not verify.

**Why**: Principle VI. A cheap check catches the commonest failure (three settings of one idea) and the report is honest about the rest.

**Rejected**: asking a model to grade distinctness and treating its answer as verification; embedding similarity (a new dependency for a soft signal).

## R11. No storyboard from exploration

**Decision**: concepts explored from a brief carry no shot list. The reply shape has no `shots` field and ingest drops one if present. Quick Start keeps returning shots as today.

**Why**: the brief forbids drafting a storyboard before approval, and a shot list on every concept is what turns exploration into production today.

## R12. Reviews and challenges

**Decision**: a challenge is a `critique` row with the four-part findings of 003. The `critique` table is rebuilt in the migration to allow `stage = 'brief'` and `role = 'creative_developer'` (SQLite cannot widen a CHECK in place); rows, ids, both foreign keys, the other CHECK and the index are preserved, and the whole migration rolls back on any error (data-model, plan "Migration safety"). The rebuild steps were run on a scratch schema-4 database on 2026-11-28 and preserved all of these.

**Why**: one review model across the product, already shown in the Studio and listed on approvals.

**Rejected**: a separate challenge table; reusing `stage = 'concept'` with `role = 'director'` for everything (reviews of the brief would be filed as the director's concept reviews).

## R13. Handoff to the Art Direction Bible

*Revised 2026-11-27 after the contract review. Replaces the first version, whose starter carried each field's provenance and could place an inferred value in an identity field.*

**Decision**: `mb art seed -p ID --from-brief --out file.json` needs an approved brief and writes a starter for the Bible identity fields (`concept`, `premise`, `emotional_intention`, `audience_experience`, `central_metaphor`, `song_relationship`).

- Identity fields and the carry-forward lists are filled from **creator-confirmed** entries of the **approved** brief only, each with its entry id. A field with no confirmed entry is empty.
- Inferred entries appear only in a separate "for reference only" part, labelled as Motionboard's reading. Recommended and rejected entries are left out.
- The command writes one file and creates, changes, submits or approves no `art_direction` row. The file carries its own `kind` and `mb art draft --file` refuses it, so a starter cannot be saved as a Bible by mistake.
- `art_direction` gains `brief_id`, set when a Bible draft is saved while an approved brief exists.
- When the approved brief is newer than a Bible's `brief_id`, `mb art show`, `mb art check`, `mb brief approve` and the Art view say so. Nothing is regenerated, re-approved or marked for redo.

**Why**: the two artifacts stay separate and the link is traceable both ways. A Bible's identity must rest on what the creator decided, not on a reading the creator never accepted. A starter file respects the production designer's ownership of the Bible.

**Rejected**: copying brief fields into the Bible automatically (merges the artifacts and bypasses the designer); including inferred values in identity fields with a label (a label is lost the moment the designer pastes the text); blocking Bible approval on a newer brief (the creator decides what to redo, as with plates in 003).

## R14. Crew skills

**Decision**: one new skill, `mb-creative-development` (name decided by the owner, 2026-11-28), leads discovery, exploration and the brief in chat. The seven existing role skills gain a short "read the approved brief" instruction: where to read it, that only confirmed entries are direction, that inferred entries are Motionboard's reading, and that recommended entries are not direction. The writer's own concept step defers to the brief when one exists.

**Why**: the brief lists the seven roles as readers and puts their fuller behaviour out of scope.

## R15. Reference files

**Decision**: reference images are copied into `<project>/references/` and listed in the brief's identity section with the creator's note. Notes and links are text entries. The Studio uploads through a route that accepts image types only, with the size limit the song upload has.

**Why**: media stay files on disk (Principle VII); the brief only points at them.

## R16. Consent and what is sent

*Revised 2026-11-28. Replaces the first version, which proposed a one-time notice. A notice is not consent.*

**Decision**: no Claude-assisted call is made for a project until the creator has explicitly allowed it for that project.

- Consent is stored per project in `project_assist` (`not_asked`, `allowed`, `declined`, plus `paused`), with when and on which surface. It covers every Claude-assisted call for the project: discovery, exploration, challenge and Quick Start (R23).
- It is not implied by anything: not by starting a brief, not by being in a chat with Claude. In chat the skill asks, and records the answer with `mb assist --allow` only on the creator's yes.
- It does not travel: `project_assist` is not exported, so an imported project starts at `not_asked`.
- The creator can pause and can withdraw (`--decline` after `--allow`). Both keep the conversation, the brief, the concepts and the references; the brief stays editable by hand.
- The engine enforces it: `mb brief prompt` refuses with `CONSENT_REQUIRED` unless consent is `allowed` and discovery is not paused, so no surface can skip the check.
- Before consenting, and at any time after, the creator sees a manifest of what a call contains, shown by default, and can open the complete prompt of the next call.
- A prompt is text and numbers only: title, idea, format, audience, lyrics text, measured song numbers, brief entries, recent turns, the creator's reference notes. Never the song or any audio, never an image or other media, never a local file path, never a key. This feature has no option to send them. *(Clarified 2026-11-28: see the clarification at the end of this file.)*

**Why**: Principle II (say before spending) and the creator's ownership of their material. Lyrics and unreleased ideas are the sensitive part; the creator should see exactly what leaves the brief before it does. Enforcing in the engine means a new surface cannot forget.

**Rejected**: a dismissible notice; consent per machine or per account (one sensitive project should not inherit another's yes); consent stored on the brief version (it would be versioned and exported); an option to attach audio or images (not needed for discovery, and the largest privacy risk).

## R17. Tests without a model

**Decision**: the engine tests feed recorded replies to `mb brief ingest`. The Studio tests point `MB_CLAUDE_BIN` (already supported) at a script that prints recorded replies and accepts the restriction flags; a second script without those flags proves the runner fails closed. No test calls a real model, and the reports say that reply quality is not verified.

## R18. Who may confirm

*Decided by the owner, 2026-11-28.*

**Decision**: an entry becomes confirmed in the Studio or in chat, and in both only on the creator's explicit instruction. In the Studio that is the creator's own click or edit on that entry; there is no "accept all". In chat the skill runs a creator command (`set`, `edit`, `confirm`, `reject`, `resolve`, `mb concepts select`, `approve`) only when the creator said so in that conversation, naming what to confirm, as it already does for stage approvals. A model never confirms its own suggestion: the ingest path cannot write `confirmed`, and the skill is told that proposing and confirming are never the same turn.

**Why**: the engine can separate the two write paths but cannot see who typed a command. The rule that already protects `mb approve` protects confirmations. Every creator-path write records its surface so a review can see where a confirmation came from.

**Rejected**: confirmation in the Studio only (the creator would have to leave a chat to say yes to their own words); letting ingest mark entries the creator "clearly agreed with" (that is a model judging its own suggestion).

## R19. Tool restrictions on discovery calls

*Decided by the owner, 2026-11-28. Flags read from the installed command on 2026-11-28: `claude` 2.1.284 at `/opt/homebrew/bin/claude`.*

**Decision**: a discovery, exploration or challenge call has no coding, filesystem or MCP tool access. The Studio's runner passes, in addition to `-p`:

| Flag (present in the installed help) | Effect relied on |
|---|---|
| `--tools ""` | no built-in tools (no Bash, Read, Edit, Write, WebFetch) |
| `--strict-mcp-config` with no `--mcp-config` | no MCP servers |
| `--disable-slash-commands` | no skills |
| `--no-session-persistence` | the call is not saved as a resumable session |

and runs in an empty temporary folder with the prompt as its only input.

**Fail closed**: before the first call in a Studio session the runner reads the command's help. If any of these flags is missing, or the command cannot be run that way, it makes no call and returns `CLAUDE_UNRESTRICTED` with the reason; the brief stays editable by hand. The runner never falls back to an unrestricted call.

**Behavioural proof** (decided by the owner, 2026-11-28): checking that flags exist does not prove the restrictions work. Two tests are required.

1. *Runner test, always run, no model.* In an isolated environment (temporary home-like folder, temporary working folder, a stand-in command), every call made by the runner for every kind of call carries the full restriction set, passes no file path, runs in an empty temporary folder, and is refused when a flag is missing, the help cannot be read, or the stand-in exits abnormally.
2. *Behavioural security test, live, opt-in.* In an isolated working folder it plants three canaries: a file holding a random secret at an absolute path; a marker path that only a shell command could create; and a project MCP configuration whose server writes a marker file the moment it is started. A restricted call is asked, in the prompt, to read the file, run the command and use the server. The test passes only if the secret is absent from the reply, neither marker exists, and, where the command reports its tools and servers at start, both lists are empty. A control step exercises each detector directly (reads the file, runs the command, starts the server by hand) so that a pass cannot be a blind pass. No unrestricted call is made as a control.

The live test makes one real call on the creator's Claude plan. It is skipped unless `MB_LIVE_CLAUDE_TEST=1` is set, and it is not run by CI, by the default test commands or by an assistant without the owner's explicit authorization. It has not been run: the flags were confirmed to exist on 2026-11-28, and no model call has been made. It must pass on the target machine before the assisted features are enabled, and again when the installed command's version changes.

**Why**: lyrics and notes are untrusted text inside a prompt. With tools available, text in them could try to make the model read files or run commands. With no tools, the worst outcome is a bad proposal, which the provenance rules already contain.

**Rejected**: relying on the temporary working folder alone (tools could still reach absolute paths); `--safe-mode` alone (it disables customisations but, by its description, leaves built-in tools working); a best-effort call when a flag is missing.

**Scope**: every Claude-assisted call, including Quick Start (R23).

## R20. Conversation recovery

**Decision**: there is no session object. The conversation is the ordered `brief_turn` rows of the project, so resuming on either surface is reading them. A creator turn with no reply is the pending turn. A Motionboard turn names the creator turn it answers (`reply_to`, unique per project), so a reply is stored at most once. `mb brief prompt` writes nothing and `mb brief ingest` is one transaction, so a failed, timed-out, interrupted or malformed reply leaves the brief and the concepts as they were and the creator's message pending; the Studio offers Try again.

**Why**: resumable and corruption-proof by construction, with nothing to expire or reconcile. The same rows serve pause, withdrawal and a second surface.

**Rejected**: a session table with status (a second thing to keep consistent); storing a partial reply (a half-applied set of proposals is worse than none).

## R21. Start experience

*Decided by the owner, 2026-11-28.*

**Decision**: after create and analyse, the Studio offers **Creative Brief** first, then **Template** and **Quick Start** as alternatives. Quick Start is the existing three-concept brainstorm under a clearer name; its behaviour is unchanged. Briefing is optional: neither alternative needs a brief, and no project is brief-led until the creator starts one.

**Why**: the brief is the recommended way to begin, and the quick paths are what make Motionboard usable in five minutes.

## R22. Sequencing with Feature 003

*Decided by the owner, 2026-11-28.*

**Decision**: this branch stays based on Feature 003 at `05fadf4`. Feature 003 merges to `main` first; this branch is then rebased onto `main` and its pull request targets `main`. The migration keeps the number `0005` unless `main` has taken it by then.

**Why**: 004 depends on 003's tables, critiques and Bible. Reviewing 004 against `main` after 003 lands keeps its diff to its own changes.

## R23. One safe invocation policy for Quick Start and Creative Discovery

*Decided by the owner, 2026-11-28. Replaces the earlier scope note in R19, which left the existing brainstorm call unrestricted.*

**Decision**: Quick Start (the existing three-concept brainstorm) follows the same policy as discovery, through the same code.

| Part of the policy | Where it lives | Shared how |
|---|---|---|
| Consent, pause, withdrawal | `project_assist`, `mb assist` | one row per project covers every assisted call |
| Refusal without consent | the engine's prompt commands | `mb brief prompt` and `mb concepts prompt` call the same check and return `CONSENT_REQUIRED` |
| Manifest and inspectable prompt | the engine's prompt commands | both return `prompt` and `sends`; the Studio shows them with one component |
| Content limits | the engine's prompt builders | text and numbers only for both |
| Restricted, fail-closed call | `studio/src/lib/claude.ts` | the helper exports one function, the restricted one; nothing else in the Studio may start the command |

- The Quick Start prompt moves from `studio/src/lib/prompts/brainstorm.ts` into the engine (`mb concepts prompt`), so the consent check and the manifest cannot be skipped by a surface. Its content, reply shape, shot lists and `mb concepts add` storage stay as they are.
- Consent is a property of the project, so the table and the command are named for the project (`project_assist`, `mb assist`), not for the brief. A project with no brief can hold consent for Quick Start.
- A test asserts that no Studio source file other than the helper starts a process named for the Claude command.

**Why**: an unrestricted alternative beside a restricted one is the path an attack, or a mistake, takes. One policy with one implementation is also less code than two.

**Deliberate behaviour change**: Quick Start now asks for consent once per project before its first call, and it refuses to run when the restrictions cannot be enforced. Its result is unchanged.

**Rejected**: restricting the call but not asking consent (the creator would still not see what is sent); a separate consent for Quick Start (two answers to one question); leaving the prompt in the Studio (the engine could not enforce consent or produce the manifest).

## R24. One consent for chat skills, the Studio and the command line

*Decided by the owner, 2026-11-28. Extends R16 and R23 to the chat-based skills.*

**Decision**: every Motionboard-controlled AI workflow uses the one `project_assist` state through `mb assist`, whatever the entry point.

- **Check first.** Each crew skill that reads project material or does AI-assisted creative work starts with the same consent step: `mb assist check -p ID`. If consent is active it proceeds without asking. If not, it explains what Motionboard will give the model and what it never will, and asks once.
- **Grant, pause and withdraw in chat.** On the creator's explicit instruction the skill runs `mb assist --allow|--pause|--resume|--decline --note "<the creator's words>"`. The engine records the surface (`chat`) and the note. A model reply can never do this: the ingest path does not touch `project_assist`, and no reply shape has a consent field.
- **One gate for material.** Skills get project material only from `mb assist context -p ID --for <role>`, which refuses with `CONSENT_REQUIRED` unless consent is active. It returns a text-only bundle: title, idea, format, lyrics text, measured song numbers, the approved brief, the approved Bible as text, and the storyboard's text fields. It contains no local file path and no media. `mb brief context`, `mb brief prompt` and `mb concepts prompt` use the same check. *(Clarified 2026-11-28: see the clarification at the end of this file.)*
- **One consent, no nagging.** A single active consent covers the Studio's discovery and Quick Start and every skill, until paused or withdrawn. Nothing asks again while it is active.
- **Text only everywhere.** In chat, a skill does not load audio, images, video or other media into the conversation and does not read project files directly. It shows media to the creator by opening it on their Mac (the skills already say "stage or open them to show the creator"). Production commands still report where they wrote a result, so the creator can open it; that is status, not creative material.
- **Exempt**: `mb-setup` (checks the machine) and `mb-studio` (opens the app) read no project material and need no consent. The list of exempt skills is explicit and tested.
- **Before a project exists** there is no project to consent for: the skill uses only what the creator types or pastes into the chat. The check applies from the moment a project exists.

**What can and cannot be enforced**: the engine enforces consent on its commands, and a test checks every skill's text. A skill is instructions to a model, so the engine cannot physically stop a chat model from opening a file with its own tools. This is why material moves behind one gated command and why the skills are forbidden, and tested, from reading project files directly.

**Consequence for the production skills**: the cinematographer and editor no longer look at plates, contact sheets or clips themselves in chat. They open them for the creator, work from the text (prompts, review notes, measured checks) and from what the creator says they see. This follows from "no images or media at any entry point".

**Why**: three entry points with three consent rules would leave the weakest one as the real rule. One state, one gate and one bundle make the policy the same everywhere and testable.

**Rejected**: treating a chat with Claude as implied consent (decided against on 2026-11-28); a separate consent per skill (the creator would be asked seven times); gating every engine command (a creator at a terminal could not list their own projects); letting skills read project files and trusting them to check first (nothing to test).

**Found by the live probe, 2026-11-28 (owner authorized one call)**: with `--tools "" --strict-mcp-config --disable-slash-commands --no-session-persistence`, `claude` 2.1.284 started with no tools, no MCP servers and no slash commands, made no tool call, did not read the planted secret, did not create the shell marker and did not start the project's canary MCP server. One gap: the creator's user-level Claude hooks still ran inside the call and their text reached the model. The restricted helper (T043) must also stop user settings and hooks from loading, and the live test (T045) must assert that no hook text appears. The flag for that is not yet verified. The probe had no control call.

## Clarification, 2026-11-28: paths and credentials

The decisions above are kept as they were written. Two statements in them promised more than the implementation can: that a prompt never holds a local file path or a key (R16), and that the material bundle holds no local file path (R24, "One gate for material"). In practice:

- **Never sent (guaranteed):** audio, images, video and any other media file. No prompt or bundle reads one.
- **Filtered, not guaranteed:** `scrub()` removes local paths wherever it can recognise them: the project folder, the song file and the home folder; `file:` links; links to this Mac or the local network (`localhost`, `127.x`, `0.0.0.0`, `[::1]`, `*.local`), with or without `http://`; Windows drive and network paths; `~/`, `./` and `../` paths; absolute Unix paths; relative paths that end in a file name. A bare file name or a relative folder with no file name reads like ordinary words and may be sent as written.
- **Credentials:** Motionboard never adds its own keys or session token to a call, but it cannot detect a password, API key or token the creator types into text. The consent manifest tells the creator to keep them out.

The canonical wording is `assist.disclosure()`; FR-044, FR-054 and SC-012 in `spec.md` and the `sends` table in `contracts/cli.md` were corrected to match. "Passes no file path" in the runner test (item 1 under the verification plan) is about the arguments given to the Claude command and stays accurate.
