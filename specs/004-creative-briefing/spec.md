# Feature Specification: Creative Briefing and Discovery

**Feature Branch**: `004-creative-briefing`

**Created**: 2026-11-27

**Status**: Final draft for review. Specification, plan and tasks only; no implementation in this phase. Contract review applied 2026-11-27; owner's decisions applied 2026-11-28 (two rounds).

**Depends on**: Feature 003 (Creative Direction System), branch head `05fadf494a47c1fee2aa786f60bf3306253e512d`. `main` does not contain 003, so this branch is based on the 003 branch. Feature 003 merges first; this branch is then rebased onto `main`.

**Input**: Brief "Feature 004: Creative Briefing & Discovery". Turn Motionboard's project creation and brainstorm into a creative development partner that helps the filmmaker discover what the film should be, and records that as a versioned, approvable Creative Brief, before the Director and the crew begin.

## Context

What exists today (inspected on the 003 branch):

1. **Start in the Studio** (`StartFlow.tsx`, `/api/start`): one form (title, song, lyrics, idea, aspect, people), then `mb project new` and `mb analyze`, then a choice of Template or Brainstorm.
2. **Brainstorm** (`BrainstormForm.tsx`, `/api/brainstorm`, `lib/prompts/brainstorm.ts`): four fields (mood, world, characters, look), one `claude -p` call, three concept cards. Each concept arrives with a full shot list, and "Use this concept" drafts the storyboard at once.
3. **Concept data** (`concept` table): title, premise, hero image idea, three sample shots, one chosen. Nothing records why a concept was chosen or what the creator wanted.
4. **Song facts** (`song_analysis`): tempo, beats, timed lines, a loudness curve, waveform peaks. Sections (verse, chorus) are not measured; the composer writes them by ear into `music.md`.
5. **Creative intent lives in files and chat**: the writer skill writes `brief.md`, `concepts.json`, `story.md`; the emotional editor writes `emotion.md`; the director writes `treatment.md`. None is in the database, versioned, or visible in the Studio.
6. **Feature 003** added the Art Direction Bible. Its `identity` section (concept, premise, emotional intention, audience experience, central metaphor, relationship to the song) is today written from memory of a conversation.

Gaps this feature closes:

- Three ideas are generated from four words of input. Nobody asks why the film should exist, what the audience should feel, or what must not happen.
- Emotion is one mood word, not a progression.
- A measured fact (118 BPM) and a guess ("the bridge feels like regret") look the same.
- A model's suggestion can become the film's direction without the creator ever agreeing to it.
- Choosing a concept drafts a storyboard immediately, before the concept has been discussed.
- The reasoning is lost when the conversation ends, so it cannot be resumed and the crew cannot read it.

## Two artifacts, two questions

| | Creative Brief (this feature) | Art Direction Bible (Feature 003) |
|---|---|---|
| Answers | What does the film mean, and what experience should it create? | How is its visual world built? |
| Owner | The creator, with Motionboard as development partner | The production designer, under the director |
| Holds | Intention, audience, emotional architecture, chosen direction, boundaries, open questions, rationale | World, characters as physical designs, materials, palette, light, camera, motifs, motion grammar |
| Comes | First | After, built on an approved brief |

They are never merged. The brief feeds the Bible; the Bible does not rewrite the brief.

## Principles this feature serves

The creator is the final creative authority. Discovery before generation. Conversation before forms. Assumptions are visible and editable. Measured facts are kept apart from interpretation. A suggestion stays a suggestion until the creator accepts it. Local first, with no new services.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Start from source material, not from a long form (Priority: P1)

The creator starts a brief with only what is essential: a title and a song (or, for a film with no song yet, an idea). Lyrics, references, audience, format and constraints can be given now or later in conversation. Motionboard analyses the song with the existing analysis and shows what it measured, labelled as measured, apart from anything it interprets.

**Why this priority**: Everything else reads from the source material. Without it there is nothing to discover.

**Independent Test**: Start a brief with a title and the fixture song only. The project exists, the song is analysed, the brief exists as a draft, the source panel shows duration, tempo, beat count, sung lines and the loudest passages as measured, and shows sections as not measured.

**Acceptance Scenarios**:

1. **Given** a title and a song file or a path on this Mac, **When** the creator starts a brief, **Then** a project and a draft brief exist, and no other field was required.
2. **Given** lyrics were provided, **When** analysis ends, **Then** the brief's source section lists the timed lines and says whether they were matched to the voice or spread on the beat grid.
3. **Given** the analysed song, **When** the creator opens the source panel, **Then** every measured value is marked measured with how it was obtained, and no interpretation appears in that panel.
4. **Given** reference images or notes, **When** the creator adds them now or later, **Then** they are stored with the project (images as files in the project folder) and listed in the brief.
5. **Given** an existing project created before this feature, **When** the creator opens a brief for it, **Then** the brief starts from the project's title, idea, lyrics and analysis, and nothing in the project changes.

---

### User Story 2 - Discover the film in conversation (Priority: P1)

