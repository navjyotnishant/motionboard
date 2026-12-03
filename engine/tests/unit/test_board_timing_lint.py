"""Board-timed shots and the director lint (MOT-183), and shot sound fields (MOT-184)."""

import json

import pytest
from typer.testing import CliRunner

from motionboard import checks
from motionboard.cli import app
from motionboard.report import MbError
from motionboard.storyboard import draft, timing

runner = CliRunner()


def mb(*args):
    return json.loads(runner.invoke(app, [*map(str, args), "--json"]).stdout)


BEATS = [round(0.5 * i, 3) for i in range(1, 44)]  # 120 bpm over 22 s


def test_lengths_fill_the_segment_and_cuts_land_on_beats():
    slots = timing.from_durations(22.0, BEATS, [3, 3, 1.2, 1.4, 1.6, 4, 7.8])
    assert len(slots) == 7 and slots[0].start == 0 and slots[-1].end == 22.0
    for a in slots[:-1]:
        assert a.end in BEATS
    assert all(s.dur >= 0.8 for s in slots)


def test_lengths_are_scaled_when_they_do_not_add_up():
    slots = timing.from_durations(10.0, [], [1, 1, 2])
    assert [round(s.dur, 2) for s in slots] == [2.5, 2.5, 5.0]


def test_too_many_shots_for_the_segment_is_an_error():
    with pytest.raises(ValueError):
        timing.from_durations(3.0, [], [1] * 5)


def test_a_chain_of_changes_in_one_shot_is_flagged_and_one_change_is_not():
    shots = [{"ord": 1, "action": "The picker plucks the grape and it flies off and lands in the glass"},
             {"ord": 2, "action": "The grape flies through the air"}]
    out = checks.action_lint(shots, realistic=False)
    assert len(out) == 1 and out[0].startswith("shot 1 asks one shot for a chain of changes")


def test_time_lapse_from_the_bible_with_slow_motion_in_the_action_is_flagged():
    shot = {"ord": 5, "action": "The grape soars in slow motion", "camera": "tracking",
            "motion_prompt": "leaves and light shift like a time-lapse"}
    assert "mixes time-lapse and slow motion" in checks.action_lint([shot], False)[0]


def test_real_people_need_a_hand_written_motion_prompt():
    shot = {"ord": 2, "action": "He sips", "has_figure": True, "motion_authored": False}
    assert "write one by hand" in checks.action_lint([shot], True)[0]
    assert checks.action_lint([{**shot, "motion_authored": True}], True) == []
    assert checks.action_lint([shot], False) == []


def test_sound_text_and_json_parse_and_unknown_sounds_are_refused():
    assert draft.parse_sound("splash@1.2, clink@2") == [
        {"kind": "splash", "at": 1.2, "gain_db": -6.0}, {"kind": "clink", "at": 2.0, "gain_db": -6.0}]
    assert draft.parse_sound('[{"kind": "pour", "at": 0.5, "gain_db": -3}]')[0]["gain_db"] == -3.0
    with pytest.raises(MbError):
        draft.parse_sound("explosion@1")


@pytest.fixture
def pid(mb_home, fixtures_dir, monkeypatch):
    monkeypatch.setenv("MB_BACKEND", "stub")
    out = mb("project", "new", "--title", "Ad", "--song", fixtures_dir / "song10s.wav",
             "--lyrics-file", fixtures_dir / "lyrics.txt")
    assert mb("analyze", "-p", out["project"])["ok"]
    return out["project"]


def test_a_shots_file_with_lengths_sets_the_cuts(pid, tmp_path):
    f = tmp_path / "shots.json"
    f.write_text(json.dumps({"shots": [
        {"visual": "a hand near a grape", "action": "the hand closes on the grape", "seconds": 1.5},
        {"visual": "the stem", "action": "the stem snaps", "seconds": 1.0, "sound": "pop@0.3"},
        {"visual": "the grape in the air", "action": "the grape flies", "seconds": 2.0},
        {"visual": "a glass", "action": "the wine splashes up", "seconds": 3.0, "sound": "splash@0.2"},
    ]}))
    out = mb("draft", "-p", pid, "--mode", "mood-loop", "--look", "origami", "--shots-file", f, "--replace")
    assert out["ok"], out
    assert out["data"]["shots"] == 4
    assert any("shot lengths from the shots file" in v for v in out["verified"])


def test_shot_set_sound_does_not_mark_the_shot_for_redo(pid):
    mb("draft", "-p", pid, "--mode", "mood-loop", "--look", "origami")
    out = mb("shot", "set", "-p", pid, "--shot", 1, "--field", "sound", "--value", "chime@0.5")
    assert out["ok"], out
    assert out["data"]["shot"]["state"] == "draft"
