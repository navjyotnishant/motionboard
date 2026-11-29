"""What the consent manifest promises (privacy disclosure review). "Never sent" lists only what the code guarantees:
no prompt or bundle reads audio or another media file. Paths are filtered, not guaranteed, and credentials typed into
text cannot be detected, so both are said apart from "never", in every place the manifest is reported: the engine's
manifest, the command line's status and context reports, and (through the engine) the Studio."""

import re

from briefing_helpers import allow, mb, new_project

from motionboard.briefing import assist
from motionboard.briefing.assist import CAUTION, FILTERED, LIMITS, SCRUB_RULES, disclosure, manifest, scrub

PROJECT = {"folder": "/Users/nj/Motionboard/projects/x", "song_path": "/Users/nj/Music/x.wav"}
MEDIA = ["Song audio, any audio file", "Reference images, plates, clips, any media file"]
# A promise that local paths never reach a model, in any wording: what the code does not guarantee.
PATH_PROMISE = re.compile(r"\b(no|never|not)\b[^.;]{0,80}\bpaths?\b[^.;]{0,40}\b(ever|given|sent|reach)"
                          r"|\bpaths?\b[^.;]{0,40}\bnever\b[^.;]{0,20}\b(sent|given|reach)", re.I)


def test_the_promise_check_catches_the_old_wording():
    for old in ("no audio, image, media file or local file path is ever given to a model",
                "text and numbers only: no audio, no image, no media and no local file path is sent",
                "file paths are never sent"):
        assert PATH_PROMISE.search(old), old


def test_never_sent_lists_only_the_media_the_code_never_reads():
    for kind in ("brief", "quick_start", "context"):
        never = [s["content"] for s in manifest(kind) if s.get("note") == "never"]
        assert never == MEDIA
        claims = " ".join(s["content"] for s in manifest(kind)).lower()
        assert not re.search(r"\b(key|keys|token|tokens|password|path|paths|folder)\b", claims), \
            "no guarantee about keys, tokens or paths in the manifest itself"
    assert disclosure()["never"] == MEDIA, "the disclosure's never is the manifest's never"


def test_the_disclosure_has_four_parts_and_states_its_limits():
    assert disclosure() == {"never": MEDIA, "filtered": FILTERED, "limits": LIMITS, "caution": CAUTION}
    assert "removed from the text wherever they can be recognised" in FILTERED and "are kept" in FILTERED
    for said in ("not a guarantee", "lyrics-v2.txt", "plates/inbox", "may be sent as written"):
        assert said in LIMITS, said
    for said in ("sent as you wrote it", "does not look for passwords, API keys or tokens", "do not put them there"):
        assert said in CAUTION, said
    for text in (FILTERED, LIMITS, CAUTION):
        assert not PATH_PROMISE.search(text), text


# One example per kind of path scrub() removes. The disclosure must name each kind, and scrub() must remove each.
COVERAGE = {
    "known": ("see /Users/nj/Motionboard/projects/x/plates now", "/Users/nj", ("project folder", "home folder")),
    "file_uri": ("open file:///Volumes/A/b.wav now", "file:", ("file: links",)),
    "local_host": ("at http://localhost:4317/p, 127.0.0.1:4399/x, 0.0.0.0:80/y, [::1]:3000/z and studio.local/board",
                   "localhost", ("localhost", "127.x", "0.0.0.0", "[::1]", "*.local")),
    "windows": (r"on C:\Users\nj\song.wav and \\nas\share\take.wav", "nj", ("C:\\...", "\\\\server\\share")),
    "home_relative": ("in ~/Music/a.wav, ./plates/b.png and ../out/c.mp4", "Music", ("~/...", "./...", "../...")),
    "absolute": ("render /Volumes/Archive/stems/vocal.wav and /opt/media/cut.mp4", "/Volumes/Archive",
                 ("absolute Unix paths",)),
    "relative_file": ("plates/inbox/shot-03.png was rejected", "plates/inbox",
                      ("relative paths that end in a file name",)),
}


def test_the_disclosure_names_every_kind_of_path_scrub_removes():
    assert {name for name, _ in SCRUB_RULES} == set(COVERAGE), "a rule without an example, or an example without a rule"
    for name, (text, gone, named) in COVERAGE.items():
        assert gone not in scrub(text, PROJECT), (name, scrub(text, PROJECT))
        for n in named:
            assert n in FILTERED, (name, n)
    for kept in ("lyrics-v2.txt", "take1.wav", "plates/inbox"):  # the stated limit, as LIMITS says
        assert kept in scrub(f"see {kept} now", PROJECT), kept
    assert "sk-live-0123456789abcdef" in scrub("my key is sk-live-0123456789abcdef", PROJECT), \
        "a typed credential is not detected, which is why the caution exists"


