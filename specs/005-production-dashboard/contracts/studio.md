# Contract: Studio (Production Dashboard)

No engine contract changes: no CLI command, no migration, no change to export or import. The Studio contract changes below are all reads.

## Routes

### `GET /api/projects` (changed response, same route)

Before: `{ projects: [{ id, title, aspect, mode, visual_look, shots, hero, stage, updated_at }] }`.

After: `{ projects: Production[], brief_available: boolean }`, `Production` as in `data-model.md`. The old fields `hero` and `stage` are removed; their only reader is `ProjectBin`, which this feature replaces. Errors are unchanged: `503` with the database error code.

This route is not tracked at the baseline (research R1). Task T001 restores it before changing it.

### `GET /api/projects/[id]` (extended)

The existing board response gains one field:

```ts
overview: { production: Production; activity: Activity[]; brief: BriefFacts; concept: { title: string; premise: string } | null }
```

Everything else in the response is unchanged, so Grid, Story and Art read exactly what they read today. `overview` is computed from the same rows the board already loaded plus three small queries (latest jobs, delivery, activity).

### No new routes

No attention route, no activity route, no write route. Updates arrive through the existing `GET /api/events`: the home reloads on events for `project`, `shot`, `asset_version`, `render_job`, `stage_approval`, `art_direction`, `critique`, `plate_request` and `delivery`, debounced to one reload per second.

## Pages

| URL | Before | After |
|---|---|---|
| `/` | Projects grid | Production Dashboard |
| `/p/[id]` | Workspace, Grid by default | Workspace, Overview by default when no view is saved or named |
| `/p/[id]?view=&shot=` | parameters ignored | honoured (data-model.md, URL parameters) |

## Components

New, in `studio/src/components/production/`:

| Component | Renders | Used by |
|---|---|---|
| `ProductionHome` | header, filters, sort, card grid, states | `/` |
| `ProjectCard` | one `Production` | home |
| `StageLine` | `Stage[]`, compact (card) or labelled links (overview) | both |
| `AttentionList` | `AttentionItem[]`, summary (card) or full (overview) | both |
| `Overview` | the six sections | workspace |
| `StatusBadge` | status or severity with icon and word | both |

Reused unchanged: `TopBar`, `media()`, `getJson`, `useEvents`, `statusOf`, `palette`, `directionChanged`, the gate bar, the Art view.

Changed: `BoardView.tsx` (a fourth tab and reading the two URL parameters; no change to Grid, Story or Art code paths), `app/page.tsx`, `lib/data.ts`. `ProjectBin.tsx` is removed.

## Test hooks

Stable attributes for browser tests, in the style already used (`data-shot`, `data-view`):

`data-production={id}`, `data-status`, `data-stage={name}` with `data-state`, `data-attention-count`, `data-next`, `data-resume`, `data-filter={status}`, `data-view="overview"`, `data-section={identity|foundation|art|pipeline|attention|activity}`, `data-attention={kind}` with `data-severity`, `data-brief-state`.

## Accessibility

- A card is an `article` with a heading; Resume Production is a link; the whole card is not a click target.
- `StageLine` is a list; each item has text "Plates: waiting for you". The compact form keeps that text for screen readers.
- Severity is icon plus word plus colour. Filters are a group of toggle buttons with `aria-pressed` and their counts in the label.
- Focus ring from the existing token on every link and button. Tab order: header actions, filters, then cards in reading order.

## Not changed

`/api/mb` and its action list, `/api/queue`, `/api/media`, `/api/events`, the proxy guard, every engine command, every existing test hook.
