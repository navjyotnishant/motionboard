"""mb project set --look: the project's realistic or stylized look, and the synthetic-people label that follows."""

import json

import pytest
from typer.testing import CliRunner

from motionboard.cli import app
from motionboard.db.connection import connect

runner = CliRunner()


def mb(*args):
    return json.loads(runner.invoke(app, [*map(str, args), "--json"]).stdout)


def label(pid):
    conn = connect()
    try:
        return conn.execute("SELECT look, synthetic_people FROM project WHERE id = ?", (pid,)).fetchone()
    finally:
        conn.close()


@pytest.fixture
def pid(mb_home, fixtures_dir, monkeypatch):
    monkeypatch.setenv("MB_BACKEND", "stub")
    out = mb("project", "new", "--title", "Look", "--song", fixtures_dir / "song10s.wav",
             "--lyrics-file", fixtures_dir / "lyrics.txt", "--look", "realistic")
    assert mb("analyze", "-p", out["project"])["ok"]
    return out["project"]


def test_a_realistic_project_drafted_as_origami_is_still_labelled_until_its_look_is_set(pid):
    assert mb("draft", "-p", pid, "--mode", "two-lovers", "--look", "origami")["ok"]
    assert tuple(label(pid)) == ("realistic", 1)
    out = mb("project", "set", "-p", pid, "--look", "stylized")
    assert out["ok"], out
    assert out["data"] == {"look": "stylized", "previous": "realistic", "visual_look": "origami",
                           "synthetic_people": False}
    assert tuple(label(pid)) == ("stylized", 0)


def test_back_to_realistic_labels_it_again(pid):
    mb("draft", "-p", pid, "--mode", "two-lovers", "--look", "origami")
    mb("project", "set", "-p", pid, "--look", "stylized")
    assert mb("project", "set", "-p", pid, "--look", "realistic")["data"]["synthetic_people"] is True
    assert tuple(label(pid)) == ("realistic", 1)


def test_a_realistic_visual_look_keeps_the_label_whatever_the_project_says(pid):
    mb("draft", "-p", pid, "--mode", "two-lovers", "--look", "after-dark")
    assert mb("project", "set", "-p", pid, "--look", "stylized")["data"]["synthetic_people"] is True


def test_before_a_board_nothing_is_labelled_and_the_report_says_so(pid):
    out = mb("project", "set", "-p", pid, "--look", "stylized")
    assert out["ok"] and out["data"]["synthetic_people"] is False
    assert any("no storyboard yet" in x for x in out["not_verified"])


def test_an_unknown_look_is_refused(pid):
    out = mb("project", "set", "-p", pid, "--look", "origami")
    assert not out["ok"] and out["error"]["code"] == "INVALID_INPUT"
    assert tuple(label(pid)) == ("realistic", 0)
