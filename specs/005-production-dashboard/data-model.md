# Data Model: Production Dashboard

No stored data. No migration. Everything below is computed at read time in `studio/src/lib/production.ts` from rows the engine already writes.

## Input: ProductionFacts

One normalised input per project. `data.ts` builds it two ways (aggregates for the home, from `board()` for the Overview); the functions below see only this shape.

```ts
type ProductionFacts = {
  project: { id: string; title: string; aspect: "9:16" | "16:9"; mode: string | null; visual_look: string | null;
    idea: string; segment_start: number | null; segment_end: number | null; created_at: string; updated_at: string };
  artwork: string | null;                       // delivery cover, else first active plate, else null
  shots: { ord: number; state: ShotState; dirty: boolean; stale: boolean }[];  // stale: asset predates the approved direction
  approvals: { stage: "storyboard" | "plates" | "clips" | "final"; approved_at: string | null }[];
  art: { status: "none" | "draft" | "in_review" | "approved"; version: number | null; approved_at: string | null;
    required: boolean };
  jobs: { ord: number | null; kind: string; state: string; stop_reason: string | null; suggestion: string | null;
    ended_at: string | null }[];                // the latest job per shot and kind only
  plateRequests: { ord: number; state: string; error: string | null }[];   // failed and pending only
  critiques: { id: string; stage: string; role: string; verdict: "revise" | "blocked"; summary: string;
    created_at: string }[];                     // unresolved only; "ready" is not attention
  delivered: { target_folder: string | null } | null;
  brief: BriefFacts;                            // see below
};
```

| Field | Source |
|---|---|
| `project.*` | `project` |
| `artwork` | `delivery.cover_path`; else `asset_version.path` where kind `plate`, active, lowest `shot.ord` |
| `shots[].state`, `dirty` | `shot.state`, `shot.dirty` |
| `shots[].stale` | existing `directionChanged()` rule in `lib/art.ts` (approved version's impact names the shot's active asset) |
| `approvals` | `stage_approval` |
| `art` | `art_direction`, through the existing `artDirectionOf` |
| `jobs` | `render_job`, newest per `(shot_id, kind)` |
| `plateRequests` | `plate_request` where state `failed` or `pending` |
| `critiques` | `critique` where `resolved_at IS NULL` and verdict in (`revise`, `blocked`) |
| `delivered` | `delivery` |

## BriefFacts (Feature 004 adapter)

```ts
type BriefFacts =
  | { available: false }                                    // no creative_brief table
  | { available: true; status: "none" | "draft" | "in_review" | "approved"; version: number | null;
      intention: string[]; experience: string[]; emotion: string[] };   // confirmed entries only
```

Read by one function, `briefFacts(db, projectId)`, the only code that knows 004's table. With an approved version and an open revision, status and text come from the approved one and the revision is mentioned ("revision v2 in draft").

## Output: Stage

```ts
type StageName = "brief" | "art" | "storyboard" | "plates" | "clips" | "final";
type StageState = "not_started" | "in_progress" | "waiting" | "blocked" | "complete" | "not_used" | "unavailable";
type Stage = { name: StageName; state: StageState; reason: string; href: string };
```

Rules, first match wins:

| Stage | State | When |
|---|---|---|
| brief | unavailable | `brief.available` is false |
| | not_used | status `none` and the project has shots (it went on without a brief) |
| | not_started | status `none`, no shots |
| | in_progress / waiting / complete | `draft` / `in_review` / `approved` |
| art | not_used | status `none` |
| | in_progress / waiting / complete | `draft` / `in_review` / `approved` |
| storyboard | not_started | no shots |
| | complete | approval row with `approved_at` |
| | waiting | otherwise ("ready for your approval") |
| plates | not_started | storyboard not complete |
| | complete | approval row |
| | blocked | `art.required`, or a failed plate request |
| | waiting | any shot `plate_ready`, or every shot at or past `plate_approved` |
| | in_progress | any shot `plate_requested` or past it |
| | not_started | otherwise |
| clips | not_started | plates not complete |
| | complete | approval row |
| | blocked | any shot `clip_failed`, or a latest clip job `failed` or `stopped` |
| | waiting | any shot `clip_ready`, or every shot `clip_approved` |
| | in_progress | any shot `clip_queued` or `clip_rendering` |
| final | not_started | clips not complete |
| | complete | approval row |
| | blocked | latest finish job `failed` or `stopped` |
| | in_progress | finish job `queued` or `running` |
| | waiting | otherwise ("finish the video, then approve it") |

