"""Suggestions the creator asks for: one brief field, the idea, the emotional architecture (previews), and the
creator's own write path for the idea. Replies are recorded; no model is called."""

import json

import pytest
from briefing_helpers import FIX, allow, mb, new_project, reply_file, snapshot

from motionboard.briefing import prompts
from motionboard.db.connection import connect

KINDED = {"boundaries": ("non_negotiable", "avoid"), "preferences": ("strong_preference", "creative_freedom"),
          "production": ("constraint", "risk")}
ASPECTED = {"audience": ("who", "experience", "platform", "discovery"), "metaphor": ("central", "opportunity")}


@pytest.fixture
def pid(mb_home, monkeypatch):
    monkeypatch.setenv("MB_BACKEND", "stub")
    p = new_project(idea="a man who keeps the light on for someone who only comes when it is cold")
    assert mb("analyze", "-p", p)["ok"]
    assert mb("brief", "start", "-p", p)["ok"]
    allow(p)
    return p


def suggest(pid, *args):
    return mb("brief", "suggest", "-p", pid, *args)


def requests():
    """Every field request the Studio can make: each section, with each kind or aspect it offers."""
    out = []
    for section in prompts.FIELD_SECTIONS:
        if section in KINDED:
            out += [(section, ["--kind", k]) for k in KINDED[section]]
        elif section in ASPECTED:
            out += [(section, [])] + [(section, ["--aspect", a]) for a in ASPECTED[section]]
        else:
            out.append((section, []))
    return out


@pytest.mark.parametrize(("section", "extra"), requests())
def test_every_field_can_ask_and_its_section_kind_and_aspect_reach_the_prompt(pid, section, extra):
    before = snapshot(pid)
    out = suggest(pid, "--for", "field", "--section", section, *extra)
    assert out["ok"], out
    d = out["data"]
    assert d["section"] == section and d["mode"] == "suggest"
    assert f"Section: {section}" in d["prompt"]
    if extra:
        assert extra[1] in d["prompt"]
        assert d["field_kind" if extra[0] == "--kind" else "aspect"] == extra[1]
    assert snapshot(pid) == before  # building the prompt wrote nothing


def test_prompt_carries_lyrics_measured_facts_idea_and_existing_entries(pid):
    mb("brief", "set", "-p", pid, "--section", "intention", "--text", "being needed is not being loved")
    d = suggest(pid, "--for", "field", "--section", "intention")["data"]
    lyric = next(ln for ln in (FIX / "lyrics.txt").read_text().splitlines() if ln.strip())
    assert lyric.strip() in d["prompt"]
    assert "tempo_bpm" in d["prompt"] and "beat_count" in d["prompt"] and "line_times" in d["prompt"]
    assert "SUNG LINES IN THE WORKING SEGMENT" in d["prompt"]
    assert "keeps the light on" in d["prompt"]
    assert '"being needed is not being loved"' in d["prompt"].split("Already in this section:")[1].splitlines()[0]
    assert "Do not repeat anything the brief already says" in d["prompt"]


def test_a_draft_makes_it_an_enhancement_of_the_creators_words(pid):
    d = suggest(pid, "--for", "field", "--section", "boundaries", "--kind", "avoid", "--draft", "no rain")["data"]
    assert d["mode"] == "enhance"
    assert "<<<CREATOR DRAFT\nno rain\nCREATOR DRAFT>>>" in d["prompt"]


def test_no_media_file_and_no_local_path_reaches_the_prompt(pid):
    conn = connect()
    song, folder = conn.execute("SELECT song_path, folder FROM project WHERE id = ?", (pid,)).fetchone()
    conn.close()
    for args in (["--for", "field", "--section", "characters"], ["--for", "idea"], ["--for", "emotion"]):
        d = suggest(pid, *args)["data"]
        assert song not in d["prompt"] and folder not in d["prompt"]
        assert not any(ext in d["prompt"] for ext in (".wav", ".png", ".mp4"))
        assert {s["content"]: s["sent"] for s in d["sends"]}["Song audio, any audio file"] is False


@pytest.mark.parametrize("args", [["--for", "field", "--section", "intention"], ["--for", "idea"],
                                  ["--for", "emotion"]])
def test_consent_is_enforced_by_the_engine(pid, args):
    mb("assist", "-p", pid, "--pause", "--note", "hold off")
    out = suggest(pid, *args)
    assert not out["ok"] and out["error"]["code"] == "CONSENT_REQUIRED"
    assert "prompt" not in out["data"]
    mb("assist", "-p", pid, "--resume", "--note", "go on")
    mb("assist", "-p", pid, "--decline", "--note", "stop")
    assert suggest(pid, *args)["error"]["code"] == "CONSENT_REQUIRED"


def test_consent_withdrawn_while_the_model_answers_refuses_the_reply(pid, tmp_path):
    mb("assist", "-p", pid, "--decline", "--note", "stop")
    out = suggest(pid, "--for", "field", "--section", "intention", "--reply",
                  reply_file(tmp_path, {"text": "late", "reasoning": "x"}))
    assert out["error"]["code"] == "CONSENT_REQUIRED"