# Each host the disclosure names, with an example of it scrub() removes. Every named host has its own example, and
# every example is checked on its own.
HOSTS = {
    "localhost": (("http://localhost:4317/p", "localhost"), ("localhost:4317/p", "localhost")),
    "127.x": (("http://127.0.0.1:4399/x", "127.0.0.1"), ("127.1.2.3:8000/y", "127.1.2.3")),
    "0.0.0.0": (("http://0.0.0.0:8080/z", "0.0.0.0"), ("0.0.0.0:8080/z", "0.0.0.0")),
    "[::1]": (("http://[::1]:3000/x", "[::1]"), ("[::1]:3000/x", "[::1]")),
    "*.local": (("http://studio.local/board", "studio.local"), ("studio.local/board", "studio.local")),
}


def test_every_host_the_disclosure_names_is_removed_on_its_own():
    named = re.search(r"\(([^)]*)\), with or without http://", FILTERED).group(1).split(", ")
    assert named == list(HOSTS), "the disclosure's hosts and the tested hosts are the same list"
    for host, examples in HOSTS.items():
        for text, literal in examples:
            out = scrub(f"see {text} now", PROJECT)
            assert literal not in out and assist.REMOVED in out, (host, text, out)


def _reported(out) -> str:
    return " ".join(out.get("verified", []) + out.get("not_verified", []))


def test_cli_status_makes_no_false_promise_about_paths_and_reports_the_disclosure(mb_home):
    pid = new_project()
    for out in (mb("assist", "-p", pid, "--status"), mb("assist", "-p", pid, "--allow", "--note", "yes")):
        assert out["ok"], out
        assert out["data"]["disclosure"] == disclosure()
        assert not PATH_PROMISE.search(_reported(out)), _reported(out)
        assert assist.disclosure_line() in _reported(out)


def test_cli_context_reports_the_same_disclosure(mb_home):
    pid = new_project()
    refused = mb("assist", "context", "-p", pid, "--for", "director")
    assert not refused["ok"] and refused["data"]["disclosure"] == disclosure()
    allow(pid)
    for role in ("director", "writer"):
        out = mb("assist", "context", "-p", pid, "--for", role)
        assert out["ok"], out
        assert out["data"]["disclosure"] == disclosure()
        assert [s["content"] for s in out["data"]["sends"] if s.get("note") == "never"] == MEDIA
        assert not PATH_PROMISE.search(_reported(out)), _reported(out)
        assert assist.disclosure_line() in _reported(out)


def test_every_place_that_reports_the_manifest_reports_the_disclosure(mb_home):
    pid = new_project()
    refused = mb("brief", "prompt", "-p", pid, "--kind", "discover")
    assert not refused["ok"] and refused["data"]["disclosure"] == disclosure()
    allow(pid)
    mb("brief", "start", "-p", pid)
    for out in (mb("concepts", "prompt", "-p", pid), mb("assist", "check", "-p", pid)):
        assert out["ok"], out
        assert out["data"]["disclosure"] == disclosure() and out["data"]["sends"]
    assert assist.sends("quick_start")["disclosure"] == disclosure()


def test_the_one_line_form_says_the_same_as_the_disclosure():
    line = assist.disclosure_line().lower()
    for m in MEDIA:
        assert m.lower() in line
    for said in ("not guaranteed", "bare file name", "relative folder with no file name", "not detected"):
        assert said in line, said
    assert not PATH_PROMISE.search(line)


def test_the_docs_and_the_crew_consent_step_say_the_same_as_the_engine():
    repo = __import__("pathlib").Path(__file__).resolve().parents[3]
    guide = (repo / "docs" / "creative-brief.md").read_text()
    readme = (repo / "README.md").read_text()
    step = (repo / "skills" / "_shared" / "consent.md").read_text()
    for text, name in ((guide, "creative-brief.md"), (readme, "README.md"), (step, "consent.md")):
        assert not PATH_PROMISE.search(text), name
        assert re.search(r"passwords.{0,40}keys", text, re.I), f"{name} tells the creator to keep credentials out"
    for kind in ("`file:` links", "`localhost`", "`127.x`", "`0.0.0.0`", "`[::1]`", "`*.local`", "`C:\\...`",
                 "`\\\\server\\share`", "`~/...`", "`./...`", "`../...`", "absolute Unix paths",
                 "relative paths that end in a file name", "`lyrics-v2.txt`", "`plates/inbox`", "not a guarantee"):
        assert kind in guide, kind
    assert "audio, images, video or any other media file" in guide and "never gives (audio, images, video" in step