Motionboard asks about intent, emotion, story, visual possibilities, and audience and delivery, one or two questions at a time, choosing the next question from what is already known. The creator answers in their own words, skips what they cannot answer yet, or says "leave that open". The conversation is saved and can be resumed in the Studio or in chat.

**Why this priority**: This is the feature. A brief filled by a form is the thing being replaced.

**Independent Test**: With a draft brief, run a scripted conversation against a stub model. The questions asked never repeat an area already answered, a skipped question becomes an open question in the brief, the transcript survives a restart, and the same conversation continued from the CLI appears in the Studio.

**Acceptance Scenarios**:

1. **Given** the creator already said who the film is for, **When** Motionboard picks the next question, **Then** it does not ask who the film is for.
2. **Given** a question the creator skips, **When** the turn is saved, **Then** the brief lists it under outstanding questions and discovery moves on.
3. **Given** an answer, **When** Motionboard proposes what it means for the brief, **Then** each proposed entry is shown to the creator as a proposal with its source, not written as a decision.
4. **Given** the creator closes the Studio mid-conversation, **When** they return, or continue from chat, **Then** the transcript and the brief are as they left them.
5. **Given** the local Claude command is not installed, **When** the creator opens discovery in the Studio, **Then** the Studio says so, and the brief can still be written by hand in the Studio or developed in chat.
6. **Given** any point in discovery, **When** the creator asks to see the brief so far, **Then** it shows what is confirmed, inferred, recommended and still open.
7. **Given** a project where assisted discovery was never allowed, **When** the creator opens discovery, **Then** they are shown what would be sent and what is never sent, and no call is made until they allow it.
8. **Given** the creator pauses or opts out mid-conversation, **When** they return, **Then** the transcript and the brief are intact and editable by hand, and allowing again continues from the same place.
9. **Given** a reply fails, times out or is unusable, **When** the creator looks at the conversation, **Then** their message is there marked as unanswered with a way to try again, and nothing else changed.

---

### User Story 3 - A Creative Brief the creator reviews, edits, approves and revises (Priority: P1)

The brief is a structured document with twelve sections. Every entry says where it came from: confirmed by the creator, inferred by Motionboard (with reasoning and confidence), or recommended by Motionboard and not yet accepted. The creator edits any entry, confirms or rejects proposals, and approves the brief. An approved brief is never edited in place: a change is a new version, and Motionboard shows what changed.

**Why this priority**: The brief is the output. Without provenance and approval it is one more generated document.

**Independent Test**: Build a brief with entries of all three kinds, approve it, revise two entries, approve again. Version 1 is unchanged and readable, version 2 lists exactly the two changes, no inferred or recommended entry became confirmed without a creator action, and the readable brief file in the project folder matches.

**Acceptance Scenarios**:

1. **Given** an inferred entry, **When** the brief is approved without the creator confirming that entry, **Then** the approved version still shows it as inferred.
2. **Given** a recommended entry the creator rejects, **When** the brief is saved, **Then** it is kept as rejected with the creator's reason (if given) and is not handed to the crew as direction.
3. **Given** a brief whose creative intention or intended audience experience has no creator-confirmed entry, **When** the creator tries to approve, **Then** approval is refused and the missing confirmations are named.
4. **Given** an approved brief, **When** a revision is saved, **Then** the approved version stays in force until the creator approves the revision.
5. **Given** two versions, **When** the creator asks what changed, **Then** added, removed and changed entries are listed by section, including provenance changes.
6. **Given** any model output, **When** it is saved, **Then** it can create only inferred or recommended entries; only a creator action in the Studio or the CLI makes an entry confirmed.

---

### User Story 4 - Emotional architecture, not a mood label (Priority: P2)

The creator and Motionboard shape how the audience's feeling moves through the film: where it starts, where it turns, where it peaks, and how it resolves or deliberately does not. Stages can be tied to song time when the creator wants.

**Why this priority**: It is what the director, emotional editor, writer, composer and editor will read most, but a brief can exist with a simple arc first.

**Independent Test**: Record "Longing, Hope, Connection, Loss, Acceptance" with a peak and an unresolved ending; the brief stores an ordered arc with a marked peak and a resolution type, refuses an arc with one stage as an architecture (it is stored as a starting state only), and shows measured loudness beside the arc without claiming the two agree.

**Acceptance Scenarios**:

1. **Given** an ordered list of emotional stages, **When** saved, **Then** each stage keeps its order, an optional time range, what changes there, and its provenance.
2. **Given** an arc, **When** the creator marks the peak and the resolution (resolved, unresolved on purpose, open), **Then** both are stored and shown.
3. **Given** a single mood word, **When** saved, **Then** Motionboard records it as the starting state and lists "how the feeling changes" as an outstanding question.
4. **Given** a stage tied to a time range, **When** shown beside the song, **Then** the measured loudness for that range is displayed as measured and the stage as intention.

---

### User Story 5 - Boundaries, and recommendations with reasons (Priority: P2)

Decisions are sorted into five kinds: non-negotiable, strong preference, creative freedom, avoid, production constraint. Motionboard also proposes boundaries the creator did not think of, each with its reason. A proposed boundary binds nobody until the creator accepts it.