@pytest.mark.parametrize(("section", "extra", "why"), [
    ("boundaries", [], "needs --kind"), ("boundaries", ["--kind", "risk"], "needs --kind"),
    ("intention", ["--kind", "avoid"], "takes no --kind"), ("audience", ["--aspect", "central"], "takes --aspect"),
    ("emotion", [], "--section must be one of"), ("open_questions", [], "--section must be one of")])
def test_invalid_field_requests_are_refused(pid, section, extra, why):
    out = suggest(pid, "--for", "field", "--section", section, *extra)
    assert not out["ok"] and why in out["error"]["message"]


def test_a_field_reply_is_checked_and_stored_nowhere(pid, tmp_path):
    before = snapshot(pid)
    out = suggest(pid, "--for", "field", "--section", "audience", "--aspect", "experience", "--reply",
                  reply_file(tmp_path, "Here you go:\n{\"text\": \"  The ache of realising you were a shelter, "
                                       "not a home.  \", \"reasoning\": \"the bridge\", \"section\": \"boundaries\", "
                                       "\"provenance\": \"confirmed\"}"))
    assert out["ok"], out
    d = out["data"]
    assert d == {"for": "field", "section": "audience", "field_kind": None, "aspect": "experience",
                 "text": "The ache of realising you were a shelter, not a home.", "reasoning": "the bridge"}
    assert snapshot(pid) == before  # no entry, no version, no turn


@pytest.mark.parametrize("bad", ["not json at all", {"reasoning": "no text"}, {"text": ""}, {"text": 5},
                                 {"text": "x" * 1300}])
def test_a_malformed_field_reply_is_refused(pid, tmp_path, bad):
    before = snapshot(pid)
    out = suggest(pid, "--for", "field", "--section", "intention", "--reply", reply_file(tmp_path, bad))
    assert not out["ok"] and out["error"]["code"] == "INVALID_INPUT"
    assert snapshot(pid) == before


def test_idea_prompt_keeps_the_original_and_uses_the_unsaved_draft(pid):
    d = suggest(pid, "--for", "idea")["data"]
    assert d["mode"] == "enhance" and "keeps the light on" in d["original"]
    assert "<<<CREATOR IDEA\na man who keeps the light on" in d["prompt"]
    edited = suggest(pid, "--for", "idea", "--draft", "he stops waiting by the door")["data"]
    assert edited["original"] == "he stops waiting by the door" and "he stops waiting by the door" in edited["prompt"]
    empty = suggest(pid, "--for", "idea", "--draft", "")["data"]
    assert empty["mode"] == "suggest" and "has no idea for the film yet" in empty["prompt"]


def test_idea_reply_is_a_comparison_and_stores_nothing(pid, tmp_path):
    before = snapshot(pid)
    out = suggest(pid, "--for", "idea", "--reply", reply_file(tmp_path, {
        "idea": "He keeps the light on for someone who needs him, not loves him, until the night he turns it off.",
        "kept": "the light left on", "changed": "the turn", "reasoning": "the last chorus"}))
    assert out["ok"], out
    assert out["data"]["original"].startswith("a man who keeps the light on")
    assert out["data"]["idea"].endswith("turns it off.")
    assert snapshot(pid) == before


def test_saving_an_idea_updates_the_project_and_the_brief_together(pid):
    out = mb("brief", "idea", "-p", pid, "--text", "he turns the light off")
    assert out["ok"], out
    conn = connect()
    assert conn.execute("SELECT idea FROM project WHERE id = ?", (pid,)).fetchone()[0] == "he turns the light off"
    conn.close()
    body = mb("brief", "show", "-p", pid, "--pending")["data"]["body"]
    assert body["identity"]["supplied"]["idea"] == "he turns the light off"
    assert out["data"]["previous"].startswith("a man who keeps")


def test_saving_an_idea_on_an_approved_brief_opens_a_revision(pid):
    mb("brief", "set", "-p", pid, "--section", "intention", "--text", "being needed is not being loved")
    mb("brief", "set", "-p", pid, "--section", "audience", "--text", "the moment you stop waiting",
       "--aspect", "experience")
    assert mb("brief", "approve", "-p", pid)["ok"]
    out = mb("brief", "idea", "-p", pid, "--text", "the night he stops waiting")
    assert out["ok"] and out["data"]["brief"]["version"] == 2 and out["data"]["brief"]["status"] == "draft"
    approved = mb("brief", "show", "-p", pid, "--version", 1)["data"]
    assert approved["status"] == "approved"
    assert approved["body"]["identity"]["supplied"]["idea"].startswith("a man who keeps")
    assert mb("brief", "show", "-p", pid, "--pending")["data"]["body"]["identity"]["supplied"]["idea"] == \
        "the night he stops waiting"


