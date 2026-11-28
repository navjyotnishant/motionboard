"""Shared helpers for the briefing tests: the CLI as a function, and a scripted conversation with recorded replies.
No test calls a real model."""

import json
from pathlib import Path

from typer.testing import CliRunner

from motionboard.cli import app
from motionboard.db.connection import connect

runner = CliRunner()
FIX = Path(__file__).resolve().parents[1] / "fixtures"
BRIEFING = FIX / "briefing"


def mb(*args):
    return json.loads(runner.invoke(app, [*map(str, args), "--json"]).stdout)


def new_project(title="Almost Yours", lyrics=FIX / "lyrics.txt", song=FIX / "song10s.wav", idea="a museum of almosts"):
    args = ["project", "new", "--title", title, "--idea", idea]
    if song:
        args += ["--song", song]
    if lyrics:
        args += ["--lyrics-file", lyrics]
    out = mb(*args)
    assert out["ok"], out
    return out["project"]


def folder(pid) -> Path:
    return Path(next(p["folder"] for p in mb("project", "list")["data"]["projects"] if p["id"] == pid))


def allow(pid, words="yes, use AI on this project"):
    out = mb("assist", "-p", pid, "--allow", "--note", words)
    assert out["ok"], out
    return out["data"]


def reply_file(tmp_path, reply, name="reply.json") -> Path:
    f = tmp_path / name
    f.write_text(reply if isinstance(reply, str) else json.dumps(reply))
    return f


def exchange(pid, tmp_path, step) -> dict:
    """One creator turn and Motionboard's recorded reply to it, through the same commands a surface uses."""
    c = step["creator"]
    if "skip" in c:
        said = mb("brief", "turn", "-p", pid, "--skip", "--question", c["skip"])
    else:
        said = mb("brief", "turn", "-p", pid, "--text", c["text"], *(["--topic", c["topic"]] if c.get("topic") else []))
    assert said["ok"], said
    asked = mb("brief", "prompt", "-p", pid, "--kind", "discover")
    assert asked["ok"], asked
    stored = mb("brief", "ingest", "-p", pid, "--kind", "discover", "--file", reply_file(tmp_path, step["reply"]),
                "--reply-to", asked["data"]["reply_to"], "--model", "recorded-fixture")
    assert stored["ok"], stored
    return {"said": said, "prompt": asked, "stored": stored}


def conversation() -> list[dict]:
    return json.loads((BRIEFING / "conversation.json").read_text())


def snapshot(pid) -> dict:
    """Everything a failed call must leave untouched."""
    conn = connect()
    try:
        return {t: [dict(r) for r in conn.execute(f"SELECT * FROM {t} WHERE project_id = ? ORDER BY 1", (pid,))]
                for t in ("creative_brief", "brief_turn", "concept", "concept_set", "project_assist")}
    finally:
        conn.close()


def entries(pid, pending=True) -> list[tuple[str, dict]]:
    from motionboard.briefing import model

    body = mb("brief", "show", "-p", pid, *(["--pending"] if pending else []))["data"]["body"]
    return list(model.iter_entries(body))
