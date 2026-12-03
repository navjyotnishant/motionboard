"""Visual review consent: a separate yes before the crew may look at plates and take frames."""

import json

import pytest
from typer.testing import CliRunner

from motionboard.cli import app

runner = CliRunner()


def mb(*args):
    return json.loads(runner.invoke(app, [*map(str, args), "--json"]).stdout)


@pytest.fixture
def pid(mb_home, fixtures_dir, monkeypatch):
    monkeypatch.setenv("MB_BACKEND", "stub")
    p = mb("project", "new", "--title", "Look", "--song", fixtures_dir / "song10s.wav",
           "--lyrics-file", fixtures_dir / "lyrics.txt")["project"]
    assert mb("analyze", "-p", p)["ok"]
    assert mb("draft", "-p", p, "--mode", "mood-loop", "--look", "origami")["ok"]
    return p


def test_visual_review_needs_assistance_first(pid):
    out = mb("assist", "-p", pid, "--allow-visual", "--note", "yes, look at the frames")
    assert not out["ok"] and "not allowed" in out["error"]["message"]


def test_text_consent_alone_does_not_allow_frames(pid):
    assert mb("assist", "-p", pid, "--allow", "--note", "yes")["ok"]
    assert mb("assist", "check", "-p", pid)["ok"]
    out = mb("assist", "check", "-p", pid, "--visual")
    assert not out["ok"] and out["error"]["code"] == "CONSENT_REQUIRED"
    assert not mb("assist", "frames", "-p", pid, "--shot", 1, "--kind", "plate")["ok"]


def test_allowing_and_revoking_visual_review(pid):
    mb("assist", "-p", pid, "--allow", "--note", "yes")
    out = mb("assist", "-p", pid, "--allow-visual", "--note", "Let Claude view frames")
    assert out["ok"] and out["data"]["visual"] is True and out["data"]["visual_note"] == "Let Claude view frames"
    assert mb("assist", "check", "-p", pid, "--visual")["ok"]
    frames = mb("assist", "frames", "-p", pid, "--shot", 1, "--kind", "plate")
    assert frames["ok"] and frames["data"]["images"] == []  # no plate yet, nothing to look at
    assert mb("assist", "-p", pid, "--revoke-visual", "--note", "stop looking")["data"]["visual"] is False
    assert not mb("assist", "check", "-p", pid, "--visual")["ok"]


def test_declining_assistance_also_ends_visual_review(pid):
    mb("assist", "-p", pid, "--allow", "--note", "yes")
    mb("assist", "-p", pid, "--allow-visual", "--note", "yes, frames too")
    assert mb("assist", "-p", pid, "--decline", "--note", "no AI")["data"]["visual"] is False


def test_a_chat_change_needs_the_creators_words(pid):
    mb("assist", "-p", pid, "--allow", "--note", "yes")
    assert not mb("assist", "-p", pid, "--allow-visual")["ok"]
