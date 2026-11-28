"""Brief to Bible and to the storyboard (US8, SC-009): the starter is filled only from what the creator confirmed,
writes one file and no Bible row; the Bible records the brief it was built on; a newer brief is reported and
nothing is regenerated; the storyboard waits for an approved brief only in a project that has one."""

import json
from pathlib import Path

import pytest
from briefing_helpers import FIX, allow, mb, new_project, reply_file

from motionboard.briefing import handoff
from motionboard.db.connection import connect

ALMOST = FIX / "almost-yours"


@pytest.fixture
def pid(mb_home, monkeypatch):
    monkeypatch.setenv("MB_BACKEND", "stub")
    p = new_project()
    assert mb("analyze", "-p", p)["ok"]
    assert mb("brief", "start", "-p", p)["ok"]
    return p


def put(pid, section, text, *extra):
    out = mb("brief", "set", "-p", pid, "--section", section, "--text", text, *extra)
    assert out["ok"], out
    return out["data"]["entry"]["id"]


def art_rows():
    conn = connect()
    try:
        return [dict(r) for r in conn.execute("SELECT * FROM art_direction ORDER BY version")]
    finally:
        conn.close()


def brief(pid, tmp_path):
    """A brief with confirmed entries, readings, a suggestion and a rejection in the sections the starter reads."""
    ids = {"intention": put(pid, "intention", "show what was almost said"),
           "experience": put(pid, "audience", "a held breath, then relief", "--aspect", "experience"),
           "concept": put(pid, "direction", "A museum of things that almost happened"),
           "premise": put(pid, "direction", "She walks its rooms and leaves one exhibit unfinished"),
           "nn": put(pid, "boundaries", "her face is never shown", "--kind", "non_negotiable"),
           "avoid": put(pid, "boundaries", "no rain", "--kind", "avoid"),
           "pref": put(pid, "preferences", "long takes", "--kind", "strong_preference"),
           "free": put(pid, "preferences", "the colour of the walls", "--kind", "creative_freedom"),
           "char": put(pid, "characters", "HER, alone"), "prod": put(pid, "production", "one room", "--kind",
                                                                     "constraint"),
           "q": put(pid, "open_questions", "does HE appear?")}
    allow(pid)
    mb("brief", "turn", "-p", pid, "--text", "go on")
    reply = {"reply": "Some readings.", "questions": [], "proposals": [
        {"section": "metaphor", "aspect": "central", "text": "a museum as memory", "provenance": "inferred",
         "reasoning": "the creator's idea line", "confidence": "medium"},
        {"section": "emotion", "text": "longing", "provenance": "inferred", "reasoning": "the first lyric",
         "stage": {"slot": "start", "label": "longing"}},
        {"section": "audience", "aspect": "experience", "text": "quiet devastation", "provenance": "recommended",
         "reasoning": "a suggestion"},
        {"section": "direction", "text": "told backwards", "provenance": "inferred", "reasoning": "a reading"}]}
    stored = mb("brief", "ingest", "-p", pid, "--kind", "discover", "--file", reply_file(tmp_path, reply))
    assert stored["ok"], stored
    ids["bad"] = put(pid, "metaphor", "a hall of mirrors", "--aspect", "central")
    mb("brief", "reject", "-p", pid, "--entry", ids["bad"])
    assert mb("brief", "approve", "-p", pid)["ok"]
    return ids


def test_the_starter_needs_an_approved_brief(pid, tmp_path):
    put(pid, "intention", "x")
    out = mb("art", "seed", "-p", pid, "--from-brief", "--out", tmp_path / "seed.json")
    assert out["error"]["code"] == "GATE_NOT_APPROVED" and not (tmp_path / "seed.json").exists()
    assert mb("art", "seed", "-p", pid, "--out", tmp_path / "seed.json")["error"]["code"] == "INVALID_INPUT"


