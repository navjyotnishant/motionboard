"""mb assist: the project's consent for AI-assisted work, and the gated text-only material for crew skills.

One consent state per project for the Studio, the command line and the chat skills. Run `--allow`, `--decline`,
`--pause` or `--resume` only on the creator's explicit instruction; from chat, pass their words in `--note`.
"""

import typer

from motionboard import projects
from motionboard.briefing import assist
from motionboard.cli import JsonOpt, app, run
from motionboard.config import ACTOR
from motionboard.report import MbError

assist_app = typer.Typer(help="Consent for AI-assisted work on a project (one state for Studio, CLI and chat)",
                         invoke_without_command=True)
app.add_typer(assist_app, name="assist")

ProjectOpt = typer.Option(..., "--project", "-p", help="Project id (or its last characters)")


@assist_app.callback()
def assist_main(ctx: typer.Context,
                project: str = typer.Option(None, "--project", "-p", help="Project id (or its last characters)"),
                status: bool = typer.Option(False, "--status", help="Show the consent state"),
                allow: bool = typer.Option(False, "--allow", help="The creator allows AI assistance"),
                decline: bool = typer.Option(False, "--decline", help="The creator declines or withdraws"),
                pause: bool = typer.Option(False, "--pause", help="Stop assisted calls for now"),
                resume: bool = typer.Option(False, "--resume", help="Resume assisted calls"),
                allow_visual: bool = typer.Option(False, "--allow-visual",
                                                  help="The creator lets the crew look at plates and take frames"),
                revoke_visual: bool = typer.Option(False, "--revoke-visual", help="Images and video stay with the "
                                                   "creator again"),
                note: str = typer.Option("", "--note", help="The creator's instruction, in their words"),
                as_json: bool = JsonOpt) -> None:
    """Show or change a project's consent. With no action, shows the state."""
    if ctx.invoked_subcommand is not None:
        return
    actions = [n for n, on in (("allow", allow), ("decline", decline), ("pause", pause), ("resume", resume),
                               ("allow-visual", allow_visual), ("revoke-visual", revoke_visual)) if on]

    def go(conn, r):
        if not project:
            raise MbError("INVALID_INPUT", "mb assist needs --project")
        if len(actions) > 1 or (actions and status):
            raise MbError("INVALID_INPUT", "give one of --status, --allow, --decline, --pause, --resume, "
                          "--allow-visual, --revoke-visual")
        p = projects.get(conn, project)
        r.project = p["id"]
        st = assist.change(conn, p, actions[0], ACTOR(), note) if actions else assist.state(conn, p["id"])
        r.data = {**st, **assist.sends("brief")}
        if actions:
            r.verified.append(f"recorded: {actions[0]} (via {st['via']})"
                              + (f", in the creator's words: {st['note']}" if st["note"] else ""))
            r.verified.append("nothing else changed: the brief, the conversation and the concepts are as they were")
        r.verified.append("AI assistance is active for this project: one consent covers the Studio, the command "
                          "line and the chat skills" if st["active"] else "AI assistance is not active; everything "
                          "can still be written by hand")
        r.verified.append("visual review is allowed: the crew may look at " + assist.VISUAL_SENDS if st["visual"]
                          else "visual review is off: images and video stay with the creator")
        r.not_verified.append(assist.disclosure_line()
                              + " (the engine's prompts and bundles do this, not this setting)")

    run("mb assist", as_json, go)


@assist_app.command("check")
def assist_check(project: str = ProjectOpt,
                 visual: bool = typer.Option(False, "--visual", help="Also require visual review consent"),
                 as_json: bool = JsonOpt) -> None:
    """For skills and scripts: succeeds when consent is active. Never asks and never changes anything."""

    def go(conn, r):
        p = projects.get(conn, project)
        r.project = p["id"]
        st = assist.require_visual(conn, p) if visual else assist.require(conn, p, "context")
        r.data = {"assist": st["assist"], "paused": st["paused"], "visual": st["visual"], **assist.sends("context")}
        r.verified.append("consent is active; do not ask the creator again")
        if visual:
            r.verified.append("visual review is allowed for " + assist.VISUAL_SENDS)

    run("mb assist check", as_json, go)


@assist_app.command("context")
def assist_context(project: str = ProjectOpt,
                   role: str = typer.Option(..., "--for", help=", ".join(assist.ROLES)),
                   as_json: bool = JsonOpt) -> None:
    """The project material a crew skill works from: text and numbers only. Refuses without consent."""

    def go(conn, r):
        p = projects.get(conn, project)
        r.project = p["id"]
        r.data = assist.context(conn, p, role)
        r.verified.append("consent is active; the bundle holds text and numbers only")
        r.not_verified.append(assist.disclosure_line() + ". Open media on the creator's Mac for them to look at")
        if r.data["material"].get("brief") is None:
            r.not_verified.append("no approved creative brief: " + r.data["material"].get(
                "brief_note", "this project has none"))

    run("mb assist context", as_json, go)


@assist_app.command("frames")
def assist_frames(project: str = ProjectOpt,
                  shot: int = typer.Option(..., "--shot", help="Shot number"),
                  kind: str = typer.Option("clip", "--kind", help="plate, or clip (the plate and frames of the take "
                                           "in use)"),
                  as_json: bool = JsonOpt) -> None:
    """Images the crew may look at to review a shot: refuses without visual review consent."""
    import subprocess
    from pathlib import Path

    from motionboard import assets
    from motionboard.storyboard import board

    def go(conn, r):
        p = projects.get(conn, project)
        r.project = p["id"]
        assist.require_visual(conn, p)
        s = board.shot_by_ord(conn, p["id"], shot)
        out = []
        plate = assets.active(conn, s["id"], "plate")
        if plate and plate["path"] and Path(plate["path"]).exists():
            out.append({"what": "plate", "path": plate["path"]})
        if kind == "clip":
            clip = assets.active(conn, s["id"], "clip")
            if not clip or not clip["path"] or not Path(clip["path"]).exists():
                raise MbError("INVALID_INPUT", f"shot {shot} has no take in use")
            d = Path(p["folder"]) / "out" / "review" / f"shot-{shot:02d}"
            d.mkdir(parents=True, exist_ok=True)
            dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
                                        "csv=p=0", clip["path"]], capture_output=True, text=True).stdout or 0)
            for f in (0.05, 0.25, 0.5, 0.75, 0.97):
                t = round(dur * f, 2)
                img = d / f"t{int(f * 100):02d}.jpg"
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", clip["path"], "-frames:v",
                                "1", "-vf", "scale=-2:640", "-q:v", "4", str(img)], capture_output=True)
                if img.exists():
                    out.append({"what": f"take frame at {t:.2f} s", "path": str(img)})
        r.data = {"shot": shot, "images": out}
        r.verified.append(f"{len(out)} image(s) for review; visual review is allowed for this project")
        r.not_verified.append("frames are samples: motion between them is not seen; the take check and the "
                              "creator's watch cover that")

    run("mb assist frames", as_json, go)
