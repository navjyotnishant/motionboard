"""mb brief by hand, with no model: draft, confirm, reject, resolve, approve, revise, diff, conflict, export and
import (US3, SC-004)."""

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from motionboard.cli import app
from motionboard.db.connection import connect

runner = CliRunner()


def mb(*args):
    return json.loads(runner.invoke(app, [*args, "--json"]).stdout)


@pytest.fixture
def project(mb_home, fixtures_dir, monkeypatch):
    monkeypatch.setenv("MB_BACKEND", "stub")
    return mb("project", "new", "--title", "Almost Yours", "--song", str(fixtures_dir / "song10s.wav"),
              "--lyrics-file", str(fixtures_dir / "lyrics.txt"), "--idea", "a museum of almosts")["project"]


def folder(pid):
    return Path(next(p["folder"] for p in mb("project", "list")["data"]["projects"] if p["id"] == pid))


def put(pid, section, text, *extra):
    out = mb("brief", "set", "-p", pid, "--section", section, "--text", text, *extra)
    assert out["ok"], out
    return out["data"]["entry"]["id"]


def approvable(pid):
    assert mb("brief", "start", "-p", pid)["ok"]
    return (put(pid, "intention", "let her go without bitterness"),
            put(pid, "audience", "a held breath, then relief", "--aspect", "experience"))


def test_start_seeds_from_the_project_and_asks_for_no_consent(project):
    out = mb("brief", "start", "-p", project)
    assert out["ok"] and out["data"]["version"] == 1 and out["data"]["status"] == "draft"
    ident = mb("brief", "show", "-p", project)["data"]["body"]["identity"]
    measured = ident.pop("measured")
    assert measured["measured"] == [] and "not analysed yet" in measured["not_measured"][0]
    assert ident == {"title": "Almost Yours", "format": {"aspect": "9:16"},
                     "supplied": {"song": True, "lyrics": True, "idea": "a museum of almosts"}}
    conn = connect()
    assert conn.execute("SELECT count(*) FROM project_assist").fetchone()[0] == 0
    assert conn.execute("SELECT count(*) FROM brief_turn").fetchone()[0] == 0
    conn.close()
    again = mb("brief", "start", "-p", project)
    assert not again["ok"] and again["error"]["code"] == "INVALID_INPUT"
    assert "Creative brief: Almost Yours" in (folder(project) / "creative-brief.md").read_text()


def test_no_brief_is_reported_plainly(project):
    for cmd in (("show",), ("check",), ("submit",), ("approve",), ("discard",)):
        out = mb("brief", *cmd, "-p", project)
        assert not out["ok"] and out["error"]["code"] == "NOT_FOUND", cmd
    out = mb("brief", "set", "-p", project, "--section", "intention", "--text", "x")
    assert out["error"]["code"] == "NOT_FOUND" and "mb brief start" in out["error"]["hint"]
    assert mb("brief", "history", "-p", project)["data"]["versions"] == []


def test_approval_needs_the_two_confirmations_and_nothing_else(project):
    assert mb("brief", "start", "-p", project)["ok"]
    refused = mb("brief", "approve", "-p", project)
    assert refused["error"]["code"] == "GATE_NOT_APPROVED" and len(refused["data"]["errors"]) == 2
    put(project, "intention", "let her go without bitterness")
    put(project, "audience", "people awake at 2am", "--aspect", "who")
    assert len(mb("approve", "-p", project, "--stage", "brief")["data"]["errors"]) == 1
    q = put(project, "open_questions", "does HE ever appear?")
    put(project, "audience", "a held breath, then relief", "--aspect", "experience")
    check = mb("brief", "check", "-p", project)["data"]
    assert check["errors"] == [] and [x["id"] for x in check["open_questions"]] == [q]
    assert mb("brief", "submit", "-p", project)["data"]["status"] == "in_review"
    back = mb("brief", "send-back", "-p", project, "--note", "name the ending")
    assert back["data"]["status"] == "draft" and back["data"]["note"] == "name the ending"
    ok = mb("approve", "-p", project, "--stage", "brief", "--via", "studio")  # same as mb brief approve
    assert ok["ok"] and ok["data"]["status"] == "approved" and ok["data"]["approved_via"] == "studio"
    assert ok["data"]["superseded"] is None and [x["id"] for x in ok["data"]["open_questions"]] == [q]
    assert any("still open" in line for line in ok["not_verified"])
    assert mb("approve", "-p", project, "--stage", "brief", "--revoke")["error"]["code"] == "INVALID_INPUT"


