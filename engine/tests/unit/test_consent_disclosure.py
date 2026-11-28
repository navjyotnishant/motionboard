"""What the consent manifest promises (privacy disclosure review). "Never sent" lists only what the code guarantees:
no prompt or bundle reads audio or another media file. Paths are filtered, not guaranteed, and credentials typed into
text cannot be detected, so both are said apart from "never", in every place the manifest is reported."""

import re

from briefing_helpers import allow, mb, new_project

from motionboard.briefing import assist
from motionboard.briefing.assist import CAUTION, FILTERED, disclosure, manifest, scrub

PROJECT = {"folder": "/Users/nj/Motionboard/projects/x", "song_path": "/Users/nj/Music/x.wav"}


def test_never_sent_lists_only_the_media_the_code_never_reads():
    for kind in ("brief", "quick_start", "context"):
        never = [s["content"] for s in manifest(kind) if s.get("note") == "never"]
        assert never == ["Song audio, any audio file", "Reference images, plates, clips, any media file"]
        claims = " ".join(s["content"] for s in manifest(kind)).lower()
        assert not re.search(r"\b(key|keys|token|tokens|password|path|paths|folder)\b", claims), \
            "no guarantee about keys, tokens or paths in the manifest itself"


def test_the_filtered_and_caution_texts_say_what_scrubbing_does_and_does_not_do():
    assert disclosure() == {"filtered": FILTERED, "caution": CAUTION}
    for said in ("removed", "recognised", "*.local", "relative paths that end in a file name", "lyrics-v2.txt",
                 "plates/inbox", "may be sent as written"):
        assert said in FILTERED, said
    for said in ("sent as you wrote it", "does not look for passwords, API keys or tokens", "do not put them there"):
        assert said in CAUTION, said
    assert "never" not in FILTERED.lower()


def test_the_disclosure_matches_what_scrub_actually_does():
    removed = ["/Volumes/A/b.wav", "~/x/y.txt", "file:///tmp/z", "http://localhost:4317/p", "studio.local/board",
               "plates/shot-01.png"]
    for p in removed:
        assert p not in scrub(f"see {p} now", PROJECT), p
    for kept in ("lyrics-v2.txt", "take1.wav", "plates/inbox"):  # the stated limit
        assert kept in scrub(f"see {kept} now", PROJECT), kept
    assert "sk-live-0123456789abcdef" in scrub("my key is sk-live-0123456789abcdef", PROJECT), \
        "a typed credential is not detected, which is why the caution exists"


def test_every_place_that_reports_the_manifest_reports_the_disclosure(mb_home):
    pid = new_project()
    refused = mb("brief", "prompt", "-p", pid, "--kind", "discover")
    assert not refused["ok"] and refused["data"]["disclosure"] == disclosure()
    status = mb("assist", "-p", pid, "--status")
    assert status["data"]["disclosure"] == disclosure()
    allow(pid)
    mb("brief", "start", "-p", pid)
    for out in (mb("concepts", "prompt", "-p", pid), mb("assist", "context", "-p", pid, "--for", "director")):
        assert out["ok"], out
        assert out["data"]["disclosure"] == disclosure() and out["data"]["sends"]
    assert assist.sends("quick_start")["disclosure"] is not None
