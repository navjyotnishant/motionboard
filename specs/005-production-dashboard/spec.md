# Feature Specification: Production Dashboard

**Feature Branch**: `005-production-dashboard`

**Created**: 2026-11-28

**Status**: Approved by the owner on 2026-11-28 with the defaults in research R11. Implemented; see tasks.md.

**Input**: Implementation brief "Feature 005: Production Dashboard" and the mockup "Motionboard_Production_Dashboard_Blueprint.png". The mockup is a direction for hierarchy and density, not a pixel specification.

**Baseline**: Feature 003 head, commit `05fadf494a47c1fee2aa786f60bf3306253e512d`, in its own worktree. Feature 004 (Creative Briefing) is developed separately and is not touched.

## Context

Today the Studio home is a grid of tiles: a hero frame, a title, the aspect and one word of stage ("storyboard", "plates approved"). To learn what is blocked the creator opens each project. Inside a project the workspace opens on the Grid with no summary of the film.

This feature answers three questions without opening anything: what am I making, where does each film stand, and what needs me next. It adds no state. Every status, count and timestamp is read from what the engine already stores.

## Principles this feature serves

- **VIII. One source of truth**: the dashboard is a read model over the engine's database. The Studio stores no status of its own.
- **VI. Honest verification**: a stage with no information shows as unknown or not used, never as complete. No percentages.
- **V. Review gates**: the dashboard points at gates and reviews. It approves nothing and discards nothing itself.
- **VII. Simple and portable**: no migration, no new table, no new engine command.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - See every film and where it stands (Priority: P1)

The creator opens the Studio and sees a card per film: its artwork, title, format and length, its production status, its stage line, how many things need them, the next action, and a Resume Production button.

**Why this priority**: it is the home screen and the reason for the feature.

**Independent test**: with three seeded projects in known states, the cards show those states and counts with no project opened.

**Acceptance Scenarios**:

1. **Given** a project with an approved storyboard and two plates waiting for review, **When** the home loads, **Then** its card shows status "Needs review", the Storyboard stage complete, Plates current, "2 items need attention" and "Next: Review plates".
2. **Given** a project whose final stage is approved, **When** the home loads, **Then** its card shows "Completed", every used stage complete, no attention count and an **Open Project** button instead of Resume Production.
3. **Given** a project with no shots, **When** the home loads, **Then** its card shows "Not started", no stage complete and "Next: Draft the storyboard".
4. **Given** a project with nothing needing the creator, **When** the home loads, **Then** no attention counter is drawn at all.
5. **Given** a project with no plate and no cover, **When** the home loads, **Then** the card shows a neutral title panel, not a broken image.
6. **Given** a database from before Feature 004, **When** the home loads, **Then** the Brief stage shows "Not available" and nothing fails.

### User Story 2 - Resume at the step that needs me (Priority: P1)

Resume Production opens the exact place of the next action: the shot whose plate waits for review, the failed job's shot, the Art view when the direction waits for approval, the gate when a stage can be approved.

**Why this priority**: the brief calls it the key requirement. Without it the dashboard is decoration.

**Independent test**: for each kind of attention item, the link opens the stated view with the stated shot selected, and a reload of that URL lands on the same place.

**Acceptance Scenarios**:

1. **Given** plates waiting for review, **When** the creator presses Resume Production, **Then** the project opens in Grid with the first such shot selected and its panel open.
2. **Given** a failed clip render on shot 3, **When** they press Resume Production, **Then** the project opens with shot 3 selected and the failure reason visible in its panel.
3. **Given** an art direction in review, **When** they press Resume Production, **Then** the project opens on the Art view.
4. **Given** all plates approved and the plates stage not yet approved, **When** they press Resume Production, **Then** the project opens on the Overview with the Plates stage marked "ready to approve", and the approval itself stays on the existing gate bar.
5. **Given** nothing pending, **When** they press Resume Production, **Then** the project opens on its Overview.
6. **Given** a link to shot 9 of a project that now has 6 shots, **When** it is opened, **Then** the project opens with no shot selected and no error.

