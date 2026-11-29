"""Creative brief commands: mb brief. Feature 004.

Every command here is the creator path: it is run on the creator's explicit instruction, in the Studio or in chat,
and may write `confirmed`. Model output enters only through `mb brief ingest`, which cannot.
"""

from pathlib import Path

import typer

from motionboard import projects
from motionboard.briefing import assist, coverage, ingest, model, prompts, service, sources, store, turns
from motionboard.cli import JsonOpt, app, run
from motionboard.config import ACTOR
from motionboard.direction import critique
from motionboard.report import MbError

brief_app = typer.Typer(no_args_is_help=True, help="Creative brief: what the film is for, who it is for and what "
                        "it must feel like, versioned and approved by the creator")
app.add_typer(brief_app, name="brief")

ProjectOpt = typer.Option(..., "--project", "-p", help="Project id (or its last characters)")
EntryOpt = typer.Option(..., "--entry", help="Entry id, as shown by mb brief show")
StaleOpt = typer.Option(None, "--if-updated-at", help="Refuse when the brief changed since this timestamp")

NOT_FACTS = "entries marked inferred or recommended are Motionboard's readings, not facts or decisions"


def _open_lines(data: dict) -> list[str]:
    out = []
    if data.get("unconfirmed"):
        out.append(f"{len(data['unconfirmed'])} entries are not confirmed by the creator ({NOT_FACTS})")
    if data.get("open_questions"):
        out.append(f"{len(data['open_questions'])} questions are still open")
    return out


def _entry_command(name: str, project: str, as_json: bool, fn, done: str) -> None:
    def go(conn, r):
        p = projects.get(conn, project)
        r.project = p["id"]
        r.data = fn(conn, p)
        e = r.data["entry"]
        r.verified.append(f"{done}: {r.data['section']} entry {e['id']} is {e['provenance']} "
                          f"(version {r.data['version']}, {r.data['status']})")
        r.verified.append(f"{service.MD_NAME} regenerated in the project folder")

    run(name, as_json, go)


@brief_app.command("start")
def brief_start(project: str = ProjectOpt, as_json: bool = JsonOpt) -> None:
    """Open draft version 1 from what the project already says. Needs no model and no consent."""

    def go(conn, r):
        p = projects.get(conn, project)
        r.project = p["id"]
        r.data = service.start(conn, p, ACTOR())
        r.verified.append("draft version 1 opened with the project's title, format and supplied material")
        r.not_verified.append("nothing was interpreted and no model was called")
        r.next = (f"mb brief set -p {p['id']} --section intention --text \"...\"; approval needs the creator's "
                  "intention and the intended audience experience")

    run("mb brief start", as_json, go)


@brief_app.command("set")
def brief_set(project: str = ProjectOpt,
              section: str = typer.Option(..., "--section", help=", ".join(model.ENTRY_SECTIONS)),
              text: str = typer.Option(..., "--text"), kind: str = typer.Option(None, "--kind"),
              aspect: str = typer.Option(None, "--aspect"),
              about: str = typer.Option(None, "--about", help="The entry or concept this belongs to"),
              if_updated_at: str = StaleOpt, as_json: bool = JsonOpt) -> None:
    """The creator adds an entry in their own words. It is confirmed."""
    _entry_command("mb brief set", project, as_json, lambda conn, p: service.set_entry(
        conn, p, ACTOR(), section, text, kind, aspect, about, if_updated_at), "added")


@brief_app.command("edit")
def brief_edit(project: str = ProjectOpt, entry: str = EntryOpt, text: str = typer.Option(..., "--text"),
               if_updated_at: str = StaleOpt, as_json: bool = JsonOpt) -> None:
    """The creator rewrites an entry. It becomes confirmed."""
    _entry_command("mb brief edit", project, as_json, lambda conn, p: service.edit_entry(
        conn, p, ACTOR(), entry, text, if_updated_at), "rewritten")


