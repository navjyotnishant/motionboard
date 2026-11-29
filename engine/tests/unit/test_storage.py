"""Where project files live, moving them into Google Drive, and releasing a finished project's disk space.

Google Drive is a fake folder here (MB_CLOUD_STORAGE points at the test's own folder). Freeing space needs macOS
and a real Drive, so the step that asks macOS to make files online-only is replaced; the rules around it are real.
"""

import json
from pathlib import Path

import pytest
from briefing_helpers import mb, new_project

from motionboard import config, storage
from motionboard.db.connection import open_db
from motionboard.report import MbError

ACCOUNT = "nj@example.com"


@pytest.fixture
def drive(tmp_path) -> Path:
    """A signed-in Google Drive: <CloudStorage>/GoogleDrive-<account>/My Drive."""
    my = Path(config.cloud_storage()) / f"GoogleDrive-{ACCOUNT}" / "My Drive"
    my.mkdir(parents=True)
    return my


@pytest.fixture
def conn(mb_home):
    c = open_db()
    yield c
    c.close()


def make_film(conn, title="Almost Yours", files=True) -> dict:
    pid = new_project(title)
    p = dict(conn.execute("SELECT * FROM project WHERE id = ?", (pid,)).fetchone())
    folder = Path(p["folder"])
    if files:
        (folder / "plates" / "shot-01-v1.png").write_bytes(b"\x89PNG" + b"x" * 5000)
        (folder / "clips").mkdir(exist_ok=True)
        (folder / "clips" / "shot-01.mp4").write_bytes(b"m" * 20000)
    conn.execute("INSERT INTO delivery (project_id, video_path, cover_path, metadata_path, target_folder, post_time, "
                 "verified) VALUES (?, ?, ?, ?, ?, '', '[]')",
                 (pid, str(folder / "out" / "final.mp4"), str(folder / "out" / "cover.jpg"),
                  str(folder / "out" / "metadata.md"), "/Users/nj/Dropbox/NAVAAN"))
    return p


def approve_final(conn, pid):
    conn.execute("INSERT INTO stage_approval (project_id, stage, approved_at, via) "
                 "VALUES (?, 'final', '2026-11-28', 'chat')", (pid,))


# --- where files live ---------------------------------------------------------------------------------------------

def test_where_tells_my_drive_a_drive_backup_another_cloud_drive_and_this_mac(tmp_path, drive):
    assert storage.where(drive / "Motionboard" / "projects")["kind"] == "my_drive"
    assert storage.where(drive / "Motionboard" / "projects")["account"] == ACCOUNT
    dropbox = Path(config.cloud_storage()) / "Dropbox"
    dropbox.mkdir()
    assert storage.where(dropbox / "NAVAAN")["kind"] == "cloud"
    backed = tmp_path / "home" / "Motionboard"
    (backed / storage.BACKUP_MARKER).mkdir(parents=True)
    assert storage.where(backed / "projects" / "film")["kind"] == "drive_backup"
    assert storage.where(tmp_path / "elsewhere" / "projects")["kind"] == "local"


def test_projects_root_env_wins_over_settings_and_settings_over_the_default(tmp_path, monkeypatch, drive):
    monkeypatch.delenv("MB_PROJECTS", raising=False)
    assert config.projects_root_source() == (Path.home() / "Motionboard" / "projects", "default")
    config.save_setting("projects_root", str(drive / "Motionboard" / "projects"))
    assert config.projects_root_source() == (drive / "Motionboard" / "projects", "settings")
    assert config.projects_root() == drive / "Motionboard" / "projects"
    monkeypatch.setenv("MB_PROJECTS", str(tmp_path / "mine"))
    assert config.projects_root_source() == (tmp_path / "mine", "env")
    assert json.loads(config.config_file().read_text()) == {"projects_root": str(drive / "Motionboard" / "projects")}