def test_entries_confirm_reject_resolve_remove(project):
    intent, _ = approvable(project)
    q = put(project, "open_questions", "one location or three?")
    risk = put(project, "production", "paper figures may flicker", "--kind", "risk")
    rej = mb("brief", "reject", "-p", project, "--entry", risk, "--reason", "tested, it holds")["data"]["entry"]
    assert rej["provenance"] == "rejected" and rej["reject_reason"] == "tested, it holds"
    assert mb("brief", "confirm", "-p", project, "--entry", risk)["data"]["entry"]["provenance"] == "confirmed"
    moved = mb("brief", "confirm", "-p", project, "--entry", risk, "--kind", "avoid")["data"]
    assert moved["section"] == "boundaries" and moved["entry"]["kind"] == "avoid"
    done = mb("brief", "resolve", "-p", project, "--entry", q, "--by", intent)["data"]["entry"]
    assert done["resolved"] is True and done["resolved_by"] == intent
    assert mb("brief", "resolve", "-p", project, "--entry", intent)["error"]["code"] == "INVALID_INPUT"
    edited = mb("brief", "edit", "-p", project, "--entry", intent, "--text", "let her go, gently")["data"]["entry"]
    assert edited["text"] == "let her go, gently" and edited["provenance"] == "confirmed"
    assert mb("brief", "remove", "-p", project, "--entry", risk)["ok"]
    assert mb("brief", "remove", "-p", project, "--entry", risk)["error"]["code"] == "NOT_FOUND"
    bad = mb("brief", "set", "-p", project, "--section", "boundaries", "--text", "no rain")
    assert bad["error"]["code"] == "INVALID_INPUT" and "--kind" in bad["error"]["message"]
    body = mb("brief", "show", "-p", project)["data"]["body"]
    assert body["boundaries"] == [] and body["production"] == [] and body["open_questions"][0]["resolved"]


def test_a_revision_never_overwrites_the_approved_version(project):
    intent, _ = approvable(project)
    assert mb("brief", "approve", "-p", project)["ok"]
    v1 = mb("brief", "show", "-p", project)["data"]
    rev = mb("brief", "edit", "-p", project, "--entry", intent, "--text", "let her go, and mean it")["data"]
    assert rev["version"] == 2 and rev["status"] == "draft" and rev["entry"]["id"] == intent
    added = put(project, "metaphor", "a museum of things that almost happened", "--aspect", "central")
    shown = mb("brief", "show", "-p", project)["data"]
    assert shown["version"] == 1 and shown["status"] == "approved" and shown["body"] == v1["body"]
    assert shown["pending"]["version"] == 2
    assert mb("brief", "show", "-p", project, "--pending")["data"]["body"]["intention"][0]["text"].endswith("mean it")
    md = (folder(project) / "creative-brief.md").read_text()
    assert "Pending revision" in md and md.index("without bitterness") < md.index("mean it")

    d = mb("brief", "diff", "-p", project)["data"]
    assert (d["from"], d["to"]) == (1, 2)
    assert d["counts"] == {"added": 1, "removed": 0, "changed": 1, "fields": 0}
    assert d["added"]["metaphor"][0]["id"] == added
    assert d["changed"]["intention"][0]["fields"]["text"]["from"] == "let her go without bitterness"

    ok = mb("brief", "approve", "-p", project)
    assert ok["data"]["version"] == 2 and ok["data"]["superseded"] == 1 and ok["data"]["changes"]["counts"] == d[
        "counts"]
    hist = {v["version"]: v["status"] for v in mb("brief", "history", "-p", project)["data"]["versions"]}
    assert hist == {1: "superseded", 2: "approved"}
    assert mb("brief", "show", "-p", project, "--version", "1")["data"]["body"] == v1["body"], "v1 is immutable"
    assert mb("brief", "diff", "-p", project, "--from", "1", "--to", "2")["data"]["counts"] == d["counts"]


def test_discard_drops_only_the_open_version(project):
    intent, _ = approvable(project)
    mb("brief", "approve", "-p", project)
    mb("brief", "edit", "-p", project, "--entry", intent, "--text", "something else")
    out = mb("brief", "discard", "-p", project)
    assert out["data"] == {"discarded": 2, "approved": 1}
    assert mb("brief", "show", "-p", project)["data"]["body"]["intention"][0]["text"].endswith("bitterness")
    assert "Pending revision" not in (folder(project) / "creative-brief.md").read_text()
    assert mb("brief", "discard", "-p", project)["error"]["code"] == "NOT_FOUND"