@brief_app.command("confirm")
def brief_confirm(project: str = ProjectOpt, entry: str = EntryOpt,
                  kind: str = typer.Option(None, "--kind", help="Accept it as this boundary kind instead"),
                  if_updated_at: str = StaleOpt, as_json: bool = JsonOpt) -> None:
    """The creator accepts an inferred or recommended entry. Run only when the creator said so, naming the entry."""
    _entry_command("mb brief confirm", project, as_json, lambda conn, p: service.confirm_entry(
        conn, p, ACTOR(), entry, kind, if_updated_at), "confirmed")


@brief_app.command("reject")
def brief_reject(project: str = ProjectOpt, entry: str = EntryOpt, reason: str = typer.Option("", "--reason"),
                 if_updated_at: str = StaleOpt, as_json: bool = JsonOpt) -> None:
    """The creator rejects an entry. It is kept as rejected, with the reason."""
    _entry_command("mb brief reject", project, as_json, lambda conn, p: service.reject_entry(
        conn, p, ACTOR(), entry, reason, if_updated_at), "rejected")


@brief_app.command("resolve")
def brief_resolve(project: str = ProjectOpt, entry: str = EntryOpt,
                  by: str = typer.Option(None, "--by", help="The entry that answers the question"),
                  if_updated_at: str = StaleOpt, as_json: bool = JsonOpt) -> None:
    """The creator closes an open question."""
    _entry_command("mb brief resolve", project, as_json, lambda conn, p: service.resolve_question(
        conn, p, ACTOR(), entry, by, if_updated_at), "resolved")


@brief_app.command("remove")
def brief_remove(project: str = ProjectOpt, entry: str = EntryOpt, if_updated_at: str = StaleOpt,
                 as_json: bool = JsonOpt) -> None:
    """Remove an entry from the open draft."""

    def go(conn, r):
        p = projects.get(conn, project)
        r.project = p["id"]
        r.data = service.remove_entry(conn, p, ACTOR(), entry, if_updated_at)
        r.verified.append(f"removed {r.data['section']} entry {entry} from version {r.data['version']}")

    run("mb brief remove", as_json, go)


@brief_app.command("show")
def brief_show(project: str = ProjectOpt, version: int = typer.Option(None, "--version"),
               pending: bool = typer.Option(False, "--pending", help="The open draft or revision"),
               markdown: bool = typer.Option(False, "--markdown", help="Readable text instead of the structure"),
               as_json: bool = JsonOpt) -> None:
    """The approved brief (or a version, or the pending one)."""

    def go(conn, r):
        p = projects.get(conn, project)
        r.project = p["id"]
        r.data = service.show(conn, p, version, pending, markdown)
        if r.data["status"] != "approved":
            r.not_verified.append(f"version {r.data['version']} is {r.data['status']}; only an approved brief is "
                                  "handed to the crew")
        r.not_verified.append(NOT_FACTS)

    run("mb brief show", as_json, go)


@brief_app.command("check")
def brief_check(project: str = ProjectOpt, as_json: bool = JsonOpt) -> None:
    """What blocks approval, every unconfirmed entry and every open question."""

    def go(conn, r):
        p = projects.get(conn, project)
        r.project = p["id"]
        r.data = service.check(conn, p)
        r.verified.append(f"version {r.data['version']} checked for structure and for what approval needs")
        r.not_verified += [f"blocks approval: {e}" for e in r.data["errors"]] + _open_lines(r.data)
        r.not_verified.append("whether the brief is true to the song and worth making: that is the creator's call")

    run("mb brief check", as_json, go)


@brief_app.command("submit")
def brief_submit(project: str = ProjectOpt, as_json: bool = JsonOpt) -> None:
    """Send the open draft for the creator's review."""

    def go(conn, r):
        p = projects.get(conn, project)
        r.project = p["id"]
        r.data = service.submit(conn, p, ACTOR())
        r.verified.append(f"version {r.data['version']} is awaiting review")
        r.not_verified += [f"blocks approval: {e}" for e in r.data["errors"]] + _open_lines(r.data)

    run("mb brief submit", as_json, go)