def test_a_root_on_a_drive_that_is_not_there_is_never_created_as_a_local_folder(monkeypatch):
    monkeypatch.delenv("MB_PROJECTS", raising=False)
    gone = Path(config.cloud_storage()) / "GoogleDrive-gone@example.com" / "My Drive" / "Motionboard" / "projects"
    config.save_setting("projects_root", str(gone))
    with pytest.raises(MbError) as e:
        config.projects_root()
    assert e.value.code == "STORAGE_OFFLINE"
    assert not gone.parent.parent.exists()


def test_status_suggests_my_drive_only_when_drive_is_set_up(conn, tmp_path):
    s = storage.status(conn)
    assert s["where"]["kind"] == "local" and not s["protected"] and s["suggest"] is None and s["drive"] == []
    my = Path(config.cloud_storage()) / f"GoogleDrive-{ACCOUNT}" / "My Drive"
    my.mkdir(parents=True)
    s = storage.status(conn)
    assert s["suggest"] == {"to": str(my / "Motionboard" / "projects"), "account": ACCOUNT,
                            "why": "your projects are only on this Mac"}


# --- moving into Drive --------------------------------------------------------------------------------------------

def test_move_copies_checks_and_points_every_stored_path_at_the_copy(conn, drive, monkeypatch):
    film = make_film(conn)
    gone = make_film(conn, "Gone Film", files=False)
    old_gone = Path(gone["folder"])
    for f in sorted(old_gone.rglob("*"), reverse=True):  # its folder was removed outside Motionboard
        f.unlink() if f.is_file() else f.rmdir()
    old_gone.rmdir()
    dest = drive / "Motionboard" / "projects"

    plan = mb("storage", "move", "--to", dest)
    assert plan["ok"] and plan["data"]["confirmed"] is False
    assert [p["action"] for p in plan["data"]["projects"]] == ["copy", "relink"]
    assert not dest.exists()  # a plan changes nothing

    out = mb("storage", "move", "--to", dest, "--confirm")
    assert out["ok"], out
    new = dest / Path(film["folder"]).name
    plate = Path("plates") / "shot-01-v1.png"
    assert (new / plate).read_bytes() == (Path(film["folder"]) / plate).read_bytes()
    assert Path(film["folder"]).is_dir()  # the original is left where it was
    row = conn.execute("SELECT folder, song_path FROM project WHERE id = ?", (film["id"],)).fetchone()
    assert row["folder"] == str(new) and row["song_path"] == str(new / "audio" / "song.wav")
    d = conn.execute("SELECT video_path, target_folder FROM delivery WHERE project_id = ?", (film["id"],)).fetchone()
    assert d["video_path"] == str(new / "out" / "final.mp4")
    assert d["target_folder"] == "/Users/nj/Dropbox/NAVAAN"  # outside the project folder: untouched
    relinked = Path(conn.execute("SELECT folder FROM project WHERE id = ?", (gone["id"],)).fetchone()[0])
    assert relinked == dest / old_gone.name and (relinked / "plates").is_dir()
    assert out["data"]["left_behind"] == [film["folder"]]
    monkeypatch.delenv("MB_PROJECTS")
    assert config.projects_root_source() == (dest, "settings")
    assert storage.status(conn)["where"]["kind"] == "my_drive"


def test_move_refuses_conflicts_busy_renders_nesting_and_an_absent_drive_and_changes_nothing(conn, drive, monkeypatch):
    film = make_film(conn)
    dest = drive / "Motionboard" / "projects"
    (dest / Path(film["folder"]).name).mkdir(parents=True)
    with pytest.raises(MbError) as e:
        storage.move(conn, dest)
    assert e.value.code == "CONFLICT"

    root = Path(film["folder"]).parent
    for bad in (root / "inside", root.parent):
        with pytest.raises(MbError) as e:
            storage.plan_move(conn, bad)
        assert e.value.code == "INVALID_INPUT"

    busy = storage._busy
    monkeypatch.setattr(storage, "_busy", lambda c: [film["id"]])  # a clip is rendering
    with pytest.raises(MbError) as e:
        storage.move(conn, drive / "Motionboard" / "other")
    assert e.value.code == "BUSY"
    monkeypatch.setattr(storage, "_busy", busy)

    absent = Path(config.cloud_storage()) / "GoogleDrive-gone@example.com" / "My Drive" / "Motionboard"
    with pytest.raises(MbError) as e:
        storage.move(conn, absent)
    assert e.value.code == "STORAGE_OFFLINE"
    assert not absent.parent.parent.exists()
    assert conn.execute("SELECT folder FROM project WHERE id = ?", (film["id"],)).fetchone()[0] == film["folder"]
    assert not config.config_file().exists()


