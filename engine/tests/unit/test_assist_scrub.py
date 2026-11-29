"""Recognisable local paths are filtered out of what is given to a model or a crew bundle (post-merge review, issue 1).
scrub() removed only the exact project folder, song path and home folder; any other local path in a note, the lyrics
or a crew document went through. These tests pin what is removed and, as much, what is kept. The filter is not a
guarantee: a bare file name or a relative folder with no file name reads like ordinary words and is left as written
(see assist.LIMITS and the tests below that keep them)."""

import json
from pathlib import Path

import pytest
from briefing_helpers import allow, folder, mb, new_project

from motionboard.briefing import assist
from motionboard.briefing.assist import REMOVED, scrub, scrub_obj

PROJECT = {"folder": "/Users/nj/Motionboard/projects/almost-yours", "song_path": "/Users/nj/Music/Almost Yours.wav"}
HOME = str(Path.home())


@pytest.mark.parametrize("text, leaked", [
    ("render it from /Volumes/Archive/NAVAAN/stems/vocal.wav tonight", "/Volumes/Archive"),
    ("scratch copy in /tmp/mb-scratch/take3.mov", "/tmp/mb-scratch"),
    ("see /private/var/folders/x/T/cover.png", "/private/var"),
    ("the old cut is at /opt/media/cuts/v2.mp4.", "/opt/media"),
    ("it lives in /Users/someone/My Music/Old Takes/take 1.wav", "take 1.wav"),
    ("open file:///Users/nj/Desktop/board.pdf please", "file://"),
    ("open file:/Volumes/x/y.png", "file:/"),
    ("FILE:///tmp/a.txt", "FILE:"),
    ("my notes: ~/Documents/lyrics/draft.txt", "~/Documents"),
    ("or ~nj/notes.md", "~nj/notes.md"),
    ("the plate is ./plates/shot-01.png", "./plates"),
    ("one level up: ../exports/final.mp4", "../exports"),
    ("plates/inbox/shot-03.png was rejected", "plates/inbox"),
    ("audio/segment.wav", "audio/segment.wav"),
    (r"on the PC it was C:\Users\nj\Music\song.wav", r"C:\Users"),
    ("on the PC it was C:/Users/nj/Music/song.wav", "C:/Users"),
    (r"share \\studio-nas\music\take.wav", r"\\studio-nas"),
    ("preview at http://localhost:4317/p/01ABC?session=secret-token", "localhost"),
    ("preview at http://127.0.0.1:4399/api/media?path=x", "127.0.0.1"),
    ("http://[::1]:3000/x", "[::1]"),
    ("http://studio.local/board", "studio.local"),
    ("open localhost:4317/p/x?session=t", "session=t"),
    ("or 127.0.0.1:4399/api/media", "127.0.0.1"),
    ("the board is at studio.local/board", "studio.local"),
    ("Board: studio.local/board.", "studio.local"),
    ("the Studio runs on my-mac.local:4317/p/01ABC?session=t", "my-mac.local"),
    ("files on nas.studio.local/share/stems", "nas.studio"),
    ("just ping macbook-pro.local", "macbook-pro.local"),
    ("STUDIO.LOCAL/board", "STUDIO.LOCAL"),
    ("or [::1]:3000/x", "[::1]"),
    ("just /tmp", "/tmp"),
    ("under /Volumes", "/Volumes"),
])
def test_local_paths_are_removed(text, leaked):
    out = scrub(text, PROJECT)
    assert leaked not in out, out
    assert REMOVED in out


# Every host the disclosure names, one at a time, with and without http://, so no host passes on another's assertion.
@pytest.mark.parametrize("text, host", [
    ("preview at http://localhost:4317/p/1", "localhost"),
    ("preview at localhost:4317/p/1", "localhost"),
    ("just localhost", "localhost"),
    ("preview at http://127.0.0.1:4399/x", "127.0.0.1"),
    ("preview at 127.0.0.1:4399/x", "127.0.0.1"),
    ("preview at http://127.1.2.3:8000/y", "127.1.2.3"),
    ("preview at 127.1.2.3:8000/y", "127.1.2.3"),
    ("served on http://0.0.0.0:8080/z", "0.0.0.0"),
    ("served on 0.0.0.0:8080/z", "0.0.0.0"),
    ("bound to 0.0.0.0", "0.0.0.0"),
    ("served on http://[::1]:3000/x", "[::1]"),
    ("served on [::1]:3000/x", "[::1]"),
    ("the board at http://studio.local/board", "studio.local"),
    ("the board at studio.local/board", "studio.local"),
    ("the Studio on my-mac.local:4317/p/1", "my-mac.local"),
    ("just ping macbook-pro.local", "macbook-pro.local"),
])
def test_each_local_host_is_removed_on_its_own(text, host):
    out = scrub(text, PROJECT)
    assert host not in out, out
    assert REMOVED in out


def test_the_exact_project_paths_are_still_removed_and_a_link_carrying_one_goes_with_it():
    text = (f"folder {PROJECT['folder']}/plates, song {PROJECT['song_path']}, home {HOME}/x "
            "and https://example.com/view?path=%2FUsers%2Fnj%2FMotionboard%2Fprojects%2Falmost-yours")
    out = scrub(text, PROJECT)
    for p in (PROJECT["folder"], "Almost Yours.wav", HOME, "%2FUsers"):
        assert p not in out, out