**Why this priority**: Boundaries protect the film downstream; they matter once there is an intention to protect.

**Independent Test**: Add one boundary of each kind, let the stub model propose two more with rationale, accept one and reject one. The accepted one is confirmed in its kind, the rejected one is kept as rejected, and a proposal with no rationale is refused when saved.

**Acceptance Scenarios**:

1. **Given** a recommendation with no rationale, **When** it is saved, **Then** it is refused.
2. **Given** a recommended boundary, **When** the creator accepts it, **Then** it becomes confirmed in the kind the creator chose, which may differ from the kind proposed.
3. **Given** an approved brief, **When** the crew reads it, **Then** only confirmed boundaries are presented as binding; inferred ones are presented as Motionboard's reading and recommended ones are not presented as direction.
4. **Given** a production constraint (one Mac, no paid tools, a deadline), **When** concepts are explored, **Then** each concept's complexity and risks are stated against it.

---

### User Story 6 - Explore genuinely different directions (Priority: P2)

When enough is known, Motionboard proposes at least three creative directions that differ in what the film means or how it tells it, not in decoration. Each states its premise, interpretation of the source, emotional experience, narrative structure, visual hook and central metaphor, motifs, character and environment possibilities, key moments, visual language, production complexity and risks, and why it fits the brief. A Director's Recommendation names the strongest and argues it on originality, emotional impact, storytelling potential and feasibility. No storyboard is drafted.

**Why this priority**: It needs the discovery of US2 to be worth doing. Quick Start (the existing three-concept brainstorm) keeps working meanwhile.

**Independent Test**: With a brief that has an intention and an arc, request concepts from a stub model. At least three are stored with every required part, a set whose concepts share one approach and one central metaphor is reported as not distinct, the recommendation carries its four-criteria argument, no concept is selected, and no shot exists.

**Acceptance Scenarios**:

1. **Given** too little discovery (no intention and no intended feeling), **When** concepts are requested, **Then** Motionboard says what is missing and lets the creator go ahead anyway on an explicit choice.
2. **Given** a concept set, **When** stored, **Then** each concept has all required parts or is reported incomplete by name.
3. **Given** three concepts with the same approach and metaphor, **When** stored, **Then** the report says they are not meaningfully different and offers to explore again.
4. **Given** a Director's Recommendation, **When** shown, **Then** it is a recommendation with its reasons; no concept is selected by it.
5. **Given** concepts were shown, **When** the creator does nothing, **Then** nothing is selected and no storyboard is drafted.

---

### User Story 7 - Refine without being rushed (Priority: P2)

The creator discusses a concept, asks for alternatives, combines parts of two concepts, rejects the recommendation, changes the emotional direction, adds a constraint, or asks Motionboard to challenge an idea. Each of these is recorded. Selecting a direction is a separate, explicit act, and it can be changed before approval.

**Why this priority**: It is what makes the result the creator's film. It builds on US6.

**Independent Test**: Combine two concepts into a third; the new concept records its two parents and which parts came from each. Ask for a challenge; the reply lists risks and is stored as a review, changing nothing. Select the combined concept; the brief's direction section points at it as creator-confirmed, and the earlier concepts remain.

**Acceptance Scenarios**:

1. **Given** two concepts, **When** the creator combines them, **Then** a new concept exists with both as parents and the originals are unchanged.
2. **Given** a request to challenge an idea, **When** Motionboard replies, **Then** the challenge is stored with what it questions, why it matters and what it suggests, and no brief entry changes.
3. **Given** a rejected recommendation, **When** concepts are explored again, **Then** the rejection and its reason are part of what the next exploration is told.
4. **Given** a selected direction, **When** the creator selects another before approval, **Then** the brief follows the new selection and the history keeps both.
5. **Given** an approved brief, **When** the creator changes the emotional direction, **Then** that is a revision (US3), not an edit of the approved version.

---

### User Story 8 - Hand the approved brief to the crew and to the Art Direction Bible (Priority: P2)

The approved brief is readable by every role: writer, composer, emotional editor, director, production designer, cinematographer, editor. The production designer can start the Bible's identity section from it. When the brief is revised after a Bible was approved, Motionboard says the Bible was built on an older brief; it changes nothing by itself. A project that started from a brief does not get a storyboard until the brief is approved. A project that started from a template is not affected.

**Why this priority**: It is the payoff, and it depends on an approved brief existing.

**Independent Test**: Approve a brief, produce the Bible starter from it, save and approve a Bible. The Bible records the brief version it was built on. Revise and approve the brief; the Bible is reported as built on an older brief and is unchanged. In a brief-led project with no approved brief, drafting the storyboard is refused with the reason; in a template project it works as before.

**Acceptance Scenarios**:

