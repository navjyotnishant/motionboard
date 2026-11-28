"""Source material: supplied and measured kept apart, nothing interpreted, references as files with notes
(US1, SC-001, SC-008)."""

import json
import re

import pytest
from briefing_helpers import FIX, folder, mb, new_project

from motionboard.briefing import sources
from motionboard.db.connection import connect

SECTION_WORDS = re.compile(r"verse|chorus|bridge|hook|refrain|intro|outro", re.I)
MEANING_WORDS = re.compile(r"sad|happy|longing|melanchol|uplift|mood|emotion|feel", re.I)


@pytest.fixture
def env(mb_home, monkeypatch):
    monkeypatch.setenv("MB_BACKEND", "stub")


def test_measured_facts_carry_how_they_were_measured_and_no_interpretation(env):
    pid = new_project()
    assert mb("analyze", "-p", pid)["ok"]
    out = mb("brief", "sources", "-p", pid)
    d = out["data"]
    assert d["supplied"] == {"title": "Almost Yours", "idea": "a museum of almosts", "aspect": "9:16", "song": True,
                             "lyrics": True, "lyrics_lines": 4, "references": []}
    by_name = {m["name"]: m for m in d["measured"]}
    assert set(by_name) == {"segment", "duration_s", "tempo_bpm", "beat_count", "sung_lines", "line_times"}
    assert all(m["how"] for m in d["measured"])
    assert by_name["duration_s"]["value"] == pytest.approx(10.0, abs=0.05)
    assert by_name["sung_lines"]["value"] == 4 and len(by_name["line_times"]["value"]) == 4
    assert "not matched to the voice" in by_name["line_times"]["how"], "the stub does not align to a voice"
    assert all(set(x) == {"start", "end"} for x in by_name["line_times"]["value"]), "times only, no lyric meaning"
    passages = d["derived"][0]
    assert passages["name"] == "loudest_passages" and "measured loudness" in passages["from"]
    spans = [(x["from"], x["to"]) for x in passages["value"]]
    assert spans == sorted(spans) and all(0 <= a < b <= 10.05 for a, b in spans)
    assert all(spans[i][1] <= spans[i + 1][0] + 1e-6 for i in range(len(spans) - 1)), "passages do not overlap"
    facts = json.dumps(d["measured"]) + json.dumps(d["derived"])
    assert not SECTION_WORDS.search(facts) and not MEANING_WORDS.search(facts)
    assert any("sections" in x for x in d["not_measured"])
    assert any("not measured: song sections" in x for x in out["not_verified"])


def test_the_brief_keeps_a_measured_snapshot_written_by_the_engine(env):
    pid = new_project()
    mb("analyze", "-p", pid)
    assert mb("brief", "start", "-p", pid)["ok"]
    live = mb("brief", "sources", "-p", pid)["data"]
    snap = mb("brief", "show", "-p", pid)["data"]["body"]["identity"]["measured"]
    assert snap == {k: live[k] for k in ("measured", "derived", "not_measured")}
    assert not SECTION_WORDS.search(json.dumps(snap["measured"]) + json.dumps(snap["derived"]))
    # analysed again on another segment: the next save refreshes the snapshot, an approved version keeps its own
    mb("brief", "set", "-p", pid, "--section", "intention", "--text", "let go")
    mb("brief", "set", "-p", pid, "--section", "audience", "--text", "relief", "--aspect", "experience")
    mb("brief", "approve", "-p", pid)
    assert mb("analyze", "-p", pid, "--start", "2", "--end", "8")["ok"]
    mb("brief", "set", "-p", pid, "--section", "metaphor", "--text", "paper boats")
    v1 = mb("brief", "show", "-p", pid, "--version", "1")["data"]["body"]["identity"]["measured"]
    v2 = mb("brief", "show", "-p", pid, "--pending")["data"]["body"]["identity"]["measured"]
    assert v1 == snap
    assert {m["name"]: m["value"] for m in v2["measured"]}["duration_s"] == pytest.approx(6.0, abs=0.05)
    d = mb("brief", "diff", "-p", pid)["data"]
    assert d["counts"] == {"added": 1, "removed": 0, "changed": 0, "fields": 1}
    assert d["fields"][0]["path"] == "identity.measured", "new measurements are a difference, and are reported"


def test_a_project_with_no_song_or_no_lyrics_still_gets_a_brief(env):
    silent = new_project(title="Silent", song=None, lyrics=None, idea="")
    out = mb("brief", "start", "-p", silent)
    assert out["ok"], out
    d = mb("brief", "sources", "-p", silent)["data"]
    assert d["supplied"]["song"] is False and d["supplied"]["lyrics"] is False and d["supplied"]["lyrics_lines"] == 0
    assert d["measured"] == [] and d["derived"] == [] and "none was supplied" in d["not_measured"][0]
    ident = mb("brief", "show", "-p", silent)["data"]["body"]["identity"]
    assert ident["supplied"] == {"song": False, "lyrics": False, "idea": ""}

    instrumental = new_project(title="Instrumental", lyrics=None)
    mb("analyze", "-p", instrumental)
    d = mb("brief", "sources", "-p", instrumental)["data"]
    by_name = {m["name"]: m["value"] for m in d["measured"]}
    assert by_name["sung_lines"] == 0 and by_name["line_times"] == [] and by_name["tempo_bpm"] > 0

    unanalysed = new_project(title="Later")
    assert "not analysed yet" in mb("brief", "sources", "-p", unanalysed)["data"]["not_measured"][0]