@brief_app.command("send-back")
def brief_send_back(project: str = ProjectOpt, note: str = typer.Option(..., "--note", help="What to change"),
                    as_json: bool = JsonOpt) -> None:
    """Send the version under review back to draft with the reason."""

    def go(conn, r):
        p = projects.get(conn, project)
        r.project = p["id"]
        r.data = service.send_back(conn, p, note, ACTOR())
        r.verified.append(f"version {r.data['version']} sent back to draft")

    run("mb brief send-back", as_json, go)


def approve_brief(conn, r, project: str, via: str | None) -> None:
    p = projects.get(conn, project)
    r.project = p["id"]
    res = service.approve(conn, p, via or ACTOR(), ACTOR())
    r.data = res
    r.verified.append(f"creative brief version {res['version']} approved"
                      + (f"; version {res['superseded']} superseded" if res["superseded"] else ""))
    c = res["changes"]["counts"]
    r.verified.append(f"changes from the previous version: {c['added']} added, {c['removed']} removed, "
                      f"{c['changed']} changed")
    r.verified.append("approval changed no entry's provenance")
    r.not_verified += _open_lines(res)
    b = res["bible"]
    if b:
        r.not_verified.append(
            f"art direction version {b['version']} was built on "
            + (f"brief version {b['brief_version']}" if b["brief_version"] else "no brief")
            + (f"; its identity drew from sections that changed: {', '.join(b['changed_sections'])}"
               if b["changed_sections"] else "")
            + ". Nothing in the Bible, the board or any asset was changed; the creator decides whether to revise it")
    r.not_verified += critique.open_for_gate(conn, p["id"], "brief")


@brief_app.command("approve")
def brief_approve(project: str = ProjectOpt, via: str = typer.Option(None, "--via"), as_json: bool = JsonOpt) -> None:
    """The creator approves the open version. Run only after the creator says yes."""
    run("mb brief approve", as_json, lambda conn, r: approve_brief(conn, r, project, via))


@brief_app.command("history")
def brief_history(project: str = ProjectOpt, as_json: bool = JsonOpt) -> None:
    """Every version with its status and approval."""

    def go(conn, r):
        p = projects.get(conn, project)
        r.project = p["id"]
        r.data = {"versions": service.history(conn, p["id"])}

    run("mb brief history", as_json, go)


@brief_app.command("diff")
def brief_diff(project: str = ProjectOpt, from_version: int = typer.Option(None, "--from"),
               to_version: int = typer.Option(None, "--to"), as_json: bool = JsonOpt) -> None:
    """What changed between two versions: entries added, removed and changed, by section."""

    def go(conn, r):
        p = projects.get(conn, project)
        r.project = p["id"]
        r.data = service.diff(conn, p["id"], from_version, to_version)
        r.verified.append("entries matched by id; provenance, kind and section changes are included")

    run("mb brief diff", as_json, go)


@brief_app.command("discard")
def brief_discard(project: str = ProjectOpt, as_json: bool = JsonOpt) -> None:
    """Delete the open draft or revision. Approved versions and the conversation are kept."""

    def go(conn, r):
        p = projects.get(conn, project)
        r.project = p["id"]
        r.data = service.discard(conn, p, ACTOR())
        r.verified.append(f"open version {r.data['discarded']} deleted"
                          + (f"; approved version {r.data['approved']} stays in force" if r.data["approved"]
                             else "; the project has no brief now and drafts as it did before"))

    run("mb brief discard", as_json, go)


@brief_app.command("export")
def brief_export(project: str = ProjectOpt, out: Path = typer.Option(..., "--out"),
                 markdown: bool = typer.Option(False, "--markdown"), as_json: bool = JsonOpt) -> None:
    """Write the brief to a file (the approved version, else the open one)."""

    def go(conn, r):
        p = projects.get(conn, project)
        r.project = p["id"]
        r.data = {"file": str(service.export(conn, p, out, markdown))}
        r.verified.append("written from the database")

    run("mb brief export", as_json, go)