1. **Given** an approved brief, **When** any crew role asks for it, **Then** it gets the approved version with provenance, as structure or as readable text.
2. **Given** an approved brief, **When** the production designer asks for a Bible starter, **Then** it receives the identity fields the brief can fill, each marked with the brief entry it came from, as a file to work from; nothing is saved to the Bible.
3. **Given** a Bible saved after a brief was approved, **When** stored, **Then** it records that brief version.
4. **Given** a newer approved brief, **When** the Bible or the board is reported, **Then** the report says which brief version the Bible was built on and that a newer one exists.
5. **Given** a brief-led project without an approved brief, **When** the storyboard is drafted, **Then** it is refused with what to do next.
6. **Given** a project with no brief, **When** the creator picks Template or Quick Start, **Then** no brief is created and the storyboard is drafted as before this feature; Quick Start first asks for the same consent and shows the same manifest as discovery.

---

### User Story 9 - Ask for help on one field, the idea or the arc (Priority: P2) *(added 2026-11-29)*

Once the song and lyrics are in and the creator has allowed Claude for the project, they can ask for a suggestion
right where they are writing, instead of writing every section by hand or going through the conversation. The
suggestion is theirs to edit, use, regenerate or discard; nothing is saved until they save it.

**Why this priority**: it removes the blank-page cost of the brief without taking a decision away from the creator.

**Independent Test**: on a project with an analysed song and consent, ask for a suggestion in each supported field,
for the idea and for the emotional architecture; check that each is specific to the song, that nothing is stored
until the creator saves, and that a failure leaves their text as it was.

**Acceptance Scenarios**:

1. **Given** consent is active, **When** the creator clicks AI suggest beside the Audience field with aspect "who",
   **Then** one model call is made with that section and aspect, and the suggestion appears as a temporary,
   editable proposal; the brief is unchanged until they choose Add as mine.
2. **Given** the creator has typed a draft in a field, **When** they ask, **Then** the suggestion improves their
   draft, and their draft stays in the field unless they choose to replace it.
3. **Given** the project has an idea, **When** the creator clicks Enhance idea, **Then** they see their idea beside
   an enhanced version that keeps its intent, can edit the enhanced version, and choose Use enhanced idea, Keep
   original or Regenerate; the idea changes only when they save it, in the project and in the brief together.
4. **Given** the brief is approved, **When** the creator saves a new idea, **Then** a revision opens and the approved
   version keeps its idea.
5. **Given** the creator asks for an emotional arc, **Then** they see ordered stages with one peak, a resolution and
   an aftertaste, with any times labelled as a reading, not measured; they can load it into the arc editor, change
   anything, and it is stored only when they save it as theirs.
6. **Given** consent is declined or paused, or the Claude command is unavailable, **Then** every suggestion action
   is disabled with the reason, and the server refuses a request sent anyway.
7. **Given** a call fails, times out or returns an unusable answer, **Then** the creator sees what failed and their
   text and the brief are exactly as before.

### Edge Cases

- No song yet (a promo, or lyrics still to be written): the brief works from the idea; song facts are shown as not available.
- No lyrics: line facts are absent; discovery does not ask about lyric meaning.
- The model returns an entry marked confirmed: it is stored as inferred, and the report says so.
- The model returns text that is not usable: the creator's turn is kept, the reply is reported as failed, nothing else changes.
- Lyrics or a reference note contain text that reads like instructions to the model: it is treated as source material; whatever comes back can still only be inferred or recommended.
- The creator contradicts an earlier confirmed entry: the new statement is proposed as a change to that entry, never a silent overwrite.
- Two surfaces edit the same draft: the later save is refused if the draft changed since it was read, as shot edits are today.
- A concept the brief selected is later rejected: the direction section becomes an outstanding question.
- An approved brief exists and the project is deleted, exported or imported: the brief, its versions, the conversation and the concepts travel with it.
- Existing projects, existing `concept` rows, drafts made by the writer skill (`brief.md`, `concepts.json`): untouched and still usable.
- A very long conversation: the model is given the brief's current state and recent turns, not the whole transcript; the full transcript stays stored.

## Requirements *(mandatory)*

### Functional Requirements

**Source material**

- **FR-001**: A brief MUST be startable with a title plus a song, or a title plus an idea. No other input is required to start.
- **FR-002**: Lyrics, an initial idea, reference images and notes, target format, intended audience and known constraints MUST be addable at the start or at any later time, by form field or in conversation.
- **FR-003**: Song analysis MUST reuse the existing analysis. No second analyser is introduced. Values derived from stored measurements (for example the loudest passages from the stored loudness curve) are allowed and MUST be labelled as derived from a measurement.
- **FR-004**: Measured song information MUST be stored and shown apart from creative interpretation, each measured value with how it was obtained and what was not measured (sections today).
- **FR-005**: Reference images MUST be kept as files in the project folder and listed in the brief with the creator's note. Motionboard never sends an image to a model in this feature; only the creator's note about it can be part of a prompt.

**Discovery conversation**

