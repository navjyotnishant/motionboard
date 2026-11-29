"""Where project files live, and keeping them safe.

Project folders are plain folders on the Mac. When Google Drive for desktop is set up, Motionboard can move them
into My Drive, where Drive keeps a copy in the cloud and streams files back on demand. Then a released project
(its final cut approved) can give its disk space back: its files are made online-only, which keeps every file in
Drive and removes only the local copy. Nothing here deletes a file.

A folder that Drive backs up as a computer folder (it holds a `.tmp.driveupload` folder) is protected too, but
there a local deletion is mirrored to Drive, so release refuses to free space in it.
"""

import os
import shutil
import sqlite3
import stat
import subprocess
import sys
from pathlib import Path

from motionboard import config
from motionboard.db import repo
from motionboard.report import MbError

BACKUP_MARKER = ".tmp.driveupload"
SF_DATALESS = 0x40000000  # a file whose content is in the cloud only (sys/stat.h)
MOVE_SUBFOLDER = Path("Motionboard") / "projects"
# Tables whose text columns are never rewritten when folders move: the change log and the schema version.
KEEP_HISTORY = {"change_event", "schema_version"}

# Apple's own call for "Remove Download", run through macOS JavaScript automation: no compiler, no extra package.
# It prints "ok" or "no" per path. Drive refuses a file it has not finished uploading, so that file stays local.
EVICT_JS = """ObjC.import("Foundation");
function run(argv) {
  return argv.map((p) => {
    const ok = $.NSFileManager.defaultManager.evictUbiquitousItemAtURLError($.NSURL.fileURLWithPath(p), null);
    return (ok ? "ok\\t" : "no\\t") + p;
  }).join("\\n");
}"""


