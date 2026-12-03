"""Take check (MOT-182): the rules, and how a flagged take is held at review and at the clips gate."""

import json

import pytest
from typer.testing import CliRunner

from motionboard.cli import app
from motionboard.db.connection import connect
from motionboard.quality import takes

runner = CliRunner()


def mb(*args):
    return json.loads(runner.invoke(app, [*map(str, args), "--json"]).stdout)


def frames(*rows):
    return [(t, f) for t, f in rows]


# Numbers below are what Apple Vision reported for real takes on 2026-12-02.

def test_a_stranger_walking_into_an_empty_close_up_is_flagged():
    plate = {"humans": 0, "faces": 0, "animals": ["Dog"]}
    seen = frames((0.2, {"humans": 0, "faces": 0, "animals": ["Dog"], "distance": 0.23}),
                  (1.8, {"humans": 2, "faces": 1, "animals": ["Dog"], "distance": 0.80}))
    flags = takes.flags_for(plate, seen)
    assert any("2 people at 1.8 s; the plate has 0" in f for f in flags)
    assert any("drifts far from the plate" in f for f in flags)


def test_the_dog_morphing_away_is_flagged():
    plate = {"humans": 0, "faces": 0, "animals": ["Dog"]}
    seen = frames((2.1, {"humans": 2, "faces": 2, "animals": [], "distance": 0.80}))
    assert any("animal in the plate is not found at 2.1 s" in f for f in takes.flags_for(plate, seen))


def test_a_second_face_with_the_same_people_count_is_flagged():
    plate = {"humans": 1, "faces": 1, "animals": []}
    seen = frames((1.0, {"humans": 1, "faces": 2, "animals": [], "distance": 0.29}))
    assert takes.flags_for(plate, seen) == ["2 faces at 1.0 s; the plate has 1: a face appears or changes"]


def test_a_good_take_with_normal_drift_has_no_flags():
    plate = {"humans": 1, "faces": 1, "animals": ["Dog"]}
    seen = frames(*[(t, {"humans": 1, "faces": 1, "animals": ["Dog"], "distance": d})
                    for t, d in ((0.1, 0.25), (1.0, 0.39), (2.0, 0.46))])
    assert takes.flags_for(plate, seen) == []


def test_a_time_lapse_sunrise_stays_under_the_drift_line():
    plate = {"humans": 0, "faces": 0, "animals": []}
    seen = frames((3.5, {"humans": 0, "faces": 0, "animals": [], "distance": 0.68}))
    assert takes.flags_for(plate, seen) == []


@pytest.fixture
def flagged(mb_home, fixtures_dir, monkeypatch, tmp_path):
    monkeypatch.setenv("MB_BACKEND", "stub")
    pid = mb("project", "new", "--title", "Take", "--song", fixtures_dir / "song10s.wav",
             "--lyrics-file", fixtures_dir / "lyrics.txt")["project"]
    assert mb("analyze", "-p", pid)["ok"]
    assert mb("draft", "-p", pid, "--mode", "mood-loop", "--look", "origami")["ok"]
    conn = connect()
    shot = dict(conn.execute("SELECT * FROM shot WHERE project_id = ? AND ord = 1", (pid,)).fetchone())
    clip = tmp_path / "take.mp4"
    clip.write_bytes(b"x")
    aid = "A1"
    conn.execute("INSERT INTO asset_version(id, shot_id, kind, path, source, active, created_at) "
                 "VALUES (?, ?, 'clip', ?, 'stub', 1, '2026-12-02T00:00:00Z')", (aid, shot["id"], str(clip)))
    conn.execute("UPDATE shot SET state = 'clip_ready' WHERE id = ?", (shot["id"],))
    takes.record(conn, aid, shot["id"], {"plate": {}, "frames": [], "flags": ["2 people at 1.8 s; the plate has 0"]})
    conn.close()
    return pid, aid


def test_a_flagged_take_is_not_approved_without_accepting_its_flags(flagged):
    pid, _ = flagged
    out = mb("review", "-p", pid, "--shot", 1, "--kind", "clip", "--decision", "approve")
    assert not out["ok"] and "2 people at 1.8 s" in out["error"]["hint"]


def test_accepting_needs_a_note_and_then_clears_the_gate_problem(flagged):
    pid, aid = flagged
    conn = connect()
    assert takes.open_flags(conn, pid) == ["shot 1 take: 2 people at 1.8 s; the plate has 0"]
    out = mb("review", "-p", pid, "--shot", 1, "--kind", "clip", "--decision", "approve", "--accept-flags")
    assert not out["ok"] and "say why" in out["error"]["message"]
    out = mb("review", "-p", pid, "--shot", 1, "--kind", "clip", "--decision", "approve", "--accept-flags",
             "--note", "the second person is the barista, in the plate's story")
    assert out["ok"], out
    assert takes.open_flags(conn, pid) == []
    assert takes.get(conn, aid)["accepted"] is True


def test_bulk_approval_holds_a_flagged_take(flagged):
    pid, _ = flagged
    out = mb("review", "-p", pid, "--shot", 1, "--kind", "clip", "--decision", "approve", "--all")
    assert out["ok"] and out["data"]["held"] == [1] and out["data"]["approved"] == []


def test_schema_6_gives_every_shot_no_sounds_and_a_take_check_table(flagged):
    pid, _ = flagged
    conn = connect()
    assert {r["sound"] for r in conn.execute("SELECT sound FROM shot WHERE project_id = ?", (pid,))} == {"[]"}
    cols = [r[1] for r in conn.execute("PRAGMA table_info(take_check)")]
    assert cols == ["asset_id", "shot_id", "checked_at", "facts", "flags", "accepted"]


def test_a_stylized_world_is_not_judged_on_animals_and_drifts_further():
    plate = {"humans": 0, "faces": 0, "animals": ["Dog"]}  # clay cattle, read as a dog
    seen = frames((1.4, {"humans": 0, "faces": 0, "animals": ["Cat"], "distance": 0.81}))
    assert takes.flags_for(plate, seen, stylized=True) == []
    assert takes.flags_for(plate, [(1.4, {**seen[0][1], "distance": 0.9})], stylized=True)[0].startswith(
        "the picture drifts")