def test_a_copy_that_does_not_match_stops_the_move_before_the_database_changes(conn, drive, monkeypatch):
    film = make_film(conn)
    real = storage.shutil.copytree

    def lossy(src, dst, *a, **kw):  # the real copy, then one file goes missing (copytree also recurses through here)
        out = real(src, dst, *a, **kw)
        lost = Path(dst) / "clips" / "shot-01.mp4"
        if lost.exists():
            lost.unlink()
        return out

    monkeypatch.setattr(storage.shutil, "copytree", lossy)
    with pytest.raises(MbError) as e:
        storage.move(conn, drive / "Motionboard" / "projects")
    assert e.value.code == "COPY_FAILED" and e.value.data["missing"] == ["clips/shot-01.mp4"]
    assert conn.execute("SELECT folder FROM project WHERE id = ?", (film["id"],)).fetchone()[0] == film["folder"]
    assert not config.config_file().exists()


# --- releasing ----------------------------------------------------------------------------------------------------

def test_release_needs_the_final_cut_approved_and_the_files_in_my_drive(conn, drive, tmp_path):
    film = make_film(conn)
    with pytest.raises(MbError) as e:
        storage.release(conn, film["id"])
    assert e.value.code == "NOT_RELEASED"
    approve_final(conn, film["id"])
    with pytest.raises(MbError) as e:
        storage.release(conn, film["id"])
    assert e.value.code == "NOT_IN_DRIVE" and "only on this Mac" in e.value.message
    (Path(film["folder"]).parent.parent / storage.BACKUP_MARKER).mkdir()  # a Drive backup folder
    with pytest.raises(MbError) as e:
        storage.release(conn, film["id"])
    assert e.value.code == "NOT_IN_DRIVE" and "removing the local copy removes Drive's" in e.value.message


def test_release_frees_what_drive_has_and_keeps_what_is_still_uploading(conn, drive, monkeypatch):
    film = make_film(conn)
    storage.move(conn, drive / "Motionboard" / "projects")
    folder = Path(conn.execute("SELECT folder FROM project WHERE id = ?", (film["id"],)).fetchone()[0])
    approve_final(conn, film["id"])

    plan = mb("release", "-p", film["id"])
    assert plan["ok"] and plan["data"]["confirmed"] is False and plan["data"]["would_free_bytes"] > 0

    online: set[str] = set()
    uploading = str(folder / "clips" / "shot-01.mp4")
    monkeypatch.setattr(storage, "_dataless", lambda f: str(f) in online)

    def evict(paths):  # what macOS does: everything Drive has, except a file still uploading
        online.update(p for p in paths if p != uploading)
        return online

    res = storage.release(conn, film["id"], confirm=True, evict=evict)
    assert res["confirmed"] and res["still_local"] == ["clips/shot-01.mp4"] and res["still_local_count"] == 1
    assert (folder / "plates" / "shot-01-v1.png").exists()  # online-only is not deleted
    again = storage.release(conn, film["id"], confirm=True, evict=lambda paths: online.update(paths) or online)
    assert again["files"] == 1 and again["still_local_count"] == 0


def test_the_storage_commands_report_through_the_cli(mb_home, drive):
    s = mb("storage", "status")
    assert s["ok"] and s["data"]["suggest"]["to"].endswith("My Drive/Motionboard/projects")
    assert s["next"].startswith("mb storage move --to")
    pid = new_project()
    r = mb("release", "-p", pid)
    assert not r["ok"] and r["error"]["code"] == "NOT_RELEASED"