# --- source material -----------------------------------------------------------------------------------------

ref_app = typer.Typer(no_args_is_help=True, help="References: images, notes and links the creator supplies")
brief_app.add_typer(ref_app, name="ref")

NOT_MEANING = "what the song means or how it is structured: nothing here is an interpretation"


@brief_app.command("sources")
def brief_sources(project: str = ProjectOpt, as_json: bool = JsonOpt) -> None:
    """What was supplied and what was measured, kept apart. Never an interpretation."""

    def go(conn, r):
        p = projects.get(conn, project)
        r.project = p["id"]
        r.data = sources.gather(conn, p, service.references(conn, p))
        r.verified.append(f"{len(r.data['measured'])} measured and {len(r.data['derived'])} derived values read "
                          "from the stored song analysis")
        r.not_verified += [NOT_MEANING] + [f"not measured: {x}" for x in r.data["not_measured"]]

    run("mb brief sources", as_json, go)


@ref_app.command("add")
def ref_add(project: str = ProjectOpt, file: Path = typer.Option(None, "--file", help="A reference image"),
            note: str = typer.Option(None, "--note"), link: str = typer.Option(None, "--link"),
            about: str = typer.Option(None, "--about", help="The creator's note about this reference"),
            as_json: bool = JsonOpt) -> None:
    """Add a reference. An image is copied into the project folder; only the note about it can reach a model."""

    def go(conn, r):
        p = projects.get(conn, project)
        r.project = p["id"]
        r.data = service.add_reference(conn, p, ACTOR(), file, note, link, about)
        ref = r.data["reference"]
        r.verified.append(f"{ref['kind']} reference {ref['id']} added to version {r.data['version']}")
        if ref["kind"] == "image":
            r.not_verified.append("the image is never given to a model; add --about so its note can be")

    run("mb brief ref add", as_json, go)


@ref_app.command("list")
def ref_list(project: str = ProjectOpt, as_json: bool = JsonOpt) -> None:
    """The brief's references."""

    def go(conn, r):
        p = projects.get(conn, project)
        r.project = p["id"]
        r.data = {"references": service.references(conn, p)}

    run("mb brief ref list", as_json, go)


@ref_app.command("remove")
def ref_remove(project: str = ProjectOpt, ref_id: str = typer.Option(..., "--id"), as_json: bool = JsonOpt) -> None:
    """Remove a reference from the open draft."""

    def go(conn, r):
        p = projects.get(conn, project)
        r.project = p["id"]
        r.data = service.remove_reference(conn, p, ACTOR(), ref_id)
        r.verified.append(f"reference {ref_id} removed from version {r.data['version']}")
        if r.data["file_kept"]:
            r.not_verified.append("its image stays in the project folder: an earlier version of the brief lists it")

    run("mb brief ref remove", as_json, go)


# --- the conversation ----------------------------------------------------------------------------------------

@brief_app.command("context")
def brief_context(project: str = ProjectOpt, as_json: bool = JsonOpt) -> None:
    """State for a development partner: brief, coverage, recent turns, sources. Refuses without consent."""

    def go(conn, r):
        p = projects.get(conn, project)
        r.project = p["id"]
        st = assist.require(conn, p, "brief")
        row = store.open_version(conn, p["id"]) or store.approved(conn, p["id"])
        if not row:
            raise MbError("NOT_FOUND", "this project has no creative brief", hint=f"mb brief start -p {p['id']}")
        body = store.body(row) or {}
        cov = coverage.compute(conn, p["id"], body)
        r.data = assist.scrub_obj({
            "brief": {**service.summary(row), "body": assist.brief_for_handoff(body)}, "coverage": cov,
            "turns": turns.listing(conn, p["id"], turns.RECENT),
            "sources": sources.gather(conn, p, service.references(conn, p)), "assist": st,
            "pending_turn": turns.pending(conn, p["id"]), "ready_for_concepts": cov["ready_for_concepts"],
            "missing": cov["missing"], **assist.sends("brief")}, p)
        r.verified.append("consent is active; text and numbers only")
        r.not_verified += [NOT_FACTS, NOT_MEANING]

    run("mb brief context", as_json, go)