def test_only_confirmed_entries_fill_the_starter_and_each_field_is_traced(pid, tmp_path):
    ids = brief(pid, tmp_path)
    before = art_rows()
    out = mb("art", "seed", "-p", pid, "--from-brief", "--out", tmp_path / "seed.json")
    assert out["ok"], out
    assert art_rows() == before == [], "no art direction row is created by the starter"
    doc = json.loads((tmp_path / "seed.json").read_text())
    assert doc["kind"] == handoff.KIND and doc["from_brief_version"] == 1 and doc["not_filled"] == handoff.NOT_FILLED
    ident = doc["identity"]
    assert ident["concept"] == {"value": "A museum of things that almost happened", "from": "direction",
                                "entry": ids["concept"]}
    assert ident["premise"]["entry"] == ids["premise"]
    assert ident["audience_experience"] == {"value": "a held breath, then relief", "from": "audience",
                                            "entry": ids["experience"]}
    empty = {"value": None, "from": None, "entry": None}
    assert ident["central_metaphor"] == empty, "the only central metaphors are a reading and a rejected entry"
    assert ident["emotional_intention"] == empty, "the start of the arc is a reading the creator never accepted"
    assert ident["song_relationship"] == empty
    body = mb("brief", "show", "-p", pid)["data"]["body"]
    from motionboard.briefing import model

    prov = {e["id"]: e["provenance"] for _, e in model.iter_entries(body)}
    assert all(prov[f["entry"]] == "confirmed" for f in ident.values() if f["entry"])
    assert doc["carry_forward"] == {"non_negotiable": ["her face is never shown"], "avoid": ["no rain"],
                                    "strong_preference": ["long takes"], "characters": ["HER, alone"],
                                    "production": ["one room"], "intention": ["show what was almost said"]}
    ref = doc["for_reference_only"]
    assert {(r["field"], r["text"]) for r in ref["readings"]} == {
        ("central_metaphor", "a museum as memory"), ("emotional_intention", "longing"), ("concept", "told backwards")}
    assert all(prov[r["entry"]] == "inferred" and r["reasoning"] for r in ref["readings"])
    assert ref["open_questions"] == ["does HE appear?"]
    text = json.dumps(doc)
    assert "quiet devastation" not in text and "hall of mirrors" not in text, "suggested and rejected are left out"
    assert out["data"]["filled"] == ["concept", "premise", "audience_experience"]
    assert sorted(p.name for p in tmp_path.iterdir() if p.suffix == ".json" and p.name != "reply.json") == ["seed.json"]


def test_a_starter_is_refused_as_a_bible(pid, tmp_path):
    brief(pid, tmp_path)
    mb("art", "seed", "-p", pid, "--from-brief", "--out", tmp_path / "seed.json")
    out = mb("art", "draft", "-p", pid, "--file", tmp_path / "seed.json")
    assert out["error"]["code"] == "INVALID_INPUT" and "not a Bible" in out["error"]["message"]
    assert art_rows() == []