def test_discarding_the_only_draft_leaves_a_project_without_a_brief(project):
    mb("brief", "start", "-p", project)
    assert mb("brief", "discard", "-p", project)["data"] == {"discarded": 1, "approved": None}
    assert not (folder(project) / "creative-brief.md").exists()
    assert mb("brief", "start", "-p", project)["ok"]


def test_a_stale_edit_is_refused_and_changes_nothing(project):
    intent, _ = approvable(project)
    seen = mb("brief", "show", "-p", project)["data"]["updated_at"]
    assert mb("brief", "edit", "-p", project, "--entry", intent, "--text", "from the studio",
              "--if-updated-at", seen)["ok"]
    stale = mb("brief", "edit", "-p", project, "--entry", intent, "--text", "from chat, too late",
               "--if-updated-at", seen)
    assert not stale["ok"] and stale["data"]["conflict"] is True and stale["data"]["updated_at"] != seen
    assert mb("brief", "show", "-p", project)["data"]["body"]["intention"][0]["text"] == "from the studio"
    mb("brief", "approve", "-p", project)
    stale = mb("brief", "set", "-p", project, "--section", "intention", "--text", "x", "--if-updated-at", seen)
    assert stale["data"]["conflict"] is True
    assert [v["version"] for v in mb("brief", "history", "-p", project)["data"]["versions"]] == [1], \
        "a refused write opens no revision"


def test_an_invalid_change_stores_nothing(project):
    approvable(project)
    before = mb("brief", "show", "-p", project)["data"]
    assert mb("brief", "set", "-p", project, "--section", "audience", "--text", "x", "--aspect", "central")[
        "error"]["code"] == "INVALID_INPUT"
    assert mb("brief", "set", "-p", project, "--section", "intention", "--text", "  ")["error"]["code"] == \
        "INVALID_INPUT"
    assert mb("brief", "show", "-p", project)["data"] == before


def test_export_and_import_carry_the_brief_but_never_consent(project, tmp_path):
    intent, _ = approvable(project)
    put(project, "boundaries", "no rain, no neon", "--kind", "avoid")
    mb("brief", "approve", "-p", project)
    mb("brief", "edit", "-p", project, "--entry", intent, "--text", "let her go, and mean it")
    conn = connect()
    conn.execute("INSERT INTO project_assist(project_id, assist, allowed_at, allowed_via, updated_at) "
                 "VALUES (?, 'allowed', 'x', 'chat', 'x')", (project,))
    conn.execute("INSERT INTO brief_turn(id, project_id, seq, speaker, kind, topic, text, surface, created_at) "
                 "VALUES ('T1', ?, 1, 'creator', 'answer', 'intent', 'it is about letting go', 'chat', 'x')",
                 (project,))
    conn.close()
    assert mb("analyze", "-p", project)["ok"]
    assert mb("export", "-p", project, "--out", str(tmp_path / "exp"), "--no-media")["ok"]
    doc = json.loads((tmp_path / "exp" / "project.json").read_text())
    assert "assist" not in json.dumps(doc) and [b["version"] for b in doc["creative_brief"]] == [1, 2]
    assert doc["creative_brief"][1]["based_on_version"] == 1 and len(doc["brief_turns"]) == 1

    new = mb("import", "--file", str(tmp_path / "exp"))["project"]
    for v in (1, 2):
        a = mb("brief", "show", "-p", project, "--version", str(v))["data"]
        b = mb("brief", "show", "-p", new, "--version", str(v))["data"]
        assert a["body"] == b["body"] and a["status"] == b["status"] and a["changes"] == b["changes"]
    assert mb("brief", "diff", "-p", new)["data"]["counts"]["changed"] == 1, "the revision still knows its base"
    conn = connect()
    assert conn.execute("SELECT count(*) FROM project_assist WHERE project_id = ?", (new,)).fetchone()[0] == 0
    assert conn.execute("SELECT text FROM brief_turn WHERE project_id = ?", (new,)).fetchone()[0].startswith("it is")
    conn.close()
    assert "Pending revision" in (folder(new) / "creative-brief.md").read_text()
    out = tmp_path / "brief.md"
    assert mb("brief", "export", "-p", new, "--out", str(out), "--markdown")["ok"] and "## 12." in out.read_text()


def test_an_export_from_before_briefs_imports_with_none(mb_home, fixtures_dir):
    new = mb("import", "--file", str(fixtures_dir / "export80.json"))
    assert new["ok"], new
    assert mb("brief", "history", "-p", new["project"])["data"]["versions"] == []