@brief_app.command("turn")
def brief_turn(project: str = ProjectOpt, text: str = typer.Option(None, "--text", help="The creator's message"),
               topic: str = typer.Option(None, "--topic", help=", ".join(turns.TOPICS)),
               skip: bool = typer.Option(False, "--skip", help="Skip a question of the last Motionboard turn"),
               question: int = typer.Option(1, "--question", help="Which question to skip (1 or 2)"),
               leave_open: bool = typer.Option(False, "--leave-open", help="Leave it open; it may be asked again"),
               as_json: bool = JsonOpt) -> None:
    """Store the creator's message, or their choice to skip a question. Needs no consent: it calls no model."""

    def go(conn, r):
        p = projects.get(conn, project)
        r.project = p["id"]
        if skip or leave_open:
            if text:
                raise MbError("INVALID_INPUT", "give --text or --skip, not both")
            r.data = turns.skip(conn, p, question, leave_open, ACTOR())
            r.verified.append(f"question {question} is now outstanding question {r.data['entry']['id']} in the "
                              "brief, and stays there until the creator resolves it")
        else:
            if not text:
                raise MbError("INVALID_INPUT", "give --text, or --skip")
            r.data = {"turn": turns.say(conn, p, text, topic, ACTOR())}
            r.verified.append(f"turn {r.data['turn']['seq']} stored; it is waiting for a reply")
        r.not_verified.append("no model was called")

    run("mb brief turn", as_json, go)


KINDS = ("discover", "concepts", "combine", "challenge")


def _ids(value: str | None) -> list[str]:
    return [x.strip() for x in (value or "").split(",") if x.strip()]


@brief_app.command("emotion")
def brief_emotion(project: str = ProjectOpt, file: Path = typer.Option(..., "--file", help="start, stages, "
                  "resolution, aftertaste as JSON"), if_updated_at: str = StaleOpt, as_json: bool = JsonOpt) -> None:
    """The creator sets the emotional architecture: start, ordered stages, one peak, resolution, aftertaste."""

    def go(conn, r):
        import json

        p = projects.get(conn, project)
        r.project = p["id"]
        try:
            arc = json.loads(Path(file).expanduser().read_text())
        except (OSError, json.JSONDecodeError) as e:
            raise MbError("INVALID_INPUT", f"cannot read {file}: {e}") from e
        r.data = service.set_emotion(conn, p, ACTOR(), arc, if_updated_at)
        em = r.data["emotion"]
        r.verified.append(f"emotional architecture stored as the creator's: {len(em.get('stages', []))} stages"
                          + (", one peak" if any(s.get("peak") for s in em.get("stages", [])) else ", no peak marked"))
        if r.data["single_mood"]:
            r.not_verified.append("one mood is a starting state, not an emotional architecture: it is stored as "
                                  "the start, and where it turns, peaks and ends is an open question in the brief")
        r.not_verified.append("stage times are the creator's choice; they are not measured from the song")

    run("mb brief emotion", as_json, go)