`href`: brief to the 004 workspace when available, else the Overview; art to `?view=art`; storyboard to `?view=story`; plates, clips and final to `?view=grid`.

## Output: AttentionItem

```ts
type Severity = "error" | "warning" | "info";
type AttentionItem = { kind: string; severity: Severity; stage: StageName; title: string; reason: string;
  shots: number[]; href: string; action: string };   // action: the words after "Next:" on a card
```

| kind | severity | When | Title (one / many) | href |
|---|---|---|---|---|
| `render_failed` | error | latest clip, lipsync or finish job `failed`, or `stopped` with a `stop_reason` | "Render failed on shot N" / "N renders failed" | grid, first shot |
| `plate_failed` | error | plate request `failed` | "Plate request failed for shot N" | grid, shot |
| `critique_blocked` | error | unresolved critique, verdict `blocked` | "Blocked: {role} review" | art |
| `art_required` | error | `art.required` and storyboard complete | "Plates wait for the art direction" | art |
| `art_review` | warning | art `in_review` | "Art direction v{n} waits for your approval" | art |
| `plates_review` | warning | shots `plate_ready` | "N plates to review" | grid, first shot |
| `clips_review` | warning | shots `clip_ready` | "N clips to review" | grid, first shot |
| `needs_redo` | warning | shots `needs_redo` or dirty | "Shot N needs a redo" / "N shots need a redo" | grid, first shot |
| `direction_changed` | warning | shots `stale` | "N shots were made under an earlier direction" | grid, first shot |
| `critique_revise` | warning | unresolved critique, verdict `revise` | "{role} suggests changes" | art |
| `gate_ready` | warning | a stage in `waiting` only because its approval is missing | "{Stage} is ready for your approval" | overview |
| `brief_review` | warning | brief `in_review` | "Creative brief waits for your approval" | brief workspace |
| `rendering` | info | jobs `queued` or `running` | "Rendering N clips" | grid |

`reason` is stored text where the engine has it (`stop_reason`, `suggestion`, the critique summary, the request error) and a fixed sentence otherwise. Order: severity, then stage order, then shot number. A shot counted under `render_failed` is not also counted under `needs_redo`.

## Output: Production

```ts
type Status = "not_started" | "in_production" | "needs_review" | "blocked" | "completed";
type Production = { id: string; title: string; artwork: string | null; aspect: string; length_s: number | null;
  mode: string | null; status: Status; statusLine: string; stages: Stage[]; attention: AttentionItem[];
  count: number;                      // errors + warnings
  next: { label: string; href: string } | null;
  resume: { label: "Resume Production" | "Open Project"; href: string };
  updated_at: string; completed_at: string | null };
```

Status, first match: `completed` (final complete); `blocked` (any error); `needs_review` (any warning); `not_started` (no shots and no brief or art in progress); `in_production`.

`next` is the first attention item's `action` and `href`. With no attention: "Draft the storyboard" when not started, the first stage that is `in_progress` otherwise, null when completed. `resume.href` is `next.href`, else `/p/{id}?view=overview`.

## Output: Activity

```ts
type Activity = { at: string; text: string; href: string | null };
```

At most ten, newest first, from: `stage_approval.approved_at` ("Plates approved"), `art_direction.created_at` ("Art direction v2 drafted") and `approved_at`, `review_note.at` ("Plate approved on shot 4", "Clip rejected on shot 2"), `render_job.ended_at` ("Clip rendered for shot 3", "Render failed on shot 3"), `critique.created_at`, `project.created_at` ("Project created"). Overview only; the home does not load it.

## URL parameters (the one behavioural addition)

`/p/{id}?view=overview|grid|story|art&shot={ord}`. Read once on load. `view` wins over the saved preference and does not overwrite it. `shot` selects that shot and opens its panel in Grid or Story. Invalid values are dropped silently.
