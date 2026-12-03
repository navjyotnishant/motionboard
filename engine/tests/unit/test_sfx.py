"""Sound effects in the finish (MOT-184): synthesis, cue placement and the mix in the ffmpeg graph."""

import json
import subprocess
from pathlib import Path

import numpy as np
import pytest

from motionboard.finish import assemble, sfx
from motionboard.storyboard.draft import SOUND_KINDS


@pytest.mark.parametrize("kind", SOUND_KINDS)
def test_every_kind_synthesises_a_short_unclipped_sound(kind):
    x = sfx.synth(kind)
    assert 0.1 < len(x) / sfx.SR < 3.0
    assert 0.5 < float(np.max(np.abs(x))) <= 0.91


def test_cues_sit_at_shot_start_plus_offset_and_skip_cues_past_their_shot(tmp_path):
    shots = [{"ord": 1, "start": 0.0, "end": 3.0, "sound": "[]"},
             {"ord": 2, "start": 3.0, "end": 5.0,
              "sound": json.dumps([{"kind": "splash", "at": 0.5, "gain_db": -3}, {"kind": "clink", "at": 9}])}]
    out = sfx.cues(shots, tmp_path)
    assert [(p.name, at, g) for p, at, g in out] == [("splash.wav", 3.5, -3.0)]
    assert out[0][0].exists()


def test_the_graph_mixes_each_sound_after_the_overlay_input(tmp_path):
    shots = [{"start": 0.0, "end": 2.0}, {"start": 2.0, "end": 4.0}]
    clips = [tmp_path / "a.mp4", tmp_path / "b.mp4"]
    plan = assemble.build(shots, clips, tmp_path / "song.wav", tmp_path / "o.mp4", "9:16",
                          overlay=tmp_path / "ov.mp4", sounds=[(tmp_path / "s.wav", 3.5, -6.0)])
    graph = plan.cmd[plan.cmd.index("-filter_complex") + 1]
    assert "[4:a]aresample=48000,adelay=3500:all=1,volume=-6.0dB[fx0]" in graph  # clips 0,1 song 2 overlay 3
    assert "[music][fx0]amix=inputs=2:duration=first:normalize=0" in graph


def test_a_real_mix_renders(tmp_path, fixtures_dir):
    clip = tmp_path / "c.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=blue:s=320x568:d=2:r=24",
                    "-pix_fmt", "yuv420p", str(clip)], check=True)
    song = fixtures_dir / "song10s.wav"
    wav = sfx.render("splash", tmp_path / "splash.wav")
    out = tmp_path / "out.mp4"
    plan = assemble.build([{"start": 0.0, "end": 2.0}], [clip], song, out, "9:16", tail=0.5,
                          sounds=[(wav, 1.0, -6.0)])
    res = subprocess.run(plan.cmd, capture_output=True, text=True)
    assert res.returncode == 0, res.stderr
    assert Path(out).stat().st_size > 0