def test_the_bible_records_its_brief_and_a_newer_brief_is_only_reported(pid, tmp_path):
    ids = brief(pid, tmp_path)
    assert mb("draft", "-p", pid, "--mode", "two-lovers", "--look", "origami", "--shots-file", ALMOST / "shots.json")[
        "ok"]
    d = mb("art", "draft", "-p", pid, "--file", ALMOST / "bible.json", "--profile", "full")
    assert d["ok"] and d["data"]["brief_version"] == 1 and d["data"]["brief_newer"] is False
    assert mb("art", "approve", "-p", pid)["ok"]
    shown = mb("art", "show", "-p", pid)
    assert shown["data"]["brief_version"] == 1 and shown["data"]["brief_newer"] is False
    before = art_rows()
    conn = connect()
    shots = [dict(r) for r in conn.execute("SELECT * FROM shot ORDER BY ord")]
    conn.close()

    mb("brief", "edit", "-p", pid, "--entry", ids["concept"], "--text", "A museum of almosts, closing for good")
    put(pid, "production", "no night shoots", "--kind", "constraint")
    ok = mb("brief", "approve", "-p", pid)
    assert ok["data"]["bible"] == {"version": 1, "status": "approved", "brief_version": 1, "brief_newer": True,
                                   "changed_sections": ["direction"]}
    assert any("built on brief version 1" in x and "direction" in x and "Nothing in the Bible" in x
               for x in ok["not_verified"])
    assert art_rows() == before, "no Bible version was created, changed, re-approved or marked"
    conn = connect()
    assert [dict(r) for r in conn.execute("SELECT * FROM shot ORDER BY ord")] == shots
    conn.close()
    for cmd in ("show", "check"):
        out = mb("art", cmd, "-p", pid)
        assert out["data"]["brief_version"] == 1 and out["data"]["brief_newer"] is True
        assert any("newer creative brief" in x and "nothing was changed" in x for x in out["not_verified"])
    # the designer revises the Bible when the creator chooses: the new version records the newer brief
    rev = mb("art", "draft", "-p", pid, "--file", ALMOST / "bible-v2.json", "--note", "after brief v2")
    assert rev["data"]["version"] == 2 and rev["data"]["brief_version"] == 2 and rev["data"]["brief_newer"] is False
    assert mb("art", "show", "-p", pid)["data"]["brief_version"] == 1, "the approved Bible keeps its own link"
    # and the link survives export and import
    assert mb("export", "-p", pid, "--out", tmp_path / "exp", "--no-media")["ok"]
    new = mb("import", "--file", tmp_path / "exp")["project"]
    assert mb("art", "show", "-p", new)["data"]["brief_version"] == 1
    assert mb("art", "show", "-p", new, "--pending")["data"]["brief_version"] == 2


def test_a_bible_made_without_a_brief_records_none(mb_home, monkeypatch):
    monkeypatch.setenv("MB_BACKEND", "stub")
    p = new_project(title="Template")
    mb("analyze", "-p", p)
    assert mb("draft", "-p", p, "--mode", "two-lovers", "--look", "origami",
              "--shots-file", ALMOST / "shots.json")["ok"]
    d = mb("art", "draft", "-p", p, "--file", ALMOST / "bible.json", "--profile", "full")
    assert d["data"]["brief_version"] is None and d["data"]["brief_newer"] is False
    assert art_rows()[0]["brief_id"] is None
    assert not any("creative brief" in x for x in mb("art", "show", "-p", p, "--pending")["not_verified"])


def test_the_storyboard_waits_for_an_approved_brief_only_where_there_is_a_brief(pid):
    draft = ("draft", "-p", pid, "--mode", "two-lovers", "--look", "origami")
    refused = mb(*draft)
    assert refused["error"]["code"] == "GATE_NOT_APPROVED" and "creative brief" in refused["error"]["message"]
    assert "mb brief check" in refused["error"]["hint"] and "mb brief discard" in refused["error"]["hint"]
    conn = connect()
    assert conn.execute("SELECT count(*) FROM shot").fetchone()[0] == 0
    conn.close()
    put(pid, "intention", "x")
    put(pid, "audience", "y", "--aspect", "experience")
    assert mb("brief", "submit", "-p", pid)["ok"] and mb(*draft)["error"]["code"] == "GATE_NOT_APPROVED"
    assert mb("brief", "approve", "-p", pid)["ok"]
    assert mb(*draft)["ok"]
    put(pid, "metaphor", "a revision is open")  # an approved brief with a revision open still drafts
    assert mb(*draft, "--replace")["ok"]


def test_discarding_the_draft_brief_lets_the_project_draft_without_one(pid):
    draft = ("draft", "-p", pid, "--mode", "two-lovers", "--look", "origami")
    assert mb(*draft)["error"]["code"] == "GATE_NOT_APPROVED"
    assert mb("brief", "discard", "-p", pid)["ok"]
    assert mb(*draft)["ok"]


def test_a_project_without_a_brief_drafts_as_it_always_did(mb_home, monkeypatch):
    monkeypatch.setenv("MB_BACKEND", "stub")
    p = new_project(title="Template")
    mb("analyze", "-p", p)
    out = mb("draft", "-p", p, "--mode", "two-lovers", "--look", "origami")
    assert out["ok"] and out["data"]["shots"] == 4
    assert not (Path(mb("project", "list")["data"]["projects"][0]["folder"]) / "creative-brief.md").exists()