@brief_app.command("prompt")
def brief_prompt(project: str = ProjectOpt, kind: str = typer.Option(..., "--kind", help=", ".join(KINDS)),
                 concepts: str = typer.Option(None, "--concepts", help="combine: A,B to combine; one for alternatives"),
                 about: str = typer.Option(None, "--about", help="challenge: an entry or a concept"),
                 force: bool = typer.Option(False, "--force", help="concepts: explore although discovery is thin, "
                                            "on the creator's explicit choice"),
                 as_json: bool = JsonOpt) -> None:
    """The prompt and reply shape for one model call. Writes nothing. Refuses without consent."""

    def go(conn, r):
        p = projects.get(conn, project)
        r.project = p["id"]
        if kind not in KINDS:
            raise MbError("INVALID_INPUT", f"--kind must be one of {', '.join(KINDS)}")
        r.data = {"discover": lambda: prompts.discover(conn, p),
                  "concepts": lambda: prompts.explore(conn, p, force),
                  "combine": lambda: prompts.combine(conn, p, _ids(concepts)),
                  "challenge": lambda: prompts.challenge(conn, p, about)}[kind]()
        if r.data.get("forced"):
            r.not_verified.append("discovery is thin (" + "; ".join(r.data["missing"]) + "): exploring on the "
                                  "creator's choice")
        r.verified.append("consent is active; the prompt holds text and numbers only and nothing was written")
        r.not_verified.append("the prompt was not sent anywhere: the surface that calls the model does that, with "
                              "no tools")

    run("mb brief prompt", as_json, go)


@brief_app.command("ingest")
def brief_ingest(project: str = ProjectOpt, kind: str = typer.Option(..., "--kind", help=", ".join(KINDS)),
                 file: Path = typer.Option(..., "--file", help="The model's reply"),
                 reply_to: int = typer.Option(None, "--reply-to", help="discover: the creator turn this answers"),
                 concepts: str = typer.Option(None, "--concepts", help="combine: the directions it was made from"),
                 about: str = typer.Option(None, "--about", help="challenge: the entry or concept challenged"),
                 model_name: str = typer.Option(None, "--model", help="Which model replied"),
                 as_json: bool = JsonOpt) -> None:
    """Validate a model's reply and store it. It can only add readings and suggestions, never a confirmed entry."""

    def go(conn, r):
        p = projects.get(conn, project)
        r.project = p["id"]
        if kind not in KINDS:
            raise MbError("INVALID_INPUT", f"--kind must be one of {', '.join(KINDS)}")
        by = f"reply by {model_name or 'an unnamed model'}; its quality was not checked"
        if kind in ("concepts", "combine"):
            from motionboard.briefing import concepts as concepts_mod

            res = ingest.explored(conn, p, ingest.read_reply(file), model_name, ACTOR(),
                                  _ids(concepts) if kind == "combine" else None)
            r.data = {**res, "downgraded": [], "refused": []}
            r.verified.append(f"{len(res['concepts'])} direction(s) stored as explored; none is selected and no "
                              "shot was drafted")
            if res["set"]["recommendation"]:
                r.verified.append("the Director's Recommendation is stored as proposed; agreeing with it selects "
                                  "nothing (mb concepts select is the creator's act)")
            r.not_verified += res["set"]["notes"] + [concepts_mod.NOT_VERIFIED, by]
            return
        if kind == "challenge":
            res = ingest.challenge(conn, p, ingest.read_reply(file), about, model_name, ACTOR())
            r.data = {**res, "downgraded": [], "refused": []}
            r.verified.append(f"{res['critique']['verdict']} challenge stored as a review of the {res['stage']} with "
                              f"{len(res['critique']['findings'])} findings; no entry and no concept was changed")
            r.not_verified += ["a challenge is a model's argument for the creator to weigh, not a verified fault", by]
            return
        res = ingest.discover(conn, p, ingest.read_reply(file), reply_to, model_name, ACTOR())
        r.data = res
        r.verified.append(f"turn {res['turn']['seq']} stored as the reply to turn {res['turn']['reply_to']}, with "
                          f"{len(res['stored'])} proposals, none of them confirmed")
        r.not_verified += [f"downgraded: \"{d['text']}\" claimed {d['claimed']}, stored as {d['stored_as']}"
                           for d in res["downgraded"]]
        r.not_verified += [f"refused: {x.get('reason')}" + (f" ({x['topic']})" if x.get("topic") else "")
                           for x in res["refused"]]
        r.not_verified += [f"a reading of the song's structure, not a measurement: \"{s['said']}\""
                           for s in res["readings"]]
        r.not_verified.append(f"reply by {model_name or 'an unnamed model'}; its quality was not checked. {NOT_FACTS}")

    run("mb brief ingest", as_json, go)


