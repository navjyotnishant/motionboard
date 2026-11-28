# Quickstart: Production Dashboard

How to see the feature once it is built. Everything here uses a throwaway database, never the real one.

## Run against the test projects

```bash
cd studio
bash tests/e2e/serve.sh          # seeds /tmp/mb-e2e and serves on http://127.0.0.1:4399
open "http://127.0.0.1:4399/?session=e2e-token"
```

The seed makes five projects: a drafted board, an 80 shot import, one with plates waiting for review, one with a failed clip, and one completed.

## What to look at

1. **Home**. Title "Production Dashboard". Five cards. The failed one says Blocked and is the only one with a red item. The completed one has Open Project. The drafted board has no counter if nothing waits.
2. **Filters**. Each shows its count; Needs review shows one card.
3. **Resume Production** on the plates project: Grid opens with a shot selected and its panel open. Reload: same place.
4. **Resume Production** on the failed project: the failed shot, with the reason.
5. **Overview**. Open any project in a private window: Overview is the first tab. Click each pipeline stage. Switch to Grid, Story, Art: unchanged.
6. **Live**. With the home open, run in another terminal:

```bash
cd engine
MB_HOME=/tmp/mb-e2e/home MB_PROJECTS=/tmp/mb-e2e/projects MB_BACKEND=stub MB_ACTOR=chat \
  uv run mb review -p "$(cat /tmp/mb-e2e/project-review)" --shot 1 --kind plate --decision approve --json
```

The card's count drops by one without a reload.

## Checks

```bash
cd studio
npx tsc --noEmit
npx vitest run
npm run build
npx playwright test
```
