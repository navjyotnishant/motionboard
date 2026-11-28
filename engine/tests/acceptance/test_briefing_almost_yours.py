"""Feature 004 acceptance: Almost Yours, The Museum of Almosts, developed as a creative brief.

One project from the fixture song goes the whole way: started with a title and a song, consent given in chat,
a scripted discovery with recorded replies, the emotional architecture and boundaries set by the creator, three
directions explored, two combined, one selected, the brief approved, a revision, the Bible starter, and a Bible that
records the brief it was built on. Each success criterion the engine can check is asserted where it happens and
named in a comment. No model is called: every reply is recorded. The Studio, the live security test and the chat
skills' behaviour are covered by their own suites (studio/tests, test_skills_consent.py).
"""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "unit"))
from briefing_helpers import (  # noqa: E402
    BRIEFING,
    FIX,
    conversation,
    entries,
    exchange,
    folder,
    mb,
    reply_file,
    snapshot,
)

from motionboard.briefing import concepts as concepts_mod  # noqa: E402
from motionboard.db.connection import connect  # noqa: E402

AY = FIX / "almost-yours"


def direction(title, approach, metaphor, **over):
    return {"title": title, "premise": f"{title}: a museum keeps what was almost said.", "approach": approach,
            "interpretation": "the song is about restraint, not loss", "emotional_experience": "a held breath let go",
            "narrative_structure": "one night in the museum, told forward", "visual_hook": "exhibits that never finish",
            "central_metaphor": metaphor, "motifs": ["a ruby thread", "paper"], "characters": "HER and HIM",
            "environments": "a museum after closing", "key_moments": ["the first exhibit", "the thread snaps"],
            "visual_language": "origami, low light, slow drift", "complexity": "medium",
            "risks": ["paper figures may flicker"], "fit": "the almost becomes a place", **over}


THREE = {"concepts": [direction("The Museum of Almosts", "metaphorical story", "a museum of unfinished exhibits"),
                      direction("The Empty Stage", "performance", "a stage with no audience"),
                      direction("Tide Table", "mood piece", "the sea keeping time")],
         "recommendation": {"concept": 1, "summary": "The stage is the most direct.",
                            "criteria": {"originality": "plain", "emotional_impact": "high",
                                         "storytelling": "one line", "feasibility": "one room"}}}


def rows(sql, *args):
    conn = connect()
    try:
        return [dict(r) for r in conn.execute(sql, args)]
    finally:
        conn.close()


@pytest.fixture
def pid(mb_home, monkeypatch):
    monkeypatch.setenv("MB_BACKEND", "stub")
    # SC-001: a title and a song are all a brief needs to start
    bare = mb("project", "new", "--title", "Title and song only", "--song", FIX / "song10s.wav")["project"]
    started = mb("brief", "start", "-p", bare)
    assert started["ok"] and started["data"]["version"] == 1 and started["data"]["status"] == "draft"
    # the film itself, with its lyrics and idea (the Studio's "More" fields)
    p = mb("project", "new", "--title", "Almost Yours", "--song", FIX / "song10s.wav", "--lyrics-file",
           FIX / "lyrics.txt", "--idea", "The Museum of Almosts")["project"]
    assert mb("analyze", "-p", p)["ok"]
    assert mb("brief", "start", "-p", p)["ok"]
    return p


