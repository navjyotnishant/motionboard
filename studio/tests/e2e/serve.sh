#!/usr/bin/env bash
# E2E server: a throwaway MB_HOME with one stub project drafted and plates in its inbox, then the built Studio
# on port 4399 with a fixed token. Playwright starts this and waits for the port.
set -euo pipefail
cd "$(dirname "$0")/../.."
STUDIO=$PWD
ENGINE=$STUDIO/../engine
E2E=${MB_E2E_DIR:-/tmp/mb-e2e}
rm -rf "$E2E"; mkdir -p "$E2E/home" "$E2E/projects"
# The projects folder is set in a settings file, as a creator's is, so Storage can move it. A fake Google Drive is
# signed in under $E2E/CloudStorage (MB_CLOUD_STORAGE), for the storage tests.
export MB_HOME=$E2E/home MB_BACKEND=stub MB_CONFIG=$E2E/config.json MB_CLOUD_STORAGE=$E2E/CloudStorage
unset MB_PROJECTS
mkdir -p "$E2E/CloudStorage/GoogleDrive-e2e@example.com/My Drive"
printf '{"projects_root": "%s"}\n' "$E2E/projects" > "$E2E/config.json"
mb() { (cd "$ENGINE" && uv run mb "$@" --json); }
mb db migrate >/dev/null
OUT=$(mb project new --title "E2E Board" --song "$ENGINE/tests/fixtures/song10s.wav" --lyrics-file "$ENGINE/tests/fixtures/lyrics.txt")
P=$(echo "$OUT" | python3 -c "import json,sys;print(json.load(sys.stdin)['project'])")
F=$(echo "$OUT" | python3 -c "import json,sys;print(json.load(sys.stdin)['data']['folder'])")
mb analyze -p "$P" >/dev/null
mb draft -p "$P" --mode two-lovers --look origami >/dev/null
mkdir -p "$F/plates/inbox"
for i in 1 2 3 4; do cp "$ENGINE/tests/fixtures/plates/shot-0$i.png" "$F/plates/inbox/shot-0$i.png"; done
cp "$ENGINE/tests/fixtures/plates/shot-01.png" "$E2E/upload.png"
echo "$P" > "$E2E/project"; echo "$F" > "$E2E/folder"
mb import --file "$ENGINE/tests/fixtures/export80.json" | python3 -c "import json,sys;print(json.load(sys.stdin)['project'])" > "$E2E/project80"
# A second project for the creative brief tests: a song, lyrics, analysed, no board and no brief yet.
mb project new --title "E2E Brief" --song "$ENGINE/tests/fixtures/song10s.wav" --lyrics-file "$ENGINE/tests/fixtures/lyrics.txt" \
  | python3 -c "import json,sys;print(json.load(sys.stdin)['project'])" > "$E2E/project-brief"
mb analyze -p "$(cat "$E2E/project-brief")" >/dev/null
# The claude command is a stand-in (tests/e2e/claude-stub.cjs): no model and no network in these tests. The
# verification record names the stand-in's version, so the Studio's own gate treats it as checked. The real record
# is written only by the opt-in live test (tests/security), never here.
cp "$STUDIO/tests/e2e/claude-stub.cjs" "$E2E/claude"; chmod +x "$E2E/claude"; echo ok > "$E2E/claude-mode"
python3 - "$E2E/home/claude-restrictions.json" <<'PY'
import json, sys
json.dump({"version": "0.0.0 (e2e stub)", "passed_at": "e2e", "restrictions": ["--tools", "", "--strict-mcp-config",
    "--disable-slash-commands", "--no-session-persistence", "--safe-mode", "--restricted"]}, open(sys.argv[1], "w"))
PY
# Feature 005: three more films in known production states for the dashboard tests. Each is built with engine
# commands as far as they go (project, analysis, board, storyboard approval, plates from the inbox, stub clips).
# Two states the stub cannot produce are then set directly in this throwaway database: a failed render, and an
# approved final stage (finishing needs the real finishing tools).
DB=$E2E/home/motionboard.db
film() {  # film <title> -> project id, with four plates waiting for review
  local out id dir
  out=$(mb project new --title "$1" --song "$ENGINE/tests/fixtures/song10s.wav" --lyrics-file "$ENGINE/tests/fixtures/lyrics.txt")
  id=$(echo "$out" | python3 -c "import json,sys;print(json.load(sys.stdin)['project'])")
  dir=$(echo "$out" | python3 -c "import json,sys;print(json.load(sys.stdin)['data']['folder'])")
  mb analyze -p "$id" >/dev/null
  mb draft -p "$id" --mode two-lovers --look origami >/dev/null
  mb approve -p "$id" --stage storyboard >/dev/null
  mkdir -p "$dir/plates/inbox"
  for i in 1 2 3 4; do cp "$ENGINE/tests/fixtures/plates/shot-0$i.png" "$dir/plates/inbox/shot-0$i.png"; done
  mb plates -p "$id" --adapter manual >/dev/null
  echo "$id"
}
clips() {  # approve every plate and the plates stage, then queue the clips
  mb review -p "$1" --shot 0 --all --kind plate --decision approve >/dev/null
  mb approve -p "$1" --stage plates >/dev/null
  mb clips -p "$1" >/dev/null
}
REVIEW=$(film "E2E Review"); FAILED=$(film "E2E Failed"); DONE=$(film "E2E Done")
clips "$FAILED"; clips "$DONE"
mb worker >/dev/null
mb review -p "$DONE" --shot 0 --all --kind clip --decision approve >/dev/null
mb approve -p "$DONE" --stage clips >/dev/null
sqlite3 "$DB" <<SQL
UPDATE shot SET state = 'clip_failed' WHERE project_id = '$FAILED' AND ord = 3;
UPDATE render_job SET state = 'failed', stop_reason = 'test fixture: the render did not finish', suggestion = 'render it again'
  WHERE project_id = '$FAILED' AND shot_id = (SELECT id FROM shot WHERE project_id = '$FAILED' AND ord = 3);
INSERT OR REPLACE INTO stage_approval (project_id, stage, approved_at, via)
  VALUES ('$DONE', 'final', strftime('%Y-%m-%dT%H:%M:%fZ', 'now'), 'chat');
SQL
echo "$REVIEW" > "$E2E/project-review"; echo "$FAILED" > "$E2E/project-failed"; echo "$DONE" > "$E2E/project-done"
[ -f .next/BUILD_ID ] || npm run build >/dev/null
export MB_STUDIO_TOKEN=e2e-token MB_CLAUDE_BIN=$E2E/claude PORT=4399 MB_REPO=$STUDIO/..
exec npx next start -H 127.0.0.1 -p 4399