def test_opening_a_brief_changes_nothing_else_in_an_existing_project(env):
    pid = new_project()
    mb("analyze", "-p", pid)
    assert mb("draft", "-p", pid, "--mode", "two-lovers", "--look", "origami")["ok"]
    mb("approve", "-p", pid, "--stage", "storyboard")

    def state():
        conn = connect()
        try:
            out = {t: [dict(r) for r in conn.execute(f"SELECT * FROM {t} ORDER BY 1")]
                   for t in ("shot", "character", "song_analysis", "stage_approval", "concept", "art_direction")}
            out["project"] = [{k: v for k, v in dict(r).items() if k != "updated_at"}
                              for r in conn.execute("SELECT * FROM project")]
            return out
        finally:
            conn.close()

    before = state()
    assert mb("brief", "start", "-p", pid)["ok"]
    mb("brief", "set", "-p", pid, "--section", "intention", "--text", "let go")
    assert state() == before
    assert (folder(pid) / "creative-brief.md").exists()


def test_references_are_files_in_the_project_with_the_creators_note(env, tmp_path):
    pid = new_project()
    mb("brief", "start", "-p", pid)
    img = mb("brief", "ref", "add", "-p", pid, "--file", FIX / "plates" / "shot-01.png",
             "--about", "this blue, this stillness")
    assert img["ok"], img
    ref = img["data"]["reference"]
    assert ref["kind"] == "image" and ref["note"] == "this blue, this stillness"
    assert ref["path"] == f"references/{ref['id']}.png" and not ref["path"].startswith("/")
    copy = folder(pid) / ref["path"]
    assert copy.read_bytes() == (FIX / "plates" / "shot-01.png").read_bytes()
    note = mb("brief", "ref", "add", "-p", pid, "--note", "like a letter left in a drawer")["data"]["reference"]
    link = mb("brief", "ref", "add", "-p", pid, "--link", "https://example.com/film", "--about", "the pacing")[
        "data"]["reference"]
    listed = mb("brief", "ref", "list", "-p", pid)["data"]["references"]
    assert [r["id"] for r in listed] == [ref["id"], note["id"], link["id"]]
    assert mb("brief", "sources", "-p", pid)["data"]["supplied"]["references"][0] == {
        "id": ref["id"], "kind": "image", "note": "this blue, this stillness"}, "sources never carry a path"

    for bad in (["--file", FIX / "lyrics.txt"], ["--file", tmp_path / "missing.png"], ["--link", "ftp://x"],
                ["--note", "a", "--link", "https://x.y"], []):
        assert not mb("brief", "ref", "add", "-p", pid, *bad)["ok"], bad
    assert len(list((folder(pid) / "references").iterdir())) == 1, "a refused reference leaves no file behind"

    # removed from a revision: the approved version still lists it, so the file stays
    mb("brief", "set", "-p", pid, "--section", "intention", "--text", "let go")
    mb("brief", "set", "-p", pid, "--section", "audience", "--text", "relief", "--aspect", "experience")
    mb("brief", "approve", "-p", pid)
    gone = mb("brief", "ref", "remove", "-p", pid, "--id", ref["id"])
    assert gone["ok"] and gone["data"]["file_kept"] is True and copy.exists()
    assert len(mb("brief", "show", "-p", pid)["data"]["body"]["identity"]["references"]) == 3
    assert mb("brief", "diff", "-p", pid)["data"]["fields"][0]["path"] == f"identity.references.{ref['id']}"
    assert mb("brief", "ref", "remove", "-p", pid, "--id", "RNOPE")["error"]["code"] == "NOT_FOUND"


def test_a_reference_removed_from_its_only_version_takes_its_copy_with_it(env):
    pid = new_project()
    mb("brief", "start", "-p", pid)
    ref = mb("brief", "ref", "add", "-p", pid, "--file", FIX / "plates" / "shot-01.png")["data"]["reference"]
    out = mb("brief", "ref", "remove", "-p", pid, "--id", ref["id"])
    assert out["data"]["file_kept"] is False and not (folder(pid) / ref["path"]).exists()
    assert (FIX / "plates" / "shot-01.png").exists(), "the creator's own file is never touched"


def test_loudest_passages_are_arithmetic_on_the_stored_curve():
    curve = [0.1] * 48 + [0.9] * 96 + [0.2] * 48 + [0.6] * 48  # 10 s at 24 fps
    got = sources.loudest_passages(curve, 10.0)
    assert got[0]["from"] == pytest.approx(2.0, abs=0.5) and got[0]["level"] > 0.85
    assert [g["from"] for g in got] == sorted(g["from"] for g in got) and len(got) <= sources.PASSAGES
    assert sources.loudest_passages([], 10.0) == [] and sources.loudest_passages(curve, 0) == []
