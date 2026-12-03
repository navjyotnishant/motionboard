"""Product ads (MOT-185): user looks, the product-ad mode and its end-card pack."""

import json

import pytest
from typer.testing import CliRunner

from motionboard.cli import app
from motionboard.finish import overlay as packs

runner = CliRunner()


def mb(*args):
    return json.loads(runner.invoke(app, [*map(str, args), "--json"]).stdout)


LOOK = """kind: look
slug: kitchen-daylight
name: Kitchen Daylight
summary: Bright everyday kitchen light.
realistic: true
world: "a bright home kitchen in the morning"
style_line: "photorealistic commercial film still, soft window light"
no_figure_line: "only objects and the kitchen, no people"
negative: "readable text, logos"
"""


def test_a_user_look_is_added_listed_and_usable(mb_home, tmp_path):
    f = tmp_path / "look.yaml"
    f.write_text(LOOK)
    out = mb("look", "add", "--file", f)
    assert out["ok"], out
    assert out["data"] == {"look": "kitchen-daylight", "name": "Kitchen Daylight", "realistic": True}
    looks = {lk["slug"]: lk["source"] for lk in mb("modes")["data"]["looks"]}
    assert looks["kitchen-daylight"] == "user"
    again = mb("look", "add", "--file", f)
    assert not again["ok"] and "already exists" in again["error"]["message"]


def test_a_look_file_without_a_style_line_is_refused(mb_home, tmp_path):
    f = tmp_path / "bad.yaml"
    f.write_text("kind: look\nslug: x\nname: X\nworld: w\n")
    assert not mb("look", "add", "--file", f)["ok"]


def test_the_product_ad_mode_and_pack_are_available(mb_home):
    modes = {m["slug"]: m for m in mb("modes")["data"]["modes"]}
    assert modes["product-ad"]["animation"] == "product-ad"
    pack = packs.load_pack("product-ad")
    assert pack["tail_seconds"] == 2.5
    assert {"brand", "tagline", "url", "credit"} <= set(pack["theme_keys"])


@pytest.fixture
def pid(mb_home, fixtures_dir, monkeypatch):
    monkeypatch.setenv("MB_BACKEND", "stub")
    out = mb("project", "new", "--title", "Ad", "--song", fixtures_dir / "song10s.wav",
             "--lyrics-file", fixtures_dir / "lyrics.txt")
    assert mb("analyze", "-p", out["project"])["ok"]
    return out["project"]


def test_a_product_ad_drafts_and_takes_brand_theme_keys(pid):
    out = mb("draft", "-p", pid, "--mode", "product-ad", "--look", "after-dark")
    assert out["ok"], out
    assert out["data"]["animation"] == "product-ad"
    th = mb("theme", "-p", pid, "--set", "brand=Old Root Cellars", "--set", "credit=off")
    assert th["data"]["theme"] == {"brand": "Old Root Cellars", "credit": "off"}


def test_the_preview_cut_needs_a_take_for_every_shot(pid):
    mb("draft", "-p", pid, "--mode", "product-ad", "--look", "after-dark")
    assert mb("approve", "-p", pid, "--stage", "storyboard")["ok"]
    out = mb("cut", "-p", pid)
    assert not out["ok"] and "shots without a take yet" in out["error"]["message"]
