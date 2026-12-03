"""mb music: request building, install checks, the render guard and saving takes (no real server)."""

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from motionboard.cli import app
from motionboard.music import acestep


def _fake_install(tmp_path, monkeypatch, weights=True):
    d = tmp_path / "ACE-Step-1.5"
    (d / ".venv").mkdir(parents=True)
    (d / "start_api_server_macos.sh").write_text("#!/bin/bash\n")
    if weights:
        (d / "checkpoints" / "acestep-v15-turbo").mkdir(parents=True)
    monkeypatch.setenv("MB_ACESTEP_DIR", str(d))
    return d


def test_request_body_instrumental_defaults():
    b = acestep.Request(prompt=" warm lo-fi jazz ", seconds=22, bpm=84, key="D Major").body()
    assert b["prompt"] == "warm lo-fi jazz"
    assert b["lyrics"] == "[Instrumental]"
    assert b["audio_duration"] == 22.0 and b["bpm"] == 84 and b["key_scale"] == "D Major"
    assert b["batch_size"] == 1 and b["thinking"] is True
    assert "seed" not in b


def test_request_body_lyrics_and_seed():
    b = acestep.Request(prompt="pop", lyrics="[Chorus]\nhello", seed=7, takes=3).body()
    assert b["lyrics"] == "[Chorus]\nhello"
    assert b["seed"] == 7 and b["use_random_seed"] is False and b["batch_size"] == 3


BAD = [{"prompt": ""}, {"prompt": "x", "seconds": 5}, {"prompt": "x", "takes": 9}, {"prompt": "x", "bpm": 500}]


@pytest.mark.parametrize("kw", BAD)
def test_request_body_rejects_bad_input(kw):
    with pytest.raises(ValueError):
        acestep.Request(**kw).body()


def test_music_refuses_when_not_installed(mb_home, tmp_path, monkeypatch):
    monkeypatch.setenv("MB_ACESTEP_DIR", str(tmp_path / "nowhere"))
    res = CliRunner().invoke(app, ["music", "--prompt", "folk", "--json"])
    out = json.loads(res.stdout)
    assert res.exit_code == 1 and out["error"]["code"] == "MISSING_TOOL"
    assert "git clone" in out["error"]["hint"]


def test_music_refuses_during_a_render(mb_home, tmp_path, monkeypatch):
    _fake_install(tmp_path, monkeypatch)
    from motionboard.jobs import queue, worker
    monkeypatch.setattr(worker, "running_pid", lambda: 4242)
    monkeypatch.setattr(queue, "jobs", lambda conn, pid=None: [{"id": "j1"}])
    res = CliRunner().invoke(app, ["music", "--prompt", "folk", "--json"])
    assert json.loads(res.stdout)["error"]["code"] == "BUSY"


def test_music_saves_takes_and_stops_the_server_it_started(mb_home, tmp_path, monkeypatch):
    _fake_install(tmp_path, monkeypatch)
    state = {"up": False, "stopped": False}
    monkeypatch.setattr(acestep, "server_up", lambda: state["up"])
    monkeypatch.setattr(acestep, "start_server", lambda: state.update(up=True) or 1)
    monkeypatch.setattr(acestep, "stop_server", lambda: state.update(stopped=True) or True)
    calls = []

    def fake_post(path, data, timeout=600.0):
        calls.append((path, data))
        if path == "/release_task":
            return {"data": {"task_id": "t1"}}
        result = [{"file": "/v1/audio?path=a.wav", "metas": {"bpm": 96}}, {"file": "/v1/audio?path=b.wav", "metas": {}}]
        return {"data": [{"task_id": "t1", "status": 1, "result": json.dumps(result)}]}

    monkeypatch.setattr(acestep, "_post", fake_post)
    monkeypatch.setattr(acestep.urllib.request, "urlretrieve", lambda url, dst: Path(dst).write_bytes(b"RIFF"))
    monkeypatch.setattr(acestep.time, "sleep", lambda s: None)
    out = tmp_path / "beds" / "folk.wav"
    args = ["music", "--prompt", "folk", "--seconds", "20", "--takes", "2", "--out", str(out), "--json"]
    res = CliRunner().invoke(app, args)
    rep = json.loads(res.stdout)
    assert res.exit_code == 0, rep
    assert [t["path"] for t in rep["data"]["takes"]] == [str(out), str(out.with_name("folk-2.wav"))]
    assert out.exists() and out.with_name("folk-2.wav").exists()
    assert calls[0][1]["audio_duration"] == 20.0 and calls[0][1]["batch_size"] == 2
    assert state["stopped"] is True
    assert any("listened" in n for n in rep["not_verified"])


def test_setup_lists_acestep_as_optional(mb_home, tmp_path, monkeypatch):
    monkeypatch.setenv("MB_ACESTEP_DIR", str(tmp_path / "nowhere"))
    from motionboard.setup import doctor
    rep = doctor.check(probe_hyperframes=False)
    row = next(m for m in rep["models"] if m["key"] == "acestep")
    assert row["optional"] is True and row["status"] == "missing"
    assert not any("acestep" in g for g in rep["gaps"])
