"""Paths and environment.

MB_HOME      workspace folder (default ~/.motionboard)
MB_DB        SQLite file (default $MB_HOME/motionboard.db)
MB_PROJECTS  root for project folders (default: the config file's projects_root, else ~/Motionboard/projects)
MB_CONFIG    settings file (default ~/.config/motionboard/config.json); kept outside MB_HOME so it can name it

An environment variable always wins over the settings file, and the settings file over the default.
"""

import json
import os
from pathlib import Path

PROJECT_SUBDIRS = ("audio", "plates", "clips", "out", "logs")


def home() -> Path:
    p = Path(os.environ.get("MB_HOME", Path.home() / ".motionboard")).expanduser()
    p.mkdir(parents=True, exist_ok=True)
    return p


def db_path() -> Path:
    return Path(os.environ.get("MB_DB", home() / "motionboard.db")).expanduser()


def config_file() -> Path:
    base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return Path(os.environ.get("MB_CONFIG") or base / "motionboard" / "config.json").expanduser()


def settings() -> dict:
    """The settings file, or {} when there is none or it cannot be read."""
    try:
        data = json.loads(config_file().read_text())
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def save_setting(key: str, value) -> Path:
    """Write one setting, keeping the others. Written to a temporary file first, then moved into place."""
    f = config_file()
    f.parent.mkdir(parents=True, exist_ok=True)
    data = settings()
    data[key] = value
    tmp = f.with_name(f.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n")
    tmp.replace(f)
    return f


def cloud_storage() -> Path:
    """Where macOS mounts cloud drives (Google Drive, Dropbox, OneDrive) for this user."""
    return Path(os.environ.get("MB_CLOUD_STORAGE") or Path.home() / "Library" / "CloudStorage").expanduser()


def projects_root_source() -> tuple[Path, str]:
    """The projects root and where it was set: "env", "settings" or "default". Creates nothing."""
    if os.environ.get("MB_PROJECTS"):
        return Path(os.environ["MB_PROJECTS"]).expanduser(), "env"
    if settings().get("projects_root"):
        return Path(str(settings()["projects_root"])).expanduser(), "settings"
    return Path.home() / "Motionboard" / "projects", "default"


def offline_mount(p: Path) -> Path | None:
    """For a path on a cloud drive, the drive's folder when that drive is not there now; otherwise None.

    With Google Drive quit or signed out, a folder made under ~/Library/CloudStorage would be a plain local folder
    that never syncs, so nothing is created there until the drive is back."""
    cloud = cloud_storage()
    try:
        parts = Path(p).expanduser().resolve(strict=False).relative_to(cloud.resolve(strict=False)).parts
    except ValueError:
        return None
    if not parts:
        return None
    mount = cloud.joinpath(*parts[:2]) if len(parts) > 1 and parts[0].startswith("GoogleDrive-") else cloud / parts[0]
    return None if mount.is_dir() else mount


def projects_root() -> Path:
    p, _ = projects_root_source()
    mount = offline_mount(p)
    if mount is not None:
        from motionboard.report import MbError

        raise MbError("STORAGE_OFFLINE", f"the projects folder is on a cloud drive that is not available: {mount}",
                      hint="open Google Drive on this Mac and sign in, then try again")
    p.mkdir(parents=True, exist_ok=True)
    return p


def engine_root() -> Path:
    """engine/ folder of the installed plugin."""
    return Path(__file__).resolve().parents[2]


def repo_root() -> Path:
    return engine_root().parent


def ACTOR() -> str:  # noqa: N802
    """Who is making a change: chat (default), or studio when the Studio bridge runs mb with MB_ACTOR=studio."""
    a = os.environ.get("MB_ACTOR", "chat")
    return a if a in ("chat", "studio") else "chat"
