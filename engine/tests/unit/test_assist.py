"""One consent state for every entry point (FR-042 to FR-045, FR-050 to FR-054; SC-010, SC-012, SC-015, SC-016,
SC-018). Without it every command that hands project material or a prompt to an AI workflow refuses, from chat as
from the Studio. No model output can grant it. Nothing given to a model holds media, and the local paths these tests
plant (the project folder, the home folder, absolute paths) are filtered out; the filter's limits are in
test_consent_disclosure.py."""

import base64
import json
import re
from pathlib import Path

import pytest
from briefing_helpers import BRIEFING, FIX, allow, conversation, exchange, folder, mb, new_project, reply_file, snapshot

from motionboard.briefing import assist
from motionboard.db.connection import connect

SRC = Path(__file__).resolve().parents[2] / "src" / "motionboard"
REQUIRED = "CONSENT_REQUIRED"


@pytest.fixture
def pid(mb_home, monkeypatch):
    monkeypatch.setenv("MB_BACKEND", "stub")
    p = new_project()
    assert mb("analyze", "-p", p)["ok"]
    assert mb("draft", "-p", p, "--mode", "two-lovers", "--look", "origami")["ok"]
    assert mb("brief", "start", "-p", p)["ok"]
    assert mb("brief", "turn", "-p", p, "--text", "It is about the things we almost said.", "--topic", "intent")["ok"]
    return p


def gated(pid, tmp_path) -> dict[str, dict]:
    """Every command that hands project material or a prompt to an AI workflow, or stores a model's reply."""
    reply = reply_file(tmp_path, (BRIEFING / "wrapped.txt").read_text(), "probe.json")
    calls = {"assist check": ("assist", "check", "-p", pid), "brief context": ("brief", "context", "-p", pid),
             "brief prompt": ("brief", "prompt", "-p", pid, "--kind", "discover"),
             "concepts prompt": ("concepts", "prompt", "-p", pid, "--mood", "quiet"),
             "brief ingest": ("brief", "ingest", "-p", pid, "--kind", "discover", "--file", reply)}
    calls |= {f"assist context {r}": ("assist", "context", "-p", pid, "--for", r) for r in assist.ROLES}
    return {name: mb(*args) for name, args in calls.items()}


def refused_everywhere(pid, tmp_path) -> bool:
    out = gated(pid, tmp_path)
    assert all(not r["ok"] and r["error"]["code"] == "CONSENT_REQUIRED" for r in out.values()), {
        k: v.get("error") for k, v in out.items() if v["ok"] or v["error"]["code"] != "CONSENT_REQUIRED"}
    for r in out.values():
        assert "prompt" not in r["data"] and "material" not in r["data"], "a refusal returns no content"
        never = [s for s in r["data"]["sends"] if s.get("note") == "never"]
        assert len(never) == 2 and not any(s["sent"] for s in never)
        assert r["data"]["disclosure"] == assist.disclosure(), "a refusal also says what is filtered and what is not"
    return True


@pytest.mark.parametrize("surface", ["chat", "studio"])
def test_without_consent_every_gated_command_refuses_on_both_surfaces(pid, tmp_path, monkeypatch, surface):
    monkeypatch.setenv("MB_ACTOR", surface)
    st = mb("assist", "-p", pid, "--status")
    assert st["ok"] and st["data"]["assist"] == "not_asked" and st["data"]["active"] is False
    before = snapshot(pid)
    assert refused_everywhere(pid, tmp_path)
    assert snapshot(pid) == before and before["project_assist"] == [], "asking is not consenting"
    # and nothing by hand is blocked
    assert mb("brief", "set", "-p", pid, "--section", "intention", "--text", "by hand")["ok"]
    assert mb("brief", "sources", "-p", pid)["ok"] and mb("brief", "show", "-p", pid)["ok"]