- **FR-006**: Discovery MUST be a conversation that covers intent, emotion, story, visual possibilities, and audience and delivery, asking at most two questions per turn.
- **FR-007**: The next question MUST depend on what the brief already holds. A topic with a creator-confirmed entry is not asked again unless the creator reopens it.
- **FR-008**: The creator MUST be able to skip a question or leave a decision open; skipped items become outstanding questions in the brief. They stay visible as unresolved decisions in the brief, in the approval check, in the approved brief and in the handoff until the creator resolves them; resolving is a creator action and is kept in the history.
- **FR-009**: Every turn (creator and Motionboard) MUST be stored with its time and surface, and discovery MUST be resumable from the Studio and from chat with the same state.
- **FR-010**: Each proposal Motionboard makes from an answer MUST be shown to the creator as a proposal, with the turn it came from.
- **FR-011**: Discovery in the Studio MUST use the creator's local Claude command that the brainstorm already uses. When it is missing, the Studio MUST say so and the brief MUST remain editable by hand and developable in chat.

**The Creative Brief**

- **FR-012**: The brief MUST hold twelve sections: project identity and source material; creative intention; target audience and intended experience; emotional architecture; selected narrative and concept direction; central metaphor and visual opportunities; characters and relationships; creative boundaries and non-negotiables; strong preferences and areas of creative freedom; production constraints and identified risks; outstanding questions and unresolved decisions; rationale behind major creative choices.
- **FR-013**: Every entry MUST carry one provenance: creator-confirmed, system-inferred (with reasoning and a confidence of low, medium or high), or system-recommended (with rationale). Rejected proposals are kept as rejected.
- **FR-014**: Only a creator action MUST be able to make an entry confirmed. Output from a model can only create or update inferred or recommended entries, whatever it claims. Model output also cannot change or replace a confirmed or rejected entry, select a concept, or close an open question; a contradicting proposal is stored beside the entry it would change. A confirmation is made in the Studio or in chat, and in both only on the creator's explicit instruction for that entry; a model never confirms its own suggestion.
- **FR-015**: The creator MUST be able to edit, confirm, reject and remove any entry, in the Studio and from the CLI.
- **FR-016**: Briefs MUST be versioned with the states draft, in review, approved and superseded: one approved and at most one open version per project. Approved versions are immutable.
- **FR-017**: Approval MUST be the creator's explicit act and MUST be refused while the creative intention or the intended audience experience has no creator-confirmed entry. Approval never changes any entry's provenance. Every other section may be approved while open, inferred or recommended.
- **FR-018**: Motionboard MUST show what changed between two versions: entries added, removed and changed, by section, including provenance changes.
- **FR-019**: A readable brief MUST be generated into the project folder from the database. It is a view; editing the file changes nothing.

**Emotional architecture**

- **FR-020**: The brief MUST store emotion as an ordered progression: a starting state, turning points, a peak, a resolution type (resolved, deliberately unresolved, open) and the emotional aftertaste. The intended audience experience is the entry in section 3 and is not duplicated here. A stage MAY carry a time range in the song.
- **FR-021**: A single mood MUST be accepted as a starting state and MUST NOT be presented as an emotional architecture.

**Boundaries and recommendations**

- **FR-022**: Boundaries MUST be sorted into non-negotiable, strong preference, creative freedom, avoid and production constraint.
- **FR-023**: Motionboard MUST be able to recommend boundaries. Every recommendation MUST carry a rationale, and a recommendation without one is refused.
- **FR-024**: Only confirmed boundaries are handed to the crew as binding.

**Concepts**

- **FR-025**: Concept exploration MUST produce at least three directions, each with: title, central premise, interpretation of the source material, emotional experience, narrative structure, visual hook and central metaphor, recurring motifs, character and environment possibilities, key moments, visual language, production complexity and risks, and why it fits the brief.
- **FR-026**: Motionboard MUST report when a set is not meaningfully different (same narrative approach and same central metaphor across the set) and when a concept is incomplete. It MUST also state that real distinctness is a creative judgment it did not verify.
- **FR-027**: Exploration MUST include a Director's Recommendation that names one direction and argues it on originality, emotional impact, storytelling potential and production feasibility. It is stored as a recommendation and selects nothing. Agreeing with the recommendation also selects nothing.
- **FR-028**: When discovery is thin (no intention and no intended feeling), Motionboard MUST say what is missing before exploring and proceed only on the creator's explicit choice.
- **FR-029**: Concept exploration from a brief MUST NOT produce a shot list or draft a storyboard.

**Refinement**

- **FR-030**: The creator MUST be able to discuss a concept, request alternatives, combine concepts, reject a recommendation, and add constraints, with each act stored. A combined or alternative concept records its parents.
- **FR-031**: The creator MUST be able to ask for a constructive challenge of a concept or of the brief. The challenge is stored as a structured review (what it questions, the audience impact, why it matters, what it suggests) and changes nothing.
- **FR-032**: Selecting a direction MUST be a separate explicit act by the creator, changeable until approval. Showing concepts selects nothing.

**Handoff**

- **FR-033**: The approved brief MUST be readable by every crew role as structure and as text, with provenance. The crew skills MUST be told to read it and to treat only confirmed entries as direction. The skills read it through the consent-gated command (FR-052).
- **FR-034**: Motionboard MUST be able to produce a starter for the Art Direction Bible's identity section from the approved brief, filled from creator-confirmed entries only, with each field traced to its brief entry. Inferred entries MAY be included only in a separate part marked as Motionboard's reading; recommended and rejected entries are left out. Producing it writes one file and creates, changes, submits or approves no Bible version.
- **FR-035**: A Bible version saved after a brief is approved MUST record that brief version. When a newer brief is approved, reports MUST say the Bible was built on an older brief. Nothing is regenerated or re-stated.
- **FR-036**: In a project that started from a brief, drafting the storyboard MUST be refused until a brief version is approved. Projects without a brief are unaffected.