# --- the creator's idea, and suggestions the creator asks for ---------------------------------------------------

@brief_app.command("idea")
def brief_idea(project: str = ProjectOpt, text: str = typer.Option(..., "--text", help="The idea, in the creator's "
               "words (empty clears it)"), if_updated_at: str = StaleOpt, as_json: bool = JsonOpt) -> None:
    """The creator sets the project's idea. The project and the brief identity change together; an approved brief
    gets a revision."""

    def go(conn, r):
        p = projects.get(conn, project)
        r.project = p["id"]
        r.data = service.set_idea(conn, p, ACTOR(), text, if_updated_at)
        r.verified.append("project idea saved" + (f" and copied into brief version {r.data['brief']['version']} "
                          f"({r.data['brief']['status']})" if r.data["brief"] else "; the project has no brief"))
        if r.data["brief"]:
            r.verified.append(f"{service.MD_NAME} regenerated in the project folder")

    run("mb brief idea", as_json, go)


SUGGEST_FOR = ("field", "idea", "emotion")


@brief_app.command("suggest")
def brief_suggest(project: str = ProjectOpt,
                  for_: str = typer.Option(..., "--for", help=", ".join(SUGGEST_FOR)),
                  section: str = typer.Option(None, "--section", help="field: " + ", ".join(prompts.FIELD_SECTIONS)),
                  kind: str = typer.Option(None, "--kind", help="field: the entry kind the creator selected"),
                  aspect: str = typer.Option(None, "--aspect", help="field: the aspect the creator selected"),
                  draft: str = typer.Option(None, "--draft", help="field or idea: the creator's unsaved text"),
                  reply: Path = typer.Option(None, "--reply", help="Check this model reply instead of building the "
                                             "prompt"),
                  as_json: bool = JsonOpt) -> None:
    """A suggestion the creator asked for: the prompt for one call, or (with --reply) the checked suggestion.
    Writes nothing either way. Refuses without consent."""

    def go(conn, r):
        from motionboard.briefing import preview

        p = projects.get(conn, project)
        r.project = p["id"]
        if for_ not in SUGGEST_FOR:
            raise MbError("INVALID_INPUT", f"--for must be one of {', '.join(SUGGEST_FOR)}")
        if for_ != "field" and (section or kind or aspect):
            raise MbError("INVALID_INPUT", "--section, --kind and --aspect are for --for field")
        if for_ == "emotion" and draft is not None:
            raise MbError("INVALID_INPUT", "--draft is for --for field or --for idea")
        made = {"field": lambda: prompts.field_suggestion(conn, p, section or "", kind, aspect, draft),
                "idea": lambda: prompts.idea_suggestion(conn, p, draft),
                "emotion": lambda: prompts.emotion_suggestion(conn, p)}[for_]()
        if reply is None:
            r.data = made
            r.verified.append("consent is active; the prompt holds text and numbers only and nothing was written")
            r.not_verified.append("the prompt was not sent anywhere: the surface that calls the model does that, "
                                  "with no tools")
            return
        answer = ingest.read_reply(reply)
        r.data = {"field": lambda: preview.field(conn, p, answer, made["section"], made["field_kind"],
                                                 made["aspect"]),
                  "idea": lambda: preview.idea(conn, p, answer, made["original"]),
                  "emotion": lambda: preview.emotion(conn, p, answer, made["segment_s"])}[for_]()
        r.verified.append("the reply has the suggestion shape; nothing was stored: no entry, no version, no turn")
        r.not_verified.append("a suggestion is a model's proposal for the creator to edit, use or discard; its "
                              "quality was not checked")
        if for_ == "emotion" and r.data["times"]:
            r.not_verified.append(f"stage times are {preview.TIMING}")
        if for_ == "emotion" and r.data["dropped_times"]:
            r.not_verified.append("times outside the segment were left out for stage(s) "
                                  + ", ".join(map(str, r.data["dropped_times"])))

    run("mb brief suggest", as_json, go)