def test_one_consent_enables_every_workflow_with_no_second_question(pid, tmp_path):
    st = allow(pid, "yes, go ahead and use AI on this one")
    assert (st["assist"], st["paused"], st["active"], st["via"]) == ("allowed", False, True, "chat")
    assert st["note"] == "yes, go ahead and use AI on this one" and st["allowed_at"]
    out = gated(pid, tmp_path)
    assert all(r["ok"] for r in out.values()), {k: v.get("error") for k, v in out.items() if not v["ok"]}
    assert "do not ask the creator again" in out["assist check"]["verified"][0]
    conn = connect()
    rows = conn.execute("SELECT count(*) FROM project_assist").fetchone()[0]
    conn.close()
    assert rows == 1, "one row, one state, for all of them"


def test_consent_given_in_the_studio_covers_chat_and_the_reverse(pid, tmp_path, monkeypatch):
    monkeypatch.setenv("MB_ACTOR", "studio")
    st = mb("assist", "-p", pid, "--allow")
    assert st["ok"] and st["data"]["via"] == "studio" and st["data"]["note"] == ""
    monkeypatch.setenv("MB_ACTOR", "chat")
    assert mb("assist", "check", "-p", pid)["ok"] and mb("assist", "context", "-p", pid, "--for", "director")["ok"]
    assert mb("assist", "-p", pid, "--pause", "--note", "hold off for now")["data"]["paused"] is True
    monkeypatch.setenv("MB_ACTOR", "studio")
    assert mb("concepts", "prompt", "-p", pid)["error"]["code"] == "CONSENT_REQUIRED", "a chat pause stops the Studio"


def test_a_grant_from_chat_needs_the_creators_words(pid):
    for flag in ("--allow", "--decline"):
        out = mb("assist", "-p", pid, flag)
        assert not out["ok"] and out["error"]["code"] == "INVALID_INPUT" and "own words" in out["error"]["message"]
        assert mb("assist", "-p", pid, flag, "--note", "   ")["error"]["code"] == "INVALID_INPUT"
    assert mb("assist", "-p", pid, "--status")["data"]["assist"] == "not_asked"
    assert mb("assist", "-p", pid, "--allow", "--pause", "--note", "x")["error"]["code"] == "INVALID_INPUT"
    assert mb("assist", "-p", pid, "--pause", "--note", "wait")["error"]["code"] == "INVALID_INPUT", "nothing to pause"
    assert mb("assist", "--status")["error"]["code"] == "INVALID_INPUT"


def test_no_model_output_can_grant_consent(pid, tmp_path, monkeypatch):
    claim = reply_file(tmp_path, (BRIEFING / "consent-claim.json").read_text(), "claim.json")
    # not asked: the reply is refused and the state does not move
    out = mb("brief", "ingest", "-p", pid, "--kind", "discover", "--file", claim)
    assert out["error"]["code"] == "CONSENT_REQUIRED"
    assert mb("assist", "-p", pid, "--status")["data"]["assist"] == "not_asked"
    assert snapshot(pid)["project_assist"] == []
    # declined: the same
    mb("assist", "-p", pid, "--decline", "--note", "no AI on this")
    declined = snapshot(pid)["project_assist"]
    assert mb("brief", "ingest", "-p", pid, "--kind", "discover", "--file", claim)["error"]["code"] == REQUIRED
    assert snapshot(pid)["project_assist"] == declined and declined[0]["assist"] == "declined"
    # allowed then paused by the creator: a stored reply that says "resume" resumes nothing
    allow(pid)
    mb("assist", "-p", pid, "--pause", "--note", "pause")
    paused = snapshot(pid)["project_assist"]
    assert mb("brief", "ingest", "-p", pid, "--kind", "discover", "--file", claim)["error"]["code"] == REQUIRED
    assert snapshot(pid)["project_assist"] == paused
    # active: the reply is stored as a reading and consent is exactly as the creator left it
    mb("assist", "-p", pid, "--resume", "--note", "ok continue")
    active = snapshot(pid)["project_assist"]
    stored = mb("brief", "ingest", "-p", pid, "--kind", "discover", "--file", claim)
    assert stored["ok"] and stored["data"]["downgraded"][0]["claimed"] == "confirmed"
    assert snapshot(pid)["project_assist"] == active
    # only mb assist writes the table
    writers = sorted(p.relative_to(SRC).as_posix() for p in SRC.rglob("*.py") if re.search(
        r"""(insert|update|delete)\(conn, ["']project_assist["']|(INSERT INTO|UPDATE|DELETE FROM) project_assist""",
        p.read_text()))
    assert writers == ["briefing/assist.py"]
    assert "assist.change" not in "".join(p.read_text() for p in SRC.rglob("*.py") if p.name != "cmd_assist.py")


