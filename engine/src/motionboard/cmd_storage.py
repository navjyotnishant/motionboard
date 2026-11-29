"""mb storage status | move, and mb release: where project files live, moving them into Google Drive, and freeing
the space a released project takes on this Mac. Nothing here deletes a file."""

from pathlib import Path

import typer

from motionboard import projects, storage
from motionboard.cli import JsonOpt, app, run

ProjectOpt = typer.Option(..., "--project", "-p", help="Project id (or its last characters)")

storage_app = typer.Typer(help="Where project files live, and moving them into Google Drive.", no_args_is_help=True)
app.add_typer(storage_app, name="storage")


def _gb(n: int) -> str:
    return f"{n / 1e9:.2f} GB"


@storage_app.command("status")
def storage_status(sizes: bool = typer.Option(True, "--sizes/--no-sizes", help="Measure each project folder"),
                   as_json: bool = JsonOpt) -> None:
    """Where the projects folder is, whether it is protected, and the suggested Google Drive folder."""

    def go(conn, r):
        s = storage.status(conn, with_usage=sizes)
        r.data = s
        r.verified.append(f"projects folder {s['projects_root']} ({s['where']['label']}, set by {s['set_by']})")
        r.verified.append(f"Google Drive accounts on this Mac: {len(s['drive'])}")
        if sizes:
            r.verified.append("measured each project folder on disk, online-only files included")
        r.not_verified.append("whether Drive has finished uploading every file (Drive reports that, not Motionboard)")
        if s["suggest"]:
            r.next = f'mb storage move --to "{s["suggest"]["to"]}"'

    run("mb storage status", as_json, go)


@storage_app.command("move")
def storage_move(to: Path = typer.Option(None, "--to", help="New projects folder (default: the suggested one)"),
                 confirm: bool = typer.Option(False, "--confirm", help="Do it; without this only the plan is shown"),
                 as_json: bool = JsonOpt) -> None:
    """Move every project folder into a new projects folder, usually in Google Drive. Copies, checks each copy,
    then points the database at the copies. The old folders are left in place for you to remove."""

    def go(conn, r):
        dest = to
        if dest is None:
            s = storage.status(conn, with_usage=False)
            if not s["suggest"]:
                from motionboard.report import MbError

                raise MbError("INVALID_INPUT", "no Google Drive folder to suggest; give one with --to",
                              hint="install Google Drive for desktop and sign in, or pass --to <folder>")
            dest = Path(s["suggest"]["to"])
        if not confirm:
            plan = storage.plan_move(conn, dest)
            r.data = {**plan, "confirmed": False}
            r.verified.append(f"{len(plan['projects'])} projects checked, {_gb(plan['bytes'])} to copy")
            r.not_verified.append("nothing was copied or changed; run again with --confirm")
            r.next = f'mb storage move --to "{dest}" --confirm'
            return
        res = storage.move(conn, dest)
        r.data = {**res, "confirmed": True}
        r.verified.append(f"copied {res['moved']} project folders and compared every file by name and size")
        r.verified.append(f"updated {res['rows_updated']} stored paths in one transaction")
        r.verified.append(f"projects folder is now {res['to']} (saved in {res['settings_file']})")
        r.not_verified.append("Google Drive uploads the copies in the background; it shows when it is done")
        if res["left_behind"]:
            r.not_verified.append("the old folders were left in place; remove them yourself once Drive has them")
        r.next = "restart the Studio (mb studio stop, then mb studio) so it uses the new folder"

    run("mb storage move", as_json, go)


@app.command("release")
def release(project: str = ProjectOpt,
            confirm: bool = typer.Option(False, "--confirm", help="Free the space; without it only the size is shown"),
            as_json: bool = JsonOpt) -> None:
    """Free the space a released project (final cut approved) takes on this Mac. Its files stay in Google Drive
    and download again when opened. Deletes nothing."""

    def go(conn, r):
        p = projects.get(conn, project)
        r.project = p["id"]
        res = storage.release(conn, p["id"], confirm=confirm)
        r.data = res
        if not confirm:
            r.verified.append(f"{res['files']} files, {_gb(res['would_free_bytes'])} on this Mac")
            r.not_verified.append("nothing changed; run again with --confirm")
            r.next = f"mb release -p {p['id']} --confirm"
            return
        r.verified.append(f"freed {_gb(res['freed_bytes'])}; every file is still in Google Drive")
        if res["still_local_count"]:
            r.not_verified.append(f"{res['still_local_count']} files are still uploading and stayed on this Mac; "
                                  "run release again later")
            r.next = f"mb release -p {p['id']} --confirm"

    run("mb release", as_json, go)