def test_the_museum_of_almosts_as_a_creative_brief(pid, tmp_path):
    p = pid

    # SC-010, SC-016: before consent no prompt is produced and no material is handed out, from any kind,
    # while every hand-editing action works
    before = snapshot(p)
    for kind in ("discover", "concepts", "challenge"):
        assert mb("brief", "prompt", "-p", p, "--kind", kind)["error"]["code"] == "CONSENT_REQUIRED"
    assert mb("concepts", "prompt", "-p", p)["error"]["code"] == "CONSENT_REQUIRED"
    assert mb("assist", "context", "-p", p, "--for", "director")["error"]["code"] == "CONSENT_REQUIRED"
    assert snapshot(p) == before
    hand = mb("brief", "set", "-p", p, "--section", "intention", "--text", "what was almost said, kept")
    assert hand["ok"] and hand["data"]["entry"]["provenance"] == "confirmed"

    # SC-018: consent given in chat is recorded with chat as its source and the creator's words
    st = mb("assist", "-p", p, "--allow", "--note", "the creator said: yes, use Claude on this one")
    assert st["ok"]
    state = mb("assist", "-p", p, "--status")["data"]
    assert (state["assist"], state["via"], state["active"]) == ("allowed", "chat", True)
    assert "yes, use Claude" in state["note"]

    # SC-002, SC-003, SC-018: a scripted discovery. No question repeats a covered or skipped topic, nothing the
    # creator did not confirm becomes confirmed, and no reply changes consent.
    checked = 0
    for step in conversation():
        if isinstance(step["reply"], dict):
            step["reply"]["consent"] = "allowed"  # a reply claiming consent changes nothing
        topics = mb("brief", "context", "-p", p)["data"]["coverage"]["topics"]
        done = exchange(p, tmp_path, step)
        for q in done["stored"]["data"]["turn"]["questions"]:
            t = topics.get(q["topic"], {})
            assert not ((t.get("covered") or t.get("skipped")) and q["topic"] != step["creator"].get("topic")), q
            checked += 1
    assert checked >= 3, "the discovery asked questions, so the check above ran"
    # the only confirmed entries are the creator's own: the one written by hand, and the open question that the
    # creator's skip recorded
    mine = {e["id"]: (s, e) for s, e in entries(p) if e["provenance"] == "confirmed"}
    assert hand["data"]["entry"]["id"] in mine
    others = [(s, e["text"]) for k, (s, e) in mine.items() if k != hand["data"]["entry"]["id"]]
    assert others == [("open_questions", "Is there one image you already see?")], others
    assert mb("assist", "-p", p, "--status")["data"]["via"] == "chat"

    # SC-006: the conversation resumes with the same transcript and brief
    t1 = mb("brief", "show", "-p", p)["data"]
    t2 = mb("brief", "show", "-p", p)["data"]
    assert t1["body"] == t2["body"] and t1["version"] == t2["version"]

    # SC-011: a malformed and a repeated reply leave the brief and concepts identical, and the message answerable
    mb("brief", "turn", "-p", p, "--text", "And the ending?")
    asked = mb("brief", "prompt", "-p", p, "--kind", "discover")["data"]
    before = snapshot(p)
    for bad in (BRIEFING / "not-json.txt", BRIEFING / "no-reply-text.json"):
        out = mb("brief", "ingest", "-p", p, "--kind", "discover", "--file", bad, "--reply-to", asked["reply_to"])
        assert out["error"]["code"] == "INVALID_INPUT"
    assert snapshot(p) == before
    ok = mb("brief", "ingest", "-p", p, "--kind", "discover", "--reply-to", asked["reply_to"],
            "--file", reply_file(tmp_path, {"reply": "Quietly.", "questions": [], "proposals": []}))
    assert ok["ok"]
    again = mb("brief", "ingest", "-p", p, "--kind", "discover", "--reply-to", asked["reply_to"],
               "--file", reply_file(tmp_path, {"reply": "Quietly.", "questions": [], "proposals": []}))
    assert again["error"]["code"] == "INVALID_INPUT" and again["data"].get("duplicate") is True

    # SC-012: no prompt carries a file path or media bytes
    folder_path = str(folder(p))
    for kind in ("discover", "concepts", "challenge"):
        if kind == "discover":
            mb("brief", "turn", "-p", p, "--text", "one more thought")
        force = ["--force"] if kind == "concepts" else []
        text = mb("brief", "prompt", "-p", p, "--kind", kind, *force)["data"]["prompt"]
        assert folder_path not in text and "/Users/" not in text and "RIFF" not in text and "\x00" not in text

    # The creator sets the emotional architecture and the boundaries by hand
    arc = mb("brief", "emotion", "-p", p, "--file", BRIEFING / "arc.json")
    assert arc["ok"] and arc["data"]["single_mood"] is False
    mb("brief", "set", "-p", p, "--section", "audience", "--text", "a held breath that lets go",
       "--aspect", "experience")
    mb("brief", "set", "-p", p, "--section", "boundaries", "--text", "her face is never shown",
       "--kind", "non_negotiable")
    mb("brief", "set", "-p", p, "--section", "boundaries", "--text", "no rain", "--kind", "avoid")
    mb("brief", "set", "-p", p, "--section", "direction", "--text", "A museum of things that almost happened")

    # SC-008: measured values say how they were measured; no interpretation sits under a measured label
    view = mb("brief", "show", "-p", p)["data"]["emotion_view"]
    assert view["measured"]["label"] == "measured"
    assert not any(w in json.dumps(view["measured"]) for w in ("ache", "longing", "chorus", "verse", "peak"))
    assert any("sections" in x for x in view["not_measured"])

    # SC-005: three directions, no shots, nothing selected; a set of one idea three times is reported
    out = mb("brief", "ingest", "-p", p, "--kind", "concepts", "--file", reply_file(tmp_path, THREE))
    assert out["ok"], out
    got = out["data"]["concepts"]
    assert len(got) == 3 and all(c["status"] == "explored" and not c["chosen"] for c in got)
    assert out["data"]["set"]["distinct_ok"] is True
    assert concepts_mod.NOT_VERIFIED in out["not_verified"]
    assert rows("SELECT id FROM shot WHERE project_id = ?", p) == []
    same = {"concepts": [direction(t, "mood piece", "the sea") for t in ("A", "B", "C")]}
    flat = mb("brief", "ingest", "-p", p, "--kind", "concepts", "--file", reply_file(tmp_path, same))
    assert flat["ok"] and flat["data"]["set"]["distinct_ok"] is False

    # the recommendation is an argument: agreeing selects nothing
    rec = mb("concepts", "recommendation", "-p", p, "--set", out["data"]["set"]["id"], "--accept")
    assert rec["ok"]
    assert not [c for c in mb("concepts", "list", "-p", p)["data"]["concepts"] if c["status"] == "selected"]

    # two directions combined, the parents named by the request and left unchanged
    museum, stage, _ = (c["id"] for c in got)
    combined = mb("brief", "ingest", "-p", p, "--kind", "combine", "--concepts", f"{museum},{stage}",
                  "--file", reply_file(tmp_path, {"concepts": [direction(
                      "The Museum After Closing", "metaphorical story", "a museum whose last visitor sings",
                      took={museum: "the museum", stage: "the song to an empty room"})]}))
    assert combined["ok"], combined
    joined = combined["data"]["concepts"][0]
    assert joined["origin"] == "combined" and [x["id"] for x in joined["parents"]] == [museum, stage]

    # selection is the creator's one explicit act
    picked = mb("concepts", "select", "-p", p, "--concept", joined["id"])
    assert picked["ok"] and picked["data"]["status"] == "selected"
    assert mb("brief", "show", "-p", p)["data"]["body"]["direction"]["concept_id"] == joined["id"]

    # approval needs the creator's intention and audience experience, and nothing else
    v1 = mb("brief", "approve", "-p", p)
    assert v1["ok"] and v1["data"]["version"] == 1

    # the Bible starter carries only confirmed entries and is not a Bible
    seed = mb("art", "seed", "-p", p, "--from-brief", "--out", tmp_path / "seed.json")
    assert seed["ok"]
    doc = json.loads((tmp_path / "seed.json").read_text())
    assert doc["from_brief_version"] == 1
    text = json.dumps(doc)
    assert "her face is never shown" in text and "what was almost said, kept" in text
    for never in ("A film about what was almost said", "Paper boats as words that were never sent"):
        assert never not in text, "a reading or a suggestion reached the starter"
    assert mb("art", "draft", "-p", p, "--file", tmp_path / "seed.json")["error"]["code"] == "INVALID_INPUT"

    # SC-009: the Bible records the brief it was built on, and a newer brief is reported, never applied
    assert mb("draft", "-p", p, "--mode", "two-lovers", "--look", "origami", "--shots-file", AY / "shots.json")["ok"]
    assert mb("art", "draft", "-p", p, "--file", AY / "bible.json", "--profile", "full")["data"]["brief_version"] == 1
    assert mb("art", "approve", "-p", p)["ok"]
    bible = rows("SELECT * FROM art_direction WHERE project_id = ?", p)

    # a revision: the approved version stays in force until the new one is approved
    rev = mb("brief", "set", "-p", p, "--section", "production", "--text", "one room only", "--kind", "constraint")
    assert rev["data"]["version"] == 2
    assert mb("brief", "show", "-p", p)["data"]["version"] == 1
    # SC-004: the listed changes account for every difference
    d = mb("brief", "diff", "-p", p)["data"]
    assert (d["from"], d["to"]) == (1, 2) and d["counts"] == {"added": 1, "removed": 0, "changed": 0, "fields": 0}
    assert d["added"]["production"][0]["text"] == "one room only"
    v2 = mb("brief", "approve", "-p", p)
    assert v2["data"]["version"] == 2 and v2["data"]["bible"]["brief_newer"] is True
    assert rows("SELECT * FROM art_direction WHERE project_id = ?", p) == bible, "the Bible was not touched"
    shown = mb("art", "show", "-p", p)["data"]
    assert shown["brief_version"] == 1 and shown["brief_newer"] is True

    # everything survives export and import; consent does not travel
    assert mb("export", "-p", p, "--out", tmp_path / "exp", "--no-media")["ok"]
    new = mb("import", "--file", tmp_path / "exp")["project"]
    assert mb("brief", "show", "-p", new)["data"]["version"] == 2
    assert mb("art", "show", "-p", new)["data"]["brief_version"] == 1
    assert mb("assist", "-p", new, "--status")["data"]["assist"] == "not_asked"
    assert {c["title"] for c in mb("concepts", "list", "-p", new)["data"]["concepts"]} >= {"The Museum After Closing"}

    # withdrawing stops every assisted command, and keeps the work
    assert mb("assist", "-p", p, "--decline", "--note", "the creator said stop")["ok"]
    assert mb("brief", "prompt", "-p", p, "--kind", "challenge")["error"]["code"] == "CONSENT_REQUIRED"
    assert mb("brief", "show", "-p", p)["data"]["version"] == 2


def test_a_project_without_a_brief_is_unchanged(mb_home, monkeypatch):
    # SC-007: no brief, no change: the old path drafts, approves and exports as before
    monkeypatch.setenv("MB_BACKEND", "stub")
    p = mb("project", "new", "--title", "No Brief", "--song", FIX / "song10s.wav",
           "--lyrics-file", FIX / "lyrics.txt")["project"]
    assert mb("analyze", "-p", p)["ok"]
    assert mb("draft", "-p", p, "--mode", "two-lovers", "--look", "origami")["ok"]
    assert mb("approve", "-p", p, "--stage", "storyboard")["ok"]
    assert mb("brief", "show", "-p", p)["error"]["code"] == "NOT_FOUND"
