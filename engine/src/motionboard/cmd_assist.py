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
NEVER = "no audio, image, media file or local file path is ever given to a model"


@assist_app.callback()
def assist_main(ctx: typer.Context,
                project: str = typer.Option(None, "--project", "-p", help="Project id (or its last characters)"),
                status: bool = typer.Option(False, "--status", help="Show the consent state"),
                allow: bool = typer.Option(False, "--allow", help="The creator allows AI assistance"),
                decline: bool = typer.Option(False, "--decline", help="The creator declines or withdraws"),
                pause: bool = typer.Option(False, "--pause", help="Stop assisted calls for now"),
                resume: bool = typer.Option(False, "--resume", help="Resume assisted calls"),
                note: str = typer.Option("", "--note", help="The creator's instruction, in their words"),
                as_json: bool = JsonOpt) -> None:
    """Show or change a project's consent. With no action, shows the state."""
    if ctx.invoked_subcommand is not None:
        return
    actions = [n for n, on in (("allow", allow), ("decline", decline), ("pause", pause), ("resume", resume)) if on]

    def go(conn, r):
        if not project:
            raise MbError("INVALID_INPUT", "mb assist needs --project")
        if len(actions) > 1 or (actions and status):
            raise MbError("INVALID_INPUT", "give one of --status, --allow, --decline, --pause, --resume")
        p = projects.get(conn, project)
        r.project = p["id"]
        st = assist.change(conn, p, actions[0], ACTOR(), note) if actions else assist.state(conn, p["id"])
        r.data = {**st, "sends": assist.manifest("brief")}
        if actions:
            r.verified.append(f"recorded: {actions[0]} (via {st['via']})"
                              + (f", in the creator's words: {st['note']}" if st["note"] else ""))
            r.verified.append("nothing else changed: the brief, the conversation and the concepts are as they were")
        r.verified.append("AI assistance is active for this project: one consent covers the Studio, the command "
                          "line and the chat skills" if st["active"] else "AI assistance is not active; everything "
                          "can still be written by hand")
        r.not_verified.append(NEVER + "; that is enforced by the engine's prompts and bundles, not by this setting")

    run("mb assist", as_json, go)


@assist_app.command("check")
def assist_check(project: str = ProjectOpt, as_json: bool = JsonOpt) -> None:
    """For skills and scripts: succeeds when consent is active. Never asks and never changes anything."""

    def go(conn, r):
        p = projects.get(conn, project)
        r.project = p["id"]
        st = assist.require(conn, p, "context")
        r.data = {"assist": st["assist"], "paused": st["paused"], "sends": assist.manifest("context")}
        r.verified.append("consent is active; do not ask the creator again")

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
        r.not_verified.append(NEVER + ". Open media on the creator's Mac for them to look at")
        if r.data["material"].get("brief") is None:
            r.not_verified.append("no approved creative brief: " + r.data["material"].get(
                "brief_note", "this project has none"))

    run("mb assist context", as_json, go)