def test_a_stale_idea_save_is_refused_and_changes_nothing(pid):
    before = snapshot(pid)
    out = mb("brief", "idea", "-p", pid, "--text", "x", "--if-updated-at", "2000-01-01T00:00:00Z")
    assert not out["ok"] and out["data"]["conflict"]
    after = snapshot(pid)
    assert after == before
    conn = connect()
    assert conn.execute("SELECT idea FROM project WHERE id = ?", (pid,)).fetchone()[0].startswith("a man who")
    conn.close()


def test_idea_without_a_brief_changes_only_the_project(mb_home):
    p = new_project()
    out = mb("brief", "idea", "-p", p, "--text", "a quieter idea")
    assert out["ok"] and out["data"]["brief"] is None


ARC = {"start": "comfort in being needed",
       "stages": [{"label": "devotion", "change": "he keeps the door open", "from": 0, "to": 2},
                  {"label": "doubt", "change": "he sees the pattern", "from": 2, "to": 5},
                  {"label": "clarity", "change": "he names it", "peak": True, "from": 5, "to": 8},
                  {"label": "release", "change": "he stops waiting", "from": 8, "to": 999}],
       "resolution": {"type": "resolved", "text": "he lets it go"}, "aftertaste": "quiet self-respect",
       "reasoning": "the bridge turns the song"}


def test_emotion_prompt_asks_for_an_interpreted_arc_over_the_measured_segment(pid):
    d = suggest(pid, "--for", "emotion")["data"]
    assert d["segment_s"] and "not measured markers" in d["prompt"]
    assert "Exactly one stage is the peak" in d["prompt"]


def test_emotion_reply_becomes_a_valid_arc_that_the_creator_path_accepts(pid, tmp_path):
    before = snapshot(pid)
    out = suggest(pid, "--for", "emotion", "--reply", reply_file(tmp_path, ARC))
    assert out["ok"], out
    arc = out["data"]["arc"]
    assert [s["label"] for s in arc["stages"]] == ["devotion", "doubt", "clarity", "release"]
    assert [s.get("peak", False) for s in arc["stages"]] == [False, False, True, False]
    assert "from" not in arc["stages"][3] and out["data"]["dropped_times"] == [4]  # 999 s is past the segment
    assert out["data"]["times"] and any("not a measured marker" in x for x in out["not_verified"])
    assert snapshot(pid) == before
    saved = mb("brief", "emotion", "-p", pid, "--file", reply_file(tmp_path, arc, "arc.json"))
    assert saved["ok"], saved


@pytest.mark.parametrize("bad", [
    {**ARC, "stages": ARC["stages"][:1]},
    {**ARC, "stages": [{**s, "peak": True} for s in ARC["stages"]]},
    {**ARC, "stages": [{**s, "peak": False} for s in ARC["stages"]]},
    {**ARC, "stages": [{"change": "no label", "peak": True}, {"label": "x"}]},
    {"stages": "not a list"}])
def test_an_unusable_arc_is_refused(pid, tmp_path, bad):
    out = suggest(pid, "--for", "emotion", "--reply", reply_file(tmp_path, bad))
    assert not out["ok"] and out["error"]["code"] == "INVALID_INPUT"


def test_suggest_refuses_mixed_arguments(pid):
    assert "for --for field" in suggest(pid, "--for", "idea", "--section", "intention")["error"]["message"]
    assert "--draft is for" in suggest(pid, "--for", "emotion", "--draft", "x")["error"]["message"]
    assert "--for must be one of" in suggest(pid, "--for", "shots")["error"]["message"]


def test_without_a_brief_fields_and_arc_wait_for_one_but_the_idea_does_not(mb_home, monkeypatch, tmp_path):
    monkeypatch.setenv("MB_BACKEND", "stub")
    p = new_project()
    assert mb("analyze", "-p", p)["ok"]
    allow(p)
    for args in (["--for", "field", "--section", "intention"], ["--for", "emotion"]):
        out = suggest(p, *args)
        assert out["error"]["code"] == "NOT_FOUND" and "mb brief start" in out["error"]["hint"]
    before = snapshot(p)
    d = suggest(p, "--for", "idea")["data"]
    assert "THE BRIEF: none yet." in d["prompt"] and "a museum of almosts" in d["prompt"]
    assert "tempo_bpm" in d["prompt"] and "SUNG LINES IN THE WORKING SEGMENT" in d["prompt"]
    out = suggest(p, "--for", "idea", "--reply", reply_file(tmp_path, {"idea": "A museum of almosts, room by room."}))
    assert out["ok"] and out["data"]["idea"] == "A museum of almosts, room by room."
    assert snapshot(p) == before
    assert mb("brief", "idea", "-p", p, "--text", "A museum of almosts, room by room.")["data"]["brief"] is None


def test_suggest_report_is_one_json_object(pid):
    from briefing_helpers import runner

    from motionboard.cli import app

    raw = runner.invoke(app, ["brief", "suggest", "-p", pid, "--for", "emotion", "--json"]).stdout
    assert json.loads(raw)["ok"]