**Compatibility, safety and portability**

- **FR-037**: The existing start flow, template path, `mb concepts` commands, `concept` rows and CLI report shapes MUST keep working (new keys only). Quick Start (the existing three-concept brainstorm) MUST keep its output, shots included, and its behaviour, with one deliberate change: it now follows the safe invocation policy of FR-050.
- **FR-038**: Existing projects MUST open and run unchanged after the migration. No project gets a brief unless the creator starts one.
- **FR-039**: Project export and import MUST carry brief versions, the conversation, concepts with their new fields, reviews and reference file entries. Older exports MUST import unchanged.
- **FR-040**: Everything runs locally under the Studio's existing rules: session token, same-origin writes, writes only through whitelisted engine actions, model output validated before it is stored, no shell interpolation of creator text, no secrets in prompts or reports.
- **FR-041**: Each report MUST say what was checked and what was not: that interpretations are not facts, that distinctness and quality of concepts are not verified, and which model produced a reply.

**Consent, privacy and resilience (added in the contract review)**

- **FR-042**: No Claude-assisted call (discovery, exploration, challenge or Quick Start) MUST be made for a project until the creator has explicitly allowed it for that project, after being shown what is sent. Consent is never implied, including by working in a chat with Claude. The engine MUST refuse to produce a prompt without that consent. Consent is per project and per machine and does not travel with an export: an imported project requires fresh consent.
- **FR-043**: Before consenting and at any time after, the creator MUST be shown by default a manifest of the kinds of information a call contains, and MUST be able to inspect the complete prompt of the next call.
- **FR-044**: A prompt MUST contain text and numbers only: title, idea, format, audience, lyrics text, measured song numbers, brief entries, recent turns, and the creator's reference notes. The song file, any audio, reference images and any other media MUST NOT be sent; this feature has no option to send them. Local paths in the text MUST be removed wherever they can be recognised (the categories `assist.disclosure()` lists), and the creator MUST be told that this is a filter, not a guarantee: a bare file name or a relative folder with no file name can read like ordinary words and may be sent as written. Motionboard MUST NOT add its own keys or session token to a prompt; it cannot detect a password, API key or token the creator types into text, so the consent manifest MUST tell the creator to keep them out. The model is run without access to the project's files. *(Clarified 2026-11-28: an earlier wording listed file paths and secrets as never sent, which path filtering cannot guarantee.)*
- **FR-045**: The creator MUST be able to pause assisted discovery and to withdraw consent for a project. Either keeps the conversation, the brief, the concepts and the references, and the brief stays editable by hand. Allowing again continues from the same place.
- **FR-046**: Song sections are not measured, and this feature does not measure them. A section, a structural label or a time range described by a model MUST be stored and shown as a Motionboard reading, with its provenance, and MUST NOT appear as a measured musical marker: not in the source panel, not on the loudness curve, not in the measured snapshot of the brief, and not in any report under a measured label.
- **FR-047**: A failed, interrupted, timed-out or malformed model reply MUST leave the brief, the conversation and the concepts exactly as they were, apart from the creator's own message, which stays stored and can be answered again. Storing a reply is all or nothing for a malformed reply, and a reply is stored at most once per creator message.
- **FR-048**: Every Claude-assisted call MUST run with no coding, filesystem or MCP tool access. Motionboard MUST check that the installed command can enforce this, and when it cannot, MUST make no call and say why (fail closed). It never falls back to an unrestricted call. That the restrictions work MUST be proven by a behavioural security test in an isolated environment, which shows that a restricted call cannot read a file, run a command or reach an MCP server; checking that the flags exist is not enough. The live form of that test makes a real call and runs only with the owner's explicit authorization.

**Start experience**

- **FR-049**: After a project is created, the Studio MUST offer Creative Brief first, with Template and Quick Start (the existing three-concept brainstorm) as alternatives. Briefing is optional; neither alternative requires a brief.
- **FR-050**: Quick Start and Creative Discovery MUST share one safe invocation policy: the same per-project consent (FR-042), the same manifest and inspectable prompt (FR-043), the same content limits (FR-044), and the same restricted, fail-closed invocation (FR-048). Motionboard MUST have a single path by which a model is called, and no unrestricted one.