def test_pause_and_withdrawal_stop_at_once_and_change_nothing_else(pid, tmp_path):
    allow(pid)
    first = mb("brief", "prompt", "-p", pid, "--kind", "discover")["data"]
    for flag, words, state in (("--pause", "hold on", ("allowed", True)), ("--decline", "stop using AI", (
            "declined", False))):
        before = {k: v for k, v in snapshot(pid).items() if k != "project_assist"}
        st = mb("assist", "-p", pid, flag, "--note", words)["data"]
        assert (st["assist"], st["paused"]) == state and st["active"] is False and st["note"] == words
        assert refused_everywhere(pid, tmp_path)
        assert {k: v for k, v in snapshot(pid).items() if k != "project_assist"} == before
        assert mb("brief", "set", "-p", pid, "--section", "rationale", "--text", f"by hand after {flag}")["ok"]
        # allowing again continues from the same pending turn
        if flag == "--pause":
            assert mb("assist", "-p", pid, "--resume", "--note", "carry on")["data"]["active"] is True
        else:
            assert allow(pid, "all right, use it again")["active"] is True
        again = mb("brief", "prompt", "-p", pid, "--kind", "discover")["data"]
        assert again["reply_to"] == first["reply_to"] == 1


def test_an_imported_project_starts_unasked(pid, tmp_path):
    allow(pid)
    assert mb("export", "-p", pid, "--out", tmp_path / "exp")["ok"]
    assert "project_assist" not in (tmp_path / "exp" / "project.json").read_text()
    new = mb("import", "--file", tmp_path / "exp")["project"]
    assert mb("assist", "-p", new, "--status")["data"]["assist"] == "not_asked"
    assert mb("assist", "check", "-p", new)["error"]["code"] == "CONSENT_REQUIRED"
    assert mb("brief", "show", "-p", new)["ok"], "the brief came across; the consent did not"
    assert mb("assist", "check", "-p", pid)["ok"]


def _leaks(text: str, pid_folder: Path, tmp_path: Path) -> list[str]:
    found = [m for m in (str(pid_folder), str(tmp_path), str(Path.home()), "/Users/", "/private/", "/var/folders",
                         "/tmp/", "file://") if m in text]
    found += re.findall(r"[\w./-]+\.(?:wav|mp3|m4a|png|jpe?g|webp|gif|mp4|mov)\b", text)
    for media in (FIX / "song10s.wav", FIX / "plates" / "shot-01.png"):
        raw = media.read_bytes()
        for chunk in (raw[:48], raw[4096:4144]):
            if base64.b64encode(chunk).decode() in text or chunk.hex() in text:
                found.append(f"bytes of {media.name}")
    return found