@pytest.mark.parametrize("text", [
    "https://navaan.online/songs/almost-yours?t=42#chorus",
    "http://example.com/a/b/c.png",
    "see www.youtube.com/watch?v=abc123 for the mood",
    "navaan.online/almost-yours/cover.jpg",
    "s3://bucket/key/file.wav",
    "I fall / you rise / we almost touch",
    "and/or, 24/7, AC/DC, w/ love, 1/2 a heart",
    "on 11/28/2026 at 9:16 and 16:9",
    "/ chorus /",
    "she types /shrug and laughs",
    "a 50/50 chance, the A/B test, km/h",
    "track 3 of 12, side A",
    "",
    "Ünïcödé lyric, no path at all; ¿qué?",
    "a local band at the local bar, locally loved",
    "the .local file name stays a word",
    "studio.local.example.com/board is a remote host",
    "https://local.example.com/x and localization",
])
def test_ordinary_text_and_remote_links_are_kept(text):
    assert scrub(text, PROJECT) == text


def test_punctuation_after_a_path_stays_with_the_sentence():
    assert scrub("It is in /tmp/x/y.wav, and (/Volumes/a/b).", PROJECT) == \
        f"It is in {REMOVED}, and ({REMOVED})."


def test_links_and_paths_in_one_text():
    out = scrub("ref https://example.com/img/one.png and /Volumes/Ref/one.png and https://x.io/a", PROJECT)
    assert out == f"ref https://example.com/img/one.png and {REMOVED} and https://x.io/a"


def test_scrub_obj_walks_values_and_keys_without_touching_structure():
    nested = {"notes": ["see /tmp/a/b.wav", {"deep": "file:///x/y.png", "n": 3, "ok": True, "none": None}],
              "/Volumes/key/name.txt": "value", "é path": "/Users/é/Musique/chanson.wav"}
    out = scrub_obj(nested, PROJECT)
    assert out["notes"][1]["n"] == 3 and out["notes"][1]["ok"] is True and out["notes"][1]["none"] is None
    assert "/tmp" not in json.dumps(out) and "file:" not in json.dumps(out) and "/Volumes" not in json.dumps(out)
    assert out["é path"] == REMOVED, "a non-ASCII path is found: the old JSON-text replace missed it"


def test_scrub_obj_finds_a_non_ascii_project_folder():
    project = {"folder": "/Users/nj/Motionboard/projects/café-noir"}
    out = scrub_obj({"lyrics": "files in /Users/nj/Motionboard/projects/café-noir/plates"}, project)
    assert "café-noir" not in out["lyrics"]


# --- every payload, end to end -------------------------------------------------------------------------------

PLANTED = ("/Volumes/Archive/stems/vocal.wav", "/tmp/mb-scratch/take3.mov", "file:///Users/nj/board.pdf",
           "~/Documents/lyrics/draft.txt", "plates/inbox/shot-03.png", "http://localhost:4317/p/x?session=t")


@pytest.fixture
def leaky(mb_home, monkeypatch):
    """A project whose idea, lyrics, reference note and crew document all mention local paths."""
    monkeypatch.setenv("MB_BACKEND", "stub")
    lyrics = Path(mb_home) / "lyrics.txt"
    lyrics.write_text("I kept it in /Volumes/Archive/stems/vocal.wav\nand https://navaan.online/almost-yours\n"
                      "I fall / you rise\n")
    pid = new_project(lyrics=lyrics, idea="see /tmp/mb-scratch/take3.mov and file:///Users/nj/board.pdf")
    assert mb("analyze", "-p", pid)["ok"]
    assert mb("brief", "start", "-p", pid)["ok"]
    assert mb("brief", "ref", "add", "-p", pid, "--note",
              "mood board at ~/Documents/lyrics/draft.txt, plates/inbox/shot-03.png, "
              "http://localhost:4317/p/x?session=t and https://example.com/mood/one.jpg")["ok"]
    assert mb("brief", "set", "-p", pid, "--section", "intention", "--text",
              "what was almost said (first draft in /Volumes/Archive/stems/vocal.wav)")["ok"]
    assert mb("brief", "set", "-p", pid, "--section", "audience", "--text", "a held breath", "--aspect",
              "experience")["ok"]
    (folder(pid) / "story.md").write_text("Story. Shots were at /tmp/mb-scratch/take3.mov and ./plates/x.png.\n")
    allow(pid)
    return pid


def clean(text: str):
    for p in PLANTED:
        assert p not in text, p
    assert "/Volumes" not in text and "/tmp/" not in text and "file:" not in text and "localhost" not in text


def test_every_prompt_kind_is_clean_and_keeps_creative_text(leaky):
    pid = leaky
    mb("brief", "turn", "-p", pid, "--text", "it is in /Volumes/Archive/stems/vocal.wav, I fall / you rise")
    prompts = [mb("brief", "prompt", "-p", pid, "--kind", "discover")["data"]["prompt"],
               mb("brief", "prompt", "-p", pid, "--kind", "concepts", "--force")["data"]["prompt"],
               mb("brief", "prompt", "-p", pid, "--kind", "challenge")["data"]["prompt"],
               mb("concepts", "prompt", "-p", pid)["data"]["prompt"]]
    for text in prompts:
        clean(text)
        assert "I fall / you rise" in text and "https://navaan.online/almost-yours" in text
    assert "https://example.com/mood/one.jpg" in prompts[0] and "what was almost said" in prompts[0]


def test_crew_bundles_and_the_brief_context_are_clean(leaky):
    pid = leaky
    for role in assist.ROLES:
        out = mb("assist", "context", "-p", pid, "--for", role)
        assert out["ok"], out
        text = json.dumps(out["data"]["material"], ensure_ascii=False)
        clean(text)
        assert out["data"]["material"]["documents"]["story.md"].startswith("Story. Shots were at")
        assert "I fall / you rise" in out["data"]["material"]["lyrics"]
    ctx = mb("brief", "context", "-p", pid)
    clean(json.dumps(ctx["data"], ensure_ascii=False))