### User Story 3 - A film's overview (Priority: P2)

The project workspace gains **Overview** as its first tab: Overview, Grid, Story, Art. It shows the film's identity, its creative foundation, the art direction, the pipeline, what needs attention and recent activity. Grid, Story and Art are unchanged.

**Why this priority**: it gives each film a front page, but the home already carries the essentials.

**Independent test**: opening a project with no saved view lands on Overview; each section shows the seeded state; each pipeline stage and attention item opens its existing workflow.

**Acceptance Scenarios**:

1. **Given** a project opened for the first time, **When** it loads, **Then** Overview is shown and the tabs read Overview, Grid, Story, Art.
2. **Given** the creator last used Story in this browser, **When** they open a project without a view in the URL, **Then** Story is shown, as today. A view named in the URL wins.
3. **Given** an approved Bible v2 with a palette, **When** Overview loads, **Then** Art Direction shows "Approved v2", when it was approved and the palette swatches, read from the Bible.
4. **Given** no brief, **When** Overview loads, **Then** Creative Foundation says no brief has been started and offers nothing invented.
5. **Given** a pipeline stage is clicked, **When** it is Plates or Clips, **Then** Grid opens; Art Direction opens Art; Storyboard opens Story.
6. **Given** the existing keyboard shortcuts, **When** used in Grid, **Then** they work as before; none fire while Overview is shown.

### User Story 4 - One attention model (Priority: P2)

The same items, from the same function, appear as a count and next action on the home card and as a list on the Overview. Each has a title, the project and shot or stage, the reason, a severity and a link. Failures and blocks come first.

**Why this priority**: the home count and the Overview list must never disagree.

**Independent test**: for a seeded project the home count equals the number of Overview items of severity error or warning, and the first item is the card's next action.

**Acceptance Scenarios**:

1. **Given** one failed render and three plates to review, **When** both screens load, **Then** the failed render is listed first, the card says "4 items need attention" and "Next: Rerun shot 3".
2. **Given** the failed shot is rendered again and succeeds, **When** the screens update, **Then** the item is gone without a reload. Nothing was stored to make it appear, so nothing is stored to remove it.
3. **Given** an unresolved critique with verdict "blocked", **When** the screens load, **Then** it is an error item linking to the Art view, where critiques are shown today.
4. **Given** only informational facts (a render is running), **When** the home loads, **Then** no warning counter is drawn; the card shows the fact as its status line.

### User Story 5 - The creative brief has a place (Priority: P3)

Creative Foundation is ready for Feature 004. Before 004 it says the brief is not available in this version. With 004's tables present it shows the brief's status and version and only entries the creator confirmed.

**Why this priority**: it depends on another feature and must not block this one.

**Independent test**: against the baseline schema the section renders its unavailable state; against a schema with 004's `creative_brief` table and a seeded approved brief it shows that brief's confirmed intention.

**Acceptance Scenarios**:

1. **Given** no `creative_brief` table, **When** Overview loads, **Then** the section reads "Creative brief: not available in this version" and the Brief stage is "Not available".
2. **Given** the table and no row for this project, **Then** "No creative brief yet" with, when the 004 workspace route exists, a link to start one.
3. **Given** a draft brief with inferred entries only, **Then** status "Draft v1" and no intention text: an inferred entry is never shown as the creator's.
4. **Given** an approved brief, **Then** "Approved v1", the confirmed intention, the confirmed audience experience and the emotional stages, each read from the brief.

### Edge Cases

- No projects: the existing empty state, with New Project.
- The database is missing or older than the Studio supports: the existing error state, unchanged.
- A project folder or media file was moved: the card falls back to the title panel; nothing else changes.
- A job is `stopped` by the memory guard: an error item with the guard's stored reason and suggestion.
- A shot is `needs_redo` or dirty after an edit: a warning item "Shot N needs a redo".
- A stage approval was revoked: the stage is no longer complete, and later stages show as waiting, because they are read from the same rows.
- Eighty shots, forty projects: the home reads aggregates, not forty boards. See SC-005.
- Narrow window: cards go to one column; the Overview sections stack. No horizontal scroll at 360 px wide.
- A change from chat while the home is open: the card updates within about a second through the existing event stream.