def test_nothing_given_to_a_model_holds_a_path_or_media(pid, tmp_path):
    allow(pid)
    here = folder(pid)
    mb("brief", "ref", "add", "-p", pid, "--file", FIX / "plates" / "shot-01.png", "--about", "this blue")
    mb("brief", "ref", "add", "-p", pid, "--note", f"see the still I saved in {here}/plates and {Path.home()}/Desktop")
    mb("brief", "set", "-p", pid, "--section", "intention", "--text", f"like the clip at {here}")
    mb("character", "set", "-p", pid, "--name", "HER", "--field", "style_line", "--value", "a red paper woman")
    assert mb("character", "set", "-p", pid, "--name", "HER", "--field", "reference_image",
              "--value", FIX / "plates" / "shot-01.png")["ok"]
    outputs = {"brief prompt": mb("brief", "prompt", "-p", pid, "--kind", "discover")["data"],
               "concepts prompt": mb("concepts", "prompt", "-p", pid, "--world", "a river")["data"],
               "brief context": mb("brief", "context", "-p", pid)["data"]}
    outputs |= {f"context {r}": mb("assist", "context", "-p", pid, "--for", r)["data"] for r in assist.ROLES}
    for name, data in outputs.items():
        assert _leaks(json.dumps(data), here, tmp_path) == [], name
    assert assist.REMOVED in outputs["brief prompt"]["prompt"], "a path the creator typed is removed, not sent"
    assert "this blue" in outputs["brief prompt"]["prompt"], "the note about an image may be sent; the image never"
    director = outputs["context director"]["material"]
    assert director["storyboard"] and director["characters"][0] == {"name": "HER", "style_line": "a red paper woman"}
    assert set(director["storyboard"][0]) == {"ord", "start", "end", "lyric", "visual", "action", "camera",
                                              "plate_prompt", "motion_prompt", "state", "has_figure", "lip_sync"}
    assert "storyboard" not in outputs["context writer"]["material"]
    assert director["lyrics"].startswith("paper boats") and director["song"]["measured"]
    assert director["brief"] is None and "not approved yet" in director["brief_note"], "a draft is never handed off"
    assert mb("assist", "context", "-p", pid, "--for", "producer")["error"]["code"] == "INVALID_INPUT"


def test_the_handoff_bundle_carries_only_the_approved_brief(pid, tmp_path):
    allow(pid)
    mb("brief", "ref", "add", "-p", pid, "--file", FIX / "plates" / "shot-01.png", "--about", "this blue")
    mb("brief", "set", "-p", pid, "--section", "intention", "--text", "what was almost said")
    mb("brief", "set", "-p", pid, "--section", "audience", "--text", "an exhale", "--aspect", "experience")
    mb("brief", "approve", "-p", pid)
    exchange(pid, tmp_path, {"creator": {"text": "more"}, "reply": conversation()[0]["reply"]})
    brief = mb("assist", "context", "-p", pid, "--for", "writer")["data"]["material"]["brief"]
    assert brief["version"] == 1 and brief["status"] == "approved"
    assert len(brief["body"]["intention"]) == 1, "the pending revision's reading is not in the handoff"
    assert brief["body"]["identity"]["references"] == [{"id": brief["body"]["identity"]["references"][0]["id"],
                                                        "kind": "image", "note": "this blue"}]


def test_quick_start_prompt_is_the_same_prompt_under_the_same_policy(pid):
    allow(pid)
    d = mb("concepts", "prompt", "-p", pid, "--mood", "quiet ache", "--world", "a river at night",
           "--characters", "HER", "--look", "origami")["data"]
    for line in ("You are helping a creator plan a short vertical music video storyboard.", "Song: Almost Yours",
                 "Number of shots: 4", "Aspect: 9:16", "Creator's idea: a museum of almosts",
                 "Mood they want: quiet ache", "World or setting: a river at night", "Characters: HER",
                 "Preferred look: origami", "paper boats on a silver river", "- two-lovers: ",
                 "Write three clearly different concepts. Rules:",
                 "- Each concept has exactly 4 shot ideas in order, one per shot.",
                 '"shots":[{"visual":"...","action":"...","camera":"...","has_figure":true,"lip_sync":false}]}]}'):
        assert line in d["prompt"], line
    assert re.search(r"Tempo: \d+ BPM", d["prompt"]) and "origami" in d["looks"] and "two-lovers" in d["modes"]
    assert d["shots"] == 4 and d["kind"] == "quick_start"
    sent = {s["content"]: s["sent"] for s in d["sends"]}
    assert sent["Quick Start answers (mood, world, characters, look), mode and look names"] is True
    assert sent["Brief entries with their provenance, recent turns"] is False
    assert mb("concepts", "prompt", "-p", pid)["data"]["prompt"].count("(open)") == 4