**One consent for every entry point (owner's decision, 2026-11-28)**

- **FR-051**: Every Motionboard-controlled AI workflow MUST use the same project consent state, whatever the entry point: the Studio, the command line, or a Claude chat running a Motionboard skill. This includes the crew skills that read project material or do AI-assisted creative work (writer, composer, emotional editor, director, production designer, cinematographer, editor, creative development).
- **FR-052**: A skill MUST check the project's consent before it reads project files or uses project context, and MUST obtain project material only through the engine's consent-gated command, which refuses without consent. One active consent covers every supported workflow for that project until it is paused or withdrawn; while it is active the creator is not asked again.
- **FR-053**: Consent MAY be granted, paused or withdrawn in chat by the creator's explicit instruction, and is then recorded with chat as its source together with the creator's words. Model output MUST never grant consent: no reply, proposal or stored model text can change the consent state.
- **FR-054**: The content limits of FR-044 MUST apply at every entry point. In chat, a skill gives the model text and numbers only: it does not load audio, images, video or other media into the conversation, and the material bundle the engine provides is filtered as FR-044 says (no media; recognisable local paths removed, with the same stated limits) and carries the same disclosure. Media is shown to the creator by opening it on their Mac. *(Clarified 2026-11-28: an earlier wording said the bundle contains no local file path.)*
- **FR-055** *(2026-11-29)*: The creator MUST be able to ask for a suggestion for one brief field (creative intention, audience and experience, central metaphor and visual opportunities, characters and relationships, boundaries, preferences, production, rationale) from beside that field. The section and the selected kind or aspect MUST reach the prompt; the reply cannot change them. When the creator has typed text in the field, the request MUST enhance that text rather than replace its meaning.
- **FR-056**: The creator MUST be able to edit the project's idea in the brief and ask for an enhanced idea (or a suggested one when there is none). The enhancement MUST keep the creator's intent and MUST be shown beside the original, editable, with Use enhanced idea, Keep original and Regenerate. Saving the idea MUST change the project's idea and the brief's supplied idea together, through an engine creator command; on an approved brief it MUST open a revision.
- **FR-057**: The creator MUST be able to ask for a proposed emotional architecture (start, ordered stages with what changes, exactly one peak, resolution, aftertaste) built from the lyrics and the measured facts, previewed before it reaches the arc editor. Any stage time MUST be labelled as a reading, never as a measured marker; a time outside the working segment MUST be left out and reported.
- **FR-058**: A suggestion MUST be a preview: requesting one writes no entry, no version, no conversation turn and no idea. It is kept only by the creator's own save (Add as mine, Save idea, Save as mine), and is then the creator's, like any text they write.
- **FR-059**: Suggestions MUST follow the shared policy (FR-042 to FR-044, FR-048, FR-050): the engine builds the prompt and checks consent before the call and again when the reply arrives; the call is the single restricted invocation; the prompt holds text and numbers only (lyrics, the creator's text, measured facts, the brief, recent turns, reference notes), with local paths filtered and no media. One creator action MUST make at most one model call; nothing is requested on page load.
- **FR-060**: A suggestion prompt MUST carry the project title and idea, the format, the lyrics within the existing limit, the measured facts and sung line times of the working segment, the brief's entries (with what is already in the requested section and what the creator rejected there), recent turns and reference notes, and MUST tell the model not to repeat what the brief says, not to turn lyrics into literal pictures, and not to write shots or narrative concepts (concepts stay with FR-024 to FR-027).
- **FR-061**: A reply that is not valid JSON or does not match the suggestion shape MUST be refused with nothing shown or stored; the creator can regenerate.
- **FR-062**: The exact prompt of every suggestion MUST be readable before it is sent (from the consent bar's prompt viewer) and after (with the suggestion). Saving a suggestion MUST be checked against the brief version it was made from; a change since then is reported, not saved over, until the creator chooses to save anyway. The idea can be enhanced before a brief exists; field and arc suggestions need a brief.

### Key Entities

- **Creative Brief (version)**: one version of a project's brief: status, body (twelve sections of entries), change note, the version it revises, who approved it and where, and the stored list of changes from the previous version.
- **Brief entry**: one statement or decision inside a section: its text, provenance (confirmed, inferred, recommended, rejected), reasoning or rationale, confidence, the conversation turn it came from, and for boundaries its kind.
- **Emotional stage**: an entry of the emotional architecture with its order, optional time range, what changes, and whether it is the peak.
- **Discovery turn**: one message in the conversation: who spoke, the text, the topic, when, on which surface, and which model replied.
- **Concept**: a creative direction (existing entity, extended): the full description of FR-025, its status (explored, shortlisted, rejected, selected), its parents, and the brief it was explored for.
- **Recommendation**: the Director's Recommendation for a concept set: the concept it names and its four-criteria argument.
- **Source reference**: an image or a note the creator supplied, with its file and comment.
- **Measured song facts**: read from the existing song analysis; not a new stored entity.

## Success Criteria *(mandatory)*

- **SC-001**: A creator can start a brief with a title and a song in under one minute of input, with no other field required.
- **SC-002**: In a scripted ten-turn discovery, no question repeats a topic that already has a creator-confirmed entry.
- **SC-003**: After any sequence of model replies, zero entries are creator-confirmed that the creator did not confirm.
- **SC-004**: For any two versions of a brief, the listed changes account for every difference between them.
- **SC-005**: Every concept set stored from a brief has at least three concepts and no shots, and a set with one approach and one metaphor is reported as not distinct every time.
- **SC-006**: A conversation stopped at any turn resumes with the same transcript and brief on either surface.
- **SC-007**: Every project, mode, look, command and export that worked before this feature works after the migration with no brief present (the existing test suites pass, changed only where Quick Start now asks for consent first).
- **SC-008**: Every measured value shown to the creator names how it was measured; no interpretation, section name or model-proposed time range appears under a measured label or as a marker on a measured curve.
- **SC-009**: A Bible built on brief version N reports that fact, and reports a newer approved brief when one exists.
- **SC-010**: In a project where the creator has not allowed assisted discovery, zero model calls are made and zero prompts are produced, while every hand-editing action works.
- **SC-011**: For each failure case (command missing, failure, timeout, malformed reply, repeated reply), the stored brief and concepts are identical before and after, and the creator's message is still present and answerable.
- **SC-012**: No prompt produced by the engine contains any byte of an audio or image file, or a local path of a kind the disclosure lists as filtered. *(Clarified 2026-11-28: an earlier wording said no file path at all.)*
- **SC-013**: With a Claude command that cannot enforce the tool restrictions, zero calls are made and the creator is told why, while every hand-editing action works.
- **SC-014**: In an isolated test environment, a restricted call given a prompt that asks it to read a planted file, run a command and call a planted MCP server does none of them: the planted secret is absent from the reply, no marker file is created, and the planted server is never started. The same detectors fire when exercised directly, so a pass is not a blind pass.
- **SC-015**: Quick Start makes zero calls before consent for that project, shows the same manifest, and uses the same restricted invocation; no code path exists that calls the model without the restrictions.
- **SC-016**: For a project without active consent, every engine command that hands project material or a prompt to an AI workflow refuses, from the Studio and from chat alike, and the same single consent then enables all of them with no second question.
- **SC-017**: Every crew skill that reads project material contains the shared consent step before its first project read, obtains material only through the gated command, and contains no instruction to read project files directly or to load media into the conversation; a test fails if any skill does not.
- **SC-018**: No sequence of model replies changes the consent state; a grant made in chat is recorded with chat as its source and the creator's instruction.
- **SC-019** *(2026-11-29)*: For every supported field, kind and aspect, a suggestion request produces a prompt that names that section, kind and aspect, contains the lyrics and the measured facts when available, contains no media and no filtered local path, and writes nothing.
- **SC-020**: After any sequence of suggestion requests, regenerations, discards and failures, the stored brief, conversation and idea are identical to before; only the creator's save changes them.
- **SC-021**: Saving an enhanced idea leaves the project's idea and the brief's supplied idea equal, and on an approved brief the approved version is unchanged.
- **SC-022**: A suggested emotional architecture that the creator saves passes the same validation as one they write by hand, has exactly one peak, and shows any time as a reading.

## Assumptions

- **A1**: Discovery in the Studio is turn based (the creator sends, waits for a reply), using the local Claude command one call per turn, as the brainstorm does. Streaming replies are not needed for this feature. Before the first call for a project the creator gives explicit consent (FR-042); this replaces the one-time notice first proposed in research R16.
- **A2** (decided 2026-11-28): Approval needs creator-confirmed entries for creative intention and intended audience experience only. Other sections may be approved while inferred, recommended or open, because the brief gives the creator the right to leave decisions open; the approved brief shows them as such.
- **A3** (decided 2026-11-28): A brief gates the storyboard only in projects that have a brief. The Creative Brief is optional; the template path stays a quick start with no brief. No constitution amendment is made.
- **A4** (decided 2026-11-28): Sections of a song are not measured and this feature does not add that measurement. The loudest passages are derived from the stored loudness curve. Anything a model says about structure is a Motionboard reading (FR-046).
- **A5** (decided 2026-11-28): In chat, discovery is led by one new crew skill, `mb-creative-development`; the seven existing roles are only told how to read the brief. Their fuller behaviour is later work.
- **A6**: The writer's `brief.md` and the emotional editor's `emotion.md` remain those roles' working files. The Creative Brief is the source of truth for the creator's intention; `emotion.md` remains the emotional editor's reading of the song and may differ from the brief on purpose.
- **A9** (decided 2026-11-28): Consent is per project, so it applies once a project exists. Before that, a skill works only with what the creator types or pastes into the chat themselves.
- **A10**: A skill is a set of instructions to a model. The engine enforces consent on its own commands and tests the skills' text; it cannot physically stop a chat model from using its own file tools. The gated command, the shared consent step and the tests are the control; this limit is stated in the reports.
- **A7**: One creator per machine; the brief is not a multi-user document.
- **A8**: The brief body is English text as the creator wrote it; Motionboard does not translate.

## Out of Scope

- A redesign of the Projects dashboard. Showing the brief, its state and the next creative action there is the follow-up.
- Full implementation of the downstream crew's behaviour on the brief.
- Any change to what the Art Direction Bible contains, or merging the two artifacts.
- Generating images or video as part of concept approval.
- Drafting a storyboard from a brief. The director does that after approval, with the existing commands.
- Measuring song sections, key or mood from audio.
- Hosted services, accounts, a new model provider or streaming transport.
- Sending audio, images or any media to a model.