## Requirements *(mandatory)*

### Functional Requirements

**Read model**

- **FR-001**: Every status, stage state, count, next action and timestamp shown MUST be computed from engine database rows at read time. The Studio MUST NOT store any of them.
- **FR-002**: The computation MUST live in one pure module used by both screens. Components MUST NOT derive status themselves.
- **FR-003**: The feature MUST add no migration, no table, no column and no engine command.
- **FR-004**: Each stage MUST have exactly one of these states: `not_started`, `in_progress`, `waiting` (for the creator), `blocked`, `complete`, `not_used`, `unavailable`. Missing information MUST map to `unavailable` or `not_started`, never to `complete`.
- **FR-005**: No percentage of completion is shown anywhere.

**Production Home**

- **FR-006**: The home MUST be titled "Production Dashboard" with the subtitle "Your films, their progress and what needs your attention." and a New Project action.
- **FR-007**: Each card MUST show artwork, title, format and length when known, production status, the stage line, the attention count when above zero, the next action when there is one, and Resume Production or, for a completed film, Open Project.
- **FR-008**: Artwork is the first that exists of: the delivery cover, the active plate of the first shot that has one. Otherwise a title panel. It MUST be served through the existing media route.
- **FR-009**: Production status is one of: Not started, In production, Needs review, Blocked, Completed. Filters are All, In production, Needs review, Blocked, Completed, each with its count. There is no On Hold filter, because nothing in the engine records a hold.
- **FR-010**: Sorting offers Recent activity (default, the project's `updated_at`) and Title.
- **FR-011**: The stage line shows Brief, Art, Storyboard, Plates, Clips, Final. Brief and Art show as not used or not available when the project does not use them; they are never drawn as complete in that case.
- **FR-012**: A card MUST NOT show a zero counter, a placeholder alert or sample data.
- **FR-013**: The home MUST update from the existing event stream without a reload.

**Resume and deep links**

- **FR-014**: The project workspace MUST accept `view` (`overview`, `grid`, `story`, `art`) and `shot` (the shot's number) in its URL, select and open that shot, and ignore values it cannot honour.
- **FR-015**: Resume Production MUST link to the first attention item's destination, or to the Overview when there is none. Every destination is an existing workspace view; no new workflow screen is created.
- **FR-016**: Following a link MUST change nothing in the project.

**Project Overview**

- **FR-017**: Overview MUST be the first tab and the default when the browser has no saved view and the URL names none. Grid, Story and Art MUST behave as they do today, including shortcuts, selection and the film strip.
- **FR-018**: Overview shows Film Identity, Creative Foundation, Art Direction, Production Pipeline, Attention Required and Recent Activity.
- **FR-019**: Film Identity shows artwork, title, format, length, mode and look when set, status, and the project's idea text when it has one. A selected concept's premise is shown when the project has a chosen concept.
- **FR-020**: Art Direction MUST reuse Feature 003's read model and helpers (`artDirection`, `statusOf`, `palette`): status, version, when approved, palette swatches, and whether plates wait for it.
- **FR-021**: Each pipeline stage is a link to its existing workflow. Approving stays on the existing gate bar.
- **FR-022**: Recent Activity lists at most ten events, newest first, each from a stored timestamp: stage approvals, art direction versions created and approved, review decisions, finished and failed render jobs, critiques. Relative time is shown with the exact time on hover.
- **FR-023**: When no timestamped events exist the section says so. Nothing is inferred.

**Attention**

- **FR-024**: One function MUST produce the attention items for a project. Each item has: kind, severity (`error`, `warning`, `info`), title, reason, shot number or stage, and destination.
- **FR-025**: Sources, all existing: failed or guard-stopped render jobs that are the latest job of their shot; failed plate requests; shots in `clip_failed` or `needs_redo`; plates and clips waiting for review; an art direction in review; plates waiting on a required art direction; unresolved critiques of verdict `blocked` (error) or `revise` (warning); shots whose asset predates the approved direction; a stage whose every requirement is met and is not yet approved.
- **FR-026**: Items of one kind on many shots are grouped into one item with a count ("4 plates to review") that links to the first shot.
- **FR-027**: Order: errors, then warnings, then information; within a severity, earlier pipeline stage first. The card's count is errors plus warnings. Information never raises the counter.
- **FR-028**: Severity MUST be shown by icon and word as well as colour.
- **FR-029**: No attention item offers a destructive or approving action. Items only navigate.

**Creative brief integration**

- **FR-030**: The read model MUST detect Feature 004's tables at read time and work without them.
- **FR-031**: With them, it reads status, version and confirmed entries only, through one adapter function. It MUST NOT write, start, approve or infer a brief.
- **FR-032**: Feature 005 MUST build, pass its tests and run against the baseline schema with no part of Feature 004 present.

**Quality**

- **FR-033**: Loading, empty and error states exist for the home and every Overview section.
- **FR-034**: Every action is reachable by keyboard with a visible focus ring. Cards are links or contain buttons, not click handlers on a div. Stage lines carry a text alternative that names each stage and its state.
- **FR-035**: Styling uses the Studio's existing tokens and components. No new colour system, no chart library.

### Key Entities

No stored entities. Three computed shapes, defined in `data-model.md`:

- **Production**: one project as the dashboard sees it: identity, status, stages, attention, next action.
- **Stage**: a name and one of the seven states, with a short reason.
- **AttentionItem**: one thing that needs the creator, with its destination.

## Success Criteria *(mandatory)*

- **SC-001**: For every seeded fixture state, the card's status, stage states, count and next action equal the values worked out by hand from the database rows. Unit tested, no browser needed.
- **SC-002**: For every attention kind, Resume Production lands on the stated view and shot. Browser tested.
- **SC-003**: The home count equals the Overview's error plus warning items for the same project, in every fixture.
- **SC-004**: The whole feature passes its tests against the baseline schema, and separately against a schema that includes Feature 004's tables.
- **SC-005**: The home with 40 projects, one of them with 80 shots, is ready in under one second on the development Mac, using a fixed number of queries that does not grow with the number of projects.
- **SC-006**: The existing Studio browser tests pass unchanged except where a test names the old home heading "Projects".
- **SC-007**: No value on either screen comes from a constant, a sample or a guess. Reviewed by reading the module.

## Assumptions

- A1: "Completed" means the final stage is approved. Delivery to a folder is shown as a fact on the card, not as a separate status.
- A2: "Needs review" means at least one warning item and no error. "Blocked" means at least one error item.
- A3: The stage line follows the mockup's order with Art before Storyboard, although the engine lets a Bible be written at any time and only makes plates wait for it. The line shows state, not a strict sequence.
- A4: The saved view preference (`mb.view` in the browser) keeps working. Overview is the default only when nothing is saved.
- A5: The left navigation rail of the mockup (Production, Projects, Templates, Assets) is not built. The Studio has a top bar, and Templates and Assets have no screens to link to.
- A6: Grid and list display on the home: grid only. A list adds a second layout to keep correct for little gain.

## Out of Scope

- An On Hold state, archiving, or any new project status in the engine.
- A separate Attention Center page across all projects. The shared model makes it possible later.
- "View all activity", an activity log table, or attributing deletes.
- Editing a project's artwork or choosing a key visual.
- Any part of Feature 004: the brief workspace, discovery, consent, concepts.
- Committing the missing `/api/projects` routes to the baseline. See research R1: it is a defect in the baseline that this feature depends on and reports, and the owner decides where it is fixed.