def _within(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


def _real(p: Path | str) -> Path:
    return Path(p).expanduser().resolve(strict=False)


def drive_accounts() -> list[dict]:
    """Google Drive accounts signed in on this Mac, each with its My Drive folder."""
    cloud = config.cloud_storage()
    out = []
    for d in sorted(cloud.glob("GoogleDrive-*")) if cloud.is_dir() else []:
        my = d / "My Drive"
        if my.is_dir():
            out.append({"account": d.name.removeprefix("GoogleDrive-"), "my_drive": str(my)})
    return out


def where(path: Path | str) -> dict:
    """What keeps a folder safe: "my_drive", "drive_backup", "cloud" (another cloud drive) or "local"."""
    p = _real(path)
    for a in drive_accounts():
        if _within(p, _real(a["my_drive"])):
            return {"kind": "my_drive", "account": a["account"], "label": f"Google Drive ({a['account']}), My Drive"}
    cloud = _real(config.cloud_storage())
    if _within(p, cloud) and p != cloud:
        provider = p.relative_to(cloud).parts[0]
        return {"kind": "cloud", "provider": provider, "label": provider.split("-")[0]}
    home = _real(Path.home())
    for a in (p, *p.parents):
        if (a / BACKUP_MARKER).is_dir():
            return {"kind": "drive_backup", "folder": str(a), "label": f"Google Drive backup of {a}"}
        if a == home:
            break
    return {"kind": "local", "label": "this Mac only"}


def usage(folder: Path | str) -> dict:
    """Bytes in a folder, and how many of them are on this Mac (online-only files take no space)."""
    total = local = files = online_only = 0
    root = Path(folder)
    if not root.is_dir():
        return {"exists": False, "files": 0, "bytes": 0, "local_bytes": 0, "online_only": 0}
    for dirpath, _, names in os.walk(root):
        for n in names:
            try:
                st = os.lstat(os.path.join(dirpath, n))
            except OSError:
                continue
            if not stat.S_ISREG(st.st_mode):
                continue
            files += 1
            total += st.st_size
            local += st.st_blocks * 512
            online_only += bool(getattr(st, "st_flags", 0) & SF_DATALESS)
    return {"exists": True, "files": files, "bytes": total, "local_bytes": min(local, total),
            "online_only": online_only}


def _final_approved(conn: sqlite3.Connection, pid: str) -> bool:
    q = "SELECT 1 FROM stage_approval WHERE project_id = ? AND stage = 'final'"
    return bool(conn.execute(q, (pid,)).fetchone())


def status(conn: sqlite3.Connection, with_usage: bool = True) -> dict:
    """Where the projects folder is, whether it is protected, and what Motionboard would suggest."""
    root, source = config.projects_root_source()
    kind = where(root)
    accounts = drive_accounts()
    suggest = None
    if kind["kind"] != "my_drive" and accounts:
        suggest = {"to": str(Path(accounts[0]["my_drive"]) / MOVE_SUBFOLDER), "account": accounts[0]["account"],
                   "why": ("your projects are only on this Mac" if kind["kind"] == "local" else
                           "Drive backs this folder up, but a released project cannot give its space back here")}
    projects = []
    for row in conn.execute("SELECT id, title, folder FROM project ORDER BY created_at").fetchall():
        item = {"id": row["id"], "title": row["title"], "folder": row["folder"], "where": where(row["folder"])["kind"],
                "released": _final_approved(conn, row["id"])}
        if with_usage:
            item.update(usage(row["folder"]))
        projects.append(item)
    return {"projects_root": str(root), "set_by": source, "where": kind, "protected": kind["kind"] != "local",
            "drive": accounts, "suggest": suggest, "settings_file": str(config.config_file()), "projects": projects}


# --- moving the projects folder ----------------------------------------------------------------------------------

def _tree(folder: Path) -> dict[str, int]:
    out = {}
    for dirpath, _, names in os.walk(folder):
        for n in names:
            f = Path(dirpath) / n
            if f.is_file() and not f.is_symlink():
                out[str(f.relative_to(folder))] = f.stat().st_size
    return out


def _busy(conn: sqlite3.Connection) -> list[str]:
    rows = conn.execute("SELECT DISTINCT project_id FROM render_job WHERE state = 'running'").fetchall()
    return [r[0] for r in rows]


def _rewrite(conn: sqlite3.Connection, old: str, new: str) -> int:
    """Point every stored path under `old` at `new`, in every text column except the history."""
    changed = 0
    tables = [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'")]
    for t in tables:
        if t in KEEP_HISTORY:
            continue
        cols = [c[1] for c in conn.execute(f'PRAGMA table_info("{t}")') if (c[2] or "").upper() in ("TEXT", "")]
        for c in cols:
            changed += conn.execute(f'UPDATE "{t}" SET "{c}" = ? WHERE "{c}" = ?', (new, old)).rowcount
            changed += conn.execute(f'UPDATE "{t}" SET "{c}" = replace("{c}", ?, ?) WHERE instr("{c}", ?) > 0',
                                    (old + "/", new + "/", old + "/")).rowcount
    return changed


def plan_move(conn: sqlite3.Connection, dest: Path | str) -> dict:
    """What `move` would do, without doing it."""
    dest = Path(dest).expanduser()
    if not dest.is_absolute():
        raise MbError("INVALID_INPUT", "the new projects folder must be an absolute path")
    root, _ = config.projects_root_source()
    if _real(dest) == _real(root):
        raise MbError("INVALID_INPUT", "that is already the projects folder")
    if _within(_real(dest), _real(root)) or _within(_real(root), _real(dest)):
        raise MbError("INVALID_INPUT", "the new projects folder cannot be inside the current one, or hold it")
    items, conflicts = [], []
    for row in conn.execute("SELECT id, title, folder FROM project ORDER BY created_at").fetchall():
        src = Path(row["folder"])
        if not _within(_real(src), _real(root)):
            items.append({"id": row["id"], "title": row["title"], "from": str(src), "to": None,
                          "action": "stays", "why": "its folder is outside the projects folder"})
            continue
        to = dest / src.name
        if to.exists():
            conflicts.append(str(to))
        u = usage(src)
        items.append({"id": row["id"], "title": row["title"], "from": str(src), "to": str(to),
                      "action": "copy" if u["exists"] else "relink", "files": u["files"], "bytes": u["bytes"],
                      **({} if u["exists"] else {"why": "its folder is not on this Mac; only the stored paths move"})})
    return {"from": str(root), "to": str(dest), "where": where(dest), "projects": items, "conflicts": conflicts,
            "bytes": sum(i.get("bytes", 0) for i in items if i["action"] == "copy")}


def move(conn: sqlite3.Connection, dest: Path | str, actor: str = "chat") -> dict:
    """Copy every project folder into `dest`, check each copy, point the database at the copies, and make `dest` the
    projects folder. The old folders are left exactly as they were, for the creator to remove."""
    plan = plan_move(conn, dest)
    if plan["conflicts"]:
        raise MbError("CONFLICT", "a folder with the same name is already there: " + ", ".join(plan["conflicts"]),
                      hint="choose another folder, or move those folders away first", data=plan)
    busy = _busy(conn)
    if busy:
        raise MbError("BUSY", "a clip is rendering; move the projects folder when the queue is idle",
                      hint="mb queue --pause, wait for the current shot, then try again", data={"projects": busy})
    dest = Path(dest).expanduser()
    mount = config.offline_mount(dest)
    if mount is not None:
        raise MbError("STORAGE_OFFLINE", f"that cloud drive is not available now: {mount}",
                      hint="open Google Drive on this Mac and sign in, then try again")
    dest.mkdir(parents=True, exist_ok=True)
    copied = []
    for item in plan["projects"]:
        if item["action"] == "stays":
            continue
        src, to = Path(item["from"]), Path(item["to"])
        if item["action"] == "copy":
            shutil.copytree(src, to, symlinks=True)
            want, got = _tree(src), _tree(to)
            if want != got:
                missing = sorted(set(want) - set(got))[:5]
                wrong = sorted(k for k in want if k in got and want[k] != got[k])[:5]
                raise MbError("COPY_FAILED", f"the copy of {src.name} does not match its original",
                              hint="nothing in the database changed; the partial copy is at " + str(to),
                              data={"missing": missing, "different_size": wrong})
        else:
            for sub in config.PROJECT_SUBDIRS:
                (to / sub).mkdir(parents=True, exist_ok=True)
        copied.append(item)
    with repo.tx(conn):
        rows = sum(_rewrite(conn, i["from"], i["to"]) for i in copied)
    config.save_setting("projects_root", str(dest))
    return {**plan, "moved": len(copied), "rows_updated": rows, "settings_file": str(config.config_file()),
            "left_behind": [i["from"] for i in copied if i["action"] == "copy"]}


# --- releasing: free the space a finished project takes on this Mac -----------------------------------------------

def _evict(paths: list[str]) -> set[str]:
    """Make files online-only. Returns the paths macOS accepted."""
    if sys.platform != "darwin":
        raise MbError("UNSUPPORTED", "freeing space needs macOS with Google Drive for desktop")
    ok: set[str] = set()
    for i in range(0, len(paths), 200):
        batch = paths[i:i + 200]
        out = subprocess.run(["osascript", "-l", "JavaScript", "-e", EVICT_JS, *batch], capture_output=True,
                             text=True, timeout=600)
        for line in out.stdout.splitlines():
            flag, _, p = line.partition("\t")
            if flag == "ok":
                ok.add(p)
    return ok


def _dataless(f: Path) -> bool:
    try:
        st = os.lstat(f)
    except OSError:
        return False
    return bool(getattr(st, "st_flags", 0) & SF_DATALESS) or (st.st_size > 0 and st.st_blocks == 0)


def release(conn: sqlite3.Connection, pid: str, confirm: bool = False, evict=_evict) -> dict:
    """Give back the disk space of a project whose final cut is approved. Its files stay in Google Drive and come
    back when opened. Without `confirm` it only reports what it would free."""
    p = repo.get(conn, "project", pid)
    if p is None:
        raise MbError("NOT_FOUND", f"no project {pid}")
    folder = Path(p["folder"])
    w = where(folder)
    if not _final_approved(conn, pid):
        raise MbError("NOT_RELEASED", "only a released project (final cut approved) can free its space",
                      hint=f"approve the final stage first: mb approve -p {pid} --stage final")
    if w["kind"] != "my_drive":
        why = {"drive_backup": "Google Drive backs this folder up, and there removing the local copy removes Drive's",
               "local": "its files are only on this Mac",
               "cloud": f"{w.get('label', 'that drive')} is not supported for freeing space yet"}[w["kind"]]
        raise MbError("NOT_IN_DRIVE", f"cannot free space for this project: {why}",
                      hint="move the projects folder into Google Drive first: mb storage move")
    before = usage(folder)
    if not before["exists"]:
        raise MbError("NOT_FOUND", f"the project folder is not on this Mac: {folder}")
    files = [str(Path(d) / n) for d, _, ns in os.walk(folder) for n in ns
             if Path(d, n).is_file() and not Path(d, n).is_symlink() and not _dataless(Path(d, n))]
    report = {"project": pid, "folder": str(folder), "where": w, "files": len(files), "before": before}
    if not confirm:
        return {**report, "would_free_bytes": before["local_bytes"], "confirmed": False}
    evict(files)
    kept = [f for f in files if not _dataless(Path(f))]
    after = usage(folder)
    return {**report, "confirmed": True, "after": after,
            "freed_bytes": max(0, before["local_bytes"] - after["local_bytes"]),
            "still_local": [str(Path(f).relative_to(folder)) for f in kept][:50], "still_local_count": len(kept)}
