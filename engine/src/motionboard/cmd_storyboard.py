"""Storyboard stage commands: project, analyze, concepts, modes, draft, shot, sheet, approve, export, import."""

import json
from pathlib import Path

import typer

from motionboard import checks, projects
from motionboard.audio import align as align_mod
from motionboard.audio import analyze as analyze_mod
from motionboard.audio import segment as segment_mod
from motionboard.backends import registry
from motionboard.cli import JsonOpt, app, run
from motionboard.config import ACTOR
from motionboard.db import repo
from motionboard.report import MbError
from motionboard.storyboard import board, contact_sheet, export_docs, io_json, templates
from motionboard.storyboard import draft as draft_mod

project_app = typer.Typer(no_args_is_help=True, help="Projects")
concepts_app = typer.Typer(no_args_is_help=True, help="Brainstorm concepts")
shot_app = typer.Typer(no_args_is_help=True, help="Edit shots")
app.add_typer(project_app, name="project")
app.add_typer(concepts_app, name="concepts")
app.add_typer(shot_app, name="shot")

ProjectOpt = typer.Option(..., "--project", "-p", help="Project id (or its last characters)")


def _shot_summary(s: dict) -> dict:
    return {k: s[k] for k in ("id", "ord", "start", "end", "frames", "lyric", "visual", "action", "camera",
                              "has_figure", "lip_sync", "state")}


@project_app.command("new")
def project_new(
    title: str = typer.Option(..., "--title"),
    song: Path = typer.Option(None, "--song", help="Audio file (wav, mp3, m4a)"),
    lyrics_file: Path = typer.Option(None, "--lyrics-file"),
    idea: str = typer.Option("", "--idea"),
    aspect: str = typer.Option("9:16", "--aspect", help="9:16 or 16:9"),
    look: str = typer.Option("stylized", "--look", help="stylized or realistic"),
    as_json: bool = JsonOpt,
) -> None:
    """Create a project folder and record."""

    def go(conn, r):
        lyrics = lyrics_file.read_text() if lyrics_file else ""
        p = projects.create(conn, title, song, lyrics, idea, aspect, look)
        r.project = p["id"]
        r.data = {"id": p["id"], "folder": p["folder"], "song": p["song_path"], "aspect": aspect, "look": look}
        r.verified.append("project folder created with audio, plates, clips, out, logs")
        if not lyrics:
            r.not_verified.append("no lyrics given; timing will use the beat grid only")
        r.next = f"mb analyze --project {p['id']}"

    run("mb project new", as_json, go)


@project_app.command("set")
def project_set(project: str = ProjectOpt,
                look: str = typer.Option(..., "--look", help="stylized or realistic"),
                as_json: bool = JsonOpt) -> None:
    """Change the project's look between stylized and realistic people. The synthetic-people label follows."""

    def go(conn, r):
        p = projects.get(conn, project)
        r.project = p["id"]
        r.data = projects.set_look(conn, p, look, ACTOR())
        r.verified.append(f"look is now {look} (was {r.data['previous']})")
        r.verified.append("altered or synthetic content label: "
                          + ("yes, realistic people" if r.data["synthetic_people"] else "no realistic people"))
        if not r.data["visual_look"]:
            r.not_verified.append("no storyboard yet: the label is set again when the board is drafted")

    run("mb project set", as_json, go)


@project_app.command("list")
def project_list(as_json: bool = JsonOpt) -> None:
    """List projects, newest first."""

    def go(conn, r):
        rows = conn.execute("SELECT id, title, aspect, mode, visual_look, folder, updated_at FROM project "
                            "ORDER BY updated_at DESC").fetchall()
        r.data = {"projects": [dict(x) for x in rows]}

    run("mb project list", as_json, go)


@app.command()
def analyze(
    project: str = ProjectOpt,
    start: float = typer.Option(None, "--start", help="Segment start in the song (seconds)"),
    end: float = typer.Option(None, "--end", help="Segment end in the song (seconds)"),
    target: float = typer.Option(segment_mod.DEFAULT_TARGET, "--target", help="Auto segment length (seconds)"),
    as_json: bool = JsonOpt,
) -> None:
    """Pick and cut the song segment, then measure tempo, beats, loudness and sung lines."""

    def go(conn, r):
        p = projects.get(conn, project)
        r.project = p["id"]
        if not p["song_path"]:
            raise MbError("INVALID_INPUT", "project has no song", hint="create it with --song")
        src = Path(p["song_path"])
        if start is not None and end is not None:
            s, e, how = start, end, "given"
        else:
            s, e = segment_mod.auto_pick(src, target)
            how = "whole song" if e - s < target - 0.5 else "auto (loudest sustained window, beat aligned)"
        seg = projects.segment_audio(p)
        segment_mod.cut(src, seg, s, e)
        a = analyze_mod.analyze(seg)
        lines, verified = align_mod.align(seg, p["lyrics"], a.duration, a.beats)
        with repo.tx(conn):
            conn.execute("DELETE FROM song_analysis WHERE project_id = ?", (p["id"],))
            repo.insert(conn, "song_analysis", {
                "project_id": p["id"], "tempo_bpm": a.tempo_bpm, "beats": a.beats,
                "lines": [vars(x) for x in lines], "loudness": a.loudness, "waveform_peaks": a.peaks,
                "verified_vocal_alignment": verified}, ACTOR(), key="project_id")
            projects.touch(conn, p["id"], ACTOR(), segment_start=s, segment_end=round(s + a.duration, 3))
        r.data = {"segment": {"start": s, "end": round(s + a.duration, 3), "how": how},
                  "duration": a.duration, "tempo_bpm": a.tempo_bpm, "beats": len(a.beats), "lines": len(lines),
                  "segment_audio": str(seg)}
        r.verified += [f"segment cut to {seg.name} ({a.duration:.2f} s)", f"{len(a.beats)} beats measured"]
        if lines:
            (r.verified if verified else r.not_verified).append(
                "sung lines aligned to the voice" if verified else
                "sung lines spread on the beat grid, not matched to the voice (install the align extra for "
                "voice alignment)")
        r.next = f"mb modes, then mb draft --project {p['id']} --mode <mode> --look <look>"

    run("mb analyze", as_json, go)


@concepts_app.command("add")
def concepts_add(project: str = ProjectOpt, file: Path = typer.Option(..., "--file"), as_json: bool = JsonOpt):
    """Store brainstorm concepts written by Claude (JSON list of title, premise, hero_image_idea, sample_shots)."""

    def go(conn, r):
        p = projects.get(conn, project)
        r.project = p["id"]
        cs = board.add_concepts(conn, p["id"], file, ACTOR())
        r.data = {"concepts": [{k: c[k] for k in ("id", "title", "premise")} for c in cs]}
        r.next = f"mb concepts choose --project {p['id']} --concept <id>"

    run("mb concepts add", as_json, go)


@concepts_app.command("prompt")
def concepts_prompt(project: str = ProjectOpt, mood: str = typer.Option("", "--mood"),
                    world: str = typer.Option("", "--world"), characters: str = typer.Option("", "--characters"),
                    look: str = typer.Option("", "--look"), as_json: bool = JsonOpt):
    """The Quick Start prompt (three concepts with shot lists). Writes nothing. Refuses without consent."""

    def go(conn, r):
        from motionboard.briefing import prompts

        p = projects.get(conn, project)
        r.project = p["id"]
        r.data = prompts.quick_start(conn, p, {"mood": mood, "world": world, "characters": characters, "look": look})
        r.verified.append("consent is active; the prompt holds text and numbers only and nothing was written")
        r.not_verified.append("the reply is stored with mb concepts add; its quality is not checked")

    run("mb concepts prompt", as_json, go)


@concepts_app.command("choose")
def concepts_choose(project: str = ProjectOpt, concept: str = typer.Option(..., "--concept"),
                    as_json: bool = JsonOpt):
    """Mark one concept as chosen."""

    def go(conn, r):
        p = projects.get(conn, project)
        r.project = p["id"]
        c = board.choose_concept(conn, p["id"], concept, ACTOR())
        r.data = {"chosen": c["title"]}

    run("mb concepts choose", as_json, go)


@concepts_app.command("select")
def concepts_select(project: str = ProjectOpt, concept: str = typer.Option(..., "--concept"),
                    as_json: bool = JsonOpt):
    """The creator selects the direction. Run only when the creator said so, naming the direction."""

    def go(conn, r):
        from motionboard.briefing import store as brief_store

        p = projects.get(conn, project)
        r.project = p["id"]
        c = board.choose_concept(conn, p["id"], concept, ACTOR())
        r.data = {"chosen": c["title"], "id": c["id"], "status": c["status"]}
        r.verified.append(f"\"{c['title']}\" is the selected direction")
        open_ = brief_store.open_version(conn, p["id"])
        if open_:
            r.data["brief_version"] = open_["version"]
            r.verified.append(f"recorded in creative brief version {open_['version']} ({open_['status']})")
            if brief_store.approved(conn, p["id"]):
                r.not_verified.append("the approved brief keeps its direction until the creator approves this "
                                      "revision")

    run("mb concepts select", as_json, go)


@concepts_app.command("list")
def concepts_list(project: str = ProjectOpt, set_id: str = typer.Option(None, "--set"),
                  status: str = typer.Option(None, "--status"), as_json: bool = JsonOpt):
    """Concepts with status, origin, parents and set, and each set's check and recommendation."""

    def go(conn, r):
        from motionboard.briefing import concepts

        p = projects.get(conn, project)
        r.project = p["id"]
        r.data = {"concepts": concepts.listing(conn, p["id"], set_id, status), "sets": concepts.sets(conn, p["id"])}
        r.not_verified.append(concepts.NOT_VERIFIED)

    run("mb concepts list", as_json, go)


@concepts_app.command("show")
def concepts_show(project: str = ProjectOpt, concept: str = typer.Option(..., "--concept"), as_json: bool = JsonOpt):
    """One concept in full."""

    def go(conn, r):
        from motionboard.briefing import concepts

        p = projects.get(conn, project)
        r.project = p["id"]
        r.data = {"concept": concepts.out(concepts.get(conn, p["id"], concept))}

    run("mb concepts show", as_json, go)


@concepts_app.command("status")
def concepts_status(project: str = ProjectOpt, concept: str = typer.Option(..., "--concept"),
                    to: str = typer.Option(..., "--to", help="shortlisted, rejected or explored"),
                    reason: str = typer.Option("", "--reason"), as_json: bool = JsonOpt):
    """The creator sorts a concept. A direction is selected only with mb concepts select."""

    def go(conn, r):
        from motionboard.briefing import concepts

        p = projects.get(conn, project)
        r.project = p["id"]
        r.data = concepts.set_status(conn, p, concept, to, reason, ACTOR())
        r.verified.append(f"\"{r.data['concept']['title']}\" is {to}")
        if r.data["selection_cleared"]:
            r.not_verified.append("it was the selected direction: the project has no selected direction now"
                                  + (", and the brief holds that as an open question" if r.data["open_question"]
                                     else ""))

    run("mb concepts status", as_json, go)


@concepts_app.command("recommendation")
def concepts_recommendation(project: str = ProjectOpt, set_id: str = typer.Option(..., "--set"),
                            accept: bool = typer.Option(False, "--accept"),
                            reject: bool = typer.Option(False, "--reject"),
                            reason: str = typer.Option("", "--reason"), as_json: bool = JsonOpt):
    """The creator's answer to the Director's Recommendation. Agreeing with it selects nothing."""

    def go(conn, r):
        from motionboard.briefing import concepts

        if accept == reject:
            raise MbError("INVALID_INPUT", "give --accept or --reject")
        p = projects.get(conn, project)
        r.project = p["id"]
        r.data = {"set": concepts.answer_recommendation(conn, p, set_id, accept, reason, ACTOR())}
        r.verified.append(f"recommendation {r.data['set']['recommendation_state']}")
        r.not_verified.append("no direction was selected by this: mb concepts select is a separate act")

    run("mb concepts recommendation", as_json, go)


@app.command()
def modes(as_json: bool = JsonOpt) -> None:
    """List story modes (with their animation packs) and looks."""

    def go(conn, r):
        r.data = {
            "modes": [{"slug": m.slug, "name": m.name, "summary": m.summary, "animation": m.animation,
                       "lip_sync": m.lip_sync, "source": m.source} for m in templates.list_modes(conn)],
            "looks": [{"slug": lk.slug, "name": lk.name, "summary": lk.summary, "source": lk.source}
                      for lk in templates.list_looks(conn)],
        }

    run("mb modes", as_json, go)


@app.command()
def draft(
    project: str = ProjectOpt,
    mode: str = typer.Option(..., "--mode"),
    look: str = typer.Option(..., "--look"),
    shots_file: Path = typer.Option(None, "--shots-file", help="Claude-written shot ideas (visual, action, camera)"),
    replace: bool = typer.Option(False, "--replace", help="Replace existing shots"),
    as_json: bool = JsonOpt,
) -> None:
    """Build the timed shot list from a mode plus look (and optional shot ideas)."""

    def go(conn, r):
        p = projects.get(conn, project)
        r.project = p["id"]
        a = repo.get(conn, "song_analysis", p["id"], key="project_id")
        if not a or p["segment_end"] is None:
            raise MbError("INVALID_INPUT", "song not analysed yet", hint=f"mb analyze --project {p['id']}")
        from motionboard.briefing import store as brief_store

        problem = brief_store.gate_problem(conn, p["id"])
        if problem:  # only a project that has a brief; a project without one drafts as it always did
            raise MbError("GATE_NOT_APPROVED", "this project has a creative brief that is not approved yet; the "
                          "storyboard waits for it", hint=f"{problem}. mb brief check -p {p['id']} shows what is "
                          f"missing; mb brief discard -p {p['id']} drops the draft brief and drafts without one")
        if board.approvals(conn, p["id"])["storyboard"]:
            raise MbError("INVALID_INPUT", "storyboard is approved; revoke it before redrafting",
                          hint=f"mb approve --project {p['id']} --stage storyboard --revoke")
        m, lk = templates.get_mode(mode, conn), templates.get_look(look, conn)
        ideas = draft_mod.load_shot_ideas(shots_file)
        b = registry.get(p["video_backend"])
        shots = draft_mod.draft(conn, p, m, lk, b, {"beats": json.loads(a["beats"]), "lines": json.loads(a["lines"])},
                                ideas, ACTOR(), replace)
        r.data = {"mode": m.slug, "look": lk.slug, "animation": m.animation, "shots": len(shots),
                  "list": [_shot_summary(s) for s in shots]}
        r.verified.append("shots tile the segment with no gaps or overlaps")
        r.verified.append(f"frames rounded up to the {b.name} frame rule")
        r.not_verified += board.sung_line_warnings(conn, p) + board.literal_warnings(conn, p)
        authored = [f"shot {s['ord']} {part}" for s in shots for part in ("plate", "motion") if s[f"{part}_authored"]]
        if authored:
            r.data["authored_prompts"] = authored
            r.verified.append(f"{len(authored)} prompt(s) from the shots file kept as authored overrides: "
                              + ", ".join(authored))
        r.not_verified += board.grammar_warnings(conn, p, lk)
        r.not_verified += checks.action_lint(shots, lk.realistic or p["look"] == "realistic")
        if ideas and all(i.get("seconds") for i in ideas):
            r.verified.append("shot lengths from the shots file, cuts snapped to the nearest beat")
        if ideas and len(ideas) != len(shots):
            r.not_verified.append(f"{len(ideas)} shot ideas for {len(shots)} timed shots; extra shots use the "
                                  "mode pattern")
        r.next = f"mb sheet --project {p['id']} --kind storyboard"

    run("mb draft", as_json, go)


def _look(conn, p):
    return templates.get_look(p["visual_look"], conn) if p.get("visual_look") else None


@shot_app.command("set")
def shot_set(
    project: str = ProjectOpt,
    shot: int = typer.Option(..., "--shot", help="Shot number"),
    field: str = typer.Option(..., "--field"),
    value: str = typer.Option(..., "--value"),
    as_json: bool = JsonOpt,
) -> None:
    """Edit one shot field; prompts follow the project look; finished work is marked for redo."""

    def go(conn, r):
        p = projects.get(conn, project)
        r.project = p["id"]
        from motionboard.direction import conflicts

        before = board.shot_by_ord(conn, p["id"], shot)
        lk = templates.get_look(p["visual_look"], conn) if p.get("visual_look") else None
        s = board.set_field(conn, before["id"], field, value, ACTOR(), lk)
        r.data = {"shot": _shot_summary(s), "plate_prompt": s["plate_prompt"], "motion_prompt": s["motion_prompt"],
                  "authored": {"plate": bool(s["plate_authored"]), "motion": bool(s["motion_authored"])}}
        if field in board.PROMPT_FIELDS:
            part = board.PROMPT_FIELDS[field]
            r.verified.append(f"{part} prompt saved as the creator's override; the engine will not rewrite it"
                              if s[f"{part}_authored"] else f"{part} override cleared; the generated prompt is in use")
        else:
            for part in ("plate", "motion"):
                if s[f"{part}_authored"] and s[f"{part}_base"] != before[f"{part}_base"]:
                    r.not_verified.append(f"the {part} prompt is authored and was kept as written; the generated "
                                          f"prompt under it changed (mb shot prompts --shot {shot} shows both)")
        found = conflicts.for_shot(conn, p, s, lk)
        r.data["conflicts"] = found
        r.not_verified += [c["message"] for c in found]
        r.not_verified += checks.action_lint([s], bool(lk and lk.realistic) or p["look"] == "realistic")

    run("mb shot set", as_json, go)


@shot_app.command("prompts")
def shot_prompts(project: str = ProjectOpt, shot: int = typer.Option(..., "--shot", help="Shot number"),
                 as_json: bool = JsonOpt) -> None:
    """The shot's plate, motion and continuity text and negative prompt, composed now from the approved direction."""

    def go(conn, r):
        from motionboard.storyboard import compose

        p = projects.get(conn, project)
        r.project = p["id"]
        lk = _look(conn, p)
        if lk is None:
            raise MbError("INVALID_INPUT", "the project has no look yet", hint="mb draft --mode ... --look ...")
        s = board.shot_by_ord(conn, p["id"], shot)
        pr = compose.for_shot(conn, p, s, lk)
        r.data = {"shot": shot, "plate": pr.plate, "motion": pr.motion,
                  "continuity": {"plate": pr.continuity_plate, "motion": pr.continuity_motion},
                  "negative": pr.negative, "grammar": pr.grammar, "creative": compose.creative_of(s),
                  "materials": pr.materials, "objects": pr.objects,
                  "rules": {"forbidden": list(pr.rules.forbidden), "materials": list(pr.rules.materials),
                            "invariants": list(pr.rules.invariants)},
                  "stored": {"plate": s["plate_prompt"], "motion": s["motion_prompt"]},
                  "authored": {"plate": bool(s["plate_authored"]), "motion": bool(s["motion_authored"])},
                  "stored_matches": {"plate": pr.plate == s["plate_prompt"], "motion": pr.motion == s["motion_prompt"]},
                  "words": {"motion": len(pr.motion.split())}}
        from motionboard.direction import conflicts

        found = conflicts.for_shot(conn, p, s, lk)
        r.data["conflicts"] = found
        r.not_verified += [w for w in pr.warnings if "motion grammar" not in w] + [c["message"] for c in found]
        for part in ("plate", "motion"):
            if s[f"{part}_authored"]:
                r.not_verified.append(f"the stored {part} prompt is the creator's authored override; 'plate' and "
                                      "'motion' here are what the engine would generate")
            elif not r.data["stored_matches"][part]:
                r.not_verified.append(f"the stored {part} prompt differs from the generated one (written before the "
                                      "last change to the direction)")

    run("mb shot prompts", as_json, go)


override_app = typer.Typer(no_args_is_help=True, help="Creator-authored prompt overrides: list, keep, clear")
shot_app.add_typer(override_app, name="override")
PartOpt = typer.Option("both", "--part", help="plate, motion or both")


@override_app.command("list")
def override_list(project: str = ProjectOpt, as_json: bool = JsonOpt) -> None:
    """Authored plate and motion prompts, the generated prompt under each, and any conflict with the direction."""

    def go(conn, r):
        from motionboard.direction import conflicts
        from motionboard.storyboard import compose

        p = projects.get(conn, project)
        r.project = p["id"]
        lk = _look(conn, p)
        compose.settle(conn, p, lk, ACTOR())
        rows = conflicts.overrides(conn, p, lk)
        r.data = {"overrides": rows, "art_direction_version": conflicts.version_of(conn, p["id"])}
        r.not_verified += [m for o in rows if not o["kept"] for m in o["conflicts"]]
        r.next = ("keep: mb shot override keep --shot N; revise: mb shot set --shot N --field motion_prompt; "
                  "clear: mb shot override clear --shot N") if rows else None

    run("mb shot override list", as_json, go)


@override_app.command("keep")
def override_keep(project: str = ProjectOpt, shot: int = typer.Option(..., "--shot"), part: str = PartOpt,
                  as_json: bool = JsonOpt) -> None:
    """The creator reviewed an authored prompt against the approved direction and keeps it as written."""

    def go(conn, r):
        from motionboard.direction import conflicts

        p = projects.get(conn, project)
        r.project = p["id"]
        s = board.shot_by_ord(conn, p["id"], shot)
        version = conflicts.version_of(conn, p["id"])
        parts = board.keep_override(conn, s["id"], part, version, ACTOR())
        r.data = {"shot": shot, "kept": parts, "art_direction_version": version}
        r.verified.append(f"shot {shot} {' and '.join(parts)} override kept for art direction version {version}")
        r.not_verified.append("a later art direction version asks again")

    run("mb shot override keep", as_json, go)


@override_app.command("clear")
def override_clear(project: str = ProjectOpt, shot: int = typer.Option(None, "--shot"),
                   every: bool = typer.Option(False, "--all", help="Every shot"), part: str = PartOpt,
                   as_json: bool = JsonOpt) -> None:
    """Drop an authored prompt and go back to the generated one. Finished work from it is marked for redo."""

    def go(conn, r):
        p = projects.get(conn, project)
        r.project = p["id"]
        if (shot is None) == (not every):
            raise MbError("INVALID_INPUT", "give --shot N or --all")
        lk = _look(conn, p)
        rows = draft_mod.shots(conn, p["id"]) if every else [board.shot_by_ord(conn, p["id"], shot)]
        cleared = []
        with repo.tx(conn):
            for s in rows:
                cleared += [f"shot {s['ord']} {x}" for x in board.clear_override(conn, s["id"], part, ACTOR(), lk)]
        r.data = {"cleared": cleared}
        if cleared:
            r.verified.append(f"{len(cleared)} override(s) cleared; the generated prompts are in use")
        else:
            r.not_verified.append("no authored prompt there to clear")

    run("mb shot override clear", as_json, go)


@shot_app.command("move")
def shot_move(
    project: str = ProjectOpt,
    shot: int = typer.Option(..., "--shot", help="Shot number whose end moves"),
    end: float = typer.Option(..., "--end", help="New end time in segment seconds"),
    as_json: bool = JsonOpt,
) -> None:
    """Move the cut between a shot and the next; snaps to a beat within 0.12 s."""

    def go(conn, r):
        p = projects.get(conn, project)
        r.project = p["id"]
        a = repo.get(conn, "song_analysis", p["id"], key="project_id") or {"beats": "[]"}
        s = board.shot_by_ord(conn, p["id"], shot)
        pair = board.move_boundary(conn, s["id"], end, registry.get(p["video_backend"]), ACTOR(),
                                   json.loads(a["beats"]))
        r.data = {"shots": [_shot_summary(x) for x in pair]}

    run("mb shot move", as_json, go)


@app.command()
def sheet(project: str = ProjectOpt, kind: str = typer.Option("storyboard", "--kind",
          help="storyboard, plates or clips"), as_json: bool = JsonOpt) -> None:
    """Contact sheet image of the board."""

    def go(conn, r):
        p = projects.get(conn, project)
        r.project = p["id"]
        if kind not in ("storyboard", "plates", "clips"):
            raise MbError("INVALID_INPUT", "kind must be storyboard, plates or clips")
        out = contact_sheet.render(conn, p, kind, Path(p["folder"]) / "out" / f"sheet-{kind}.png")
        r.data = {"sheet": str(out)}
        r.verified.append("sheet rendered")
        r.not_verified.append("visual quality of the board: review the sheet")
        if kind == "storyboard":
            r.not_verified += board.sung_line_warnings(conn, p) + board.literal_warnings(conn, p)
            r.not_verified += board.grammar_warnings(conn, p, _look(conn, p))
        if kind == "clips":
            r.not_verified += board.clip_warnings(conn, p)

    run("mb sheet", as_json, go)


@app.command()
def approve(project: str = ProjectOpt, stage: str = typer.Option(..., "--stage"),
            revoke: bool = typer.Option(False, "--revoke"), via: str = typer.Option(None, "--via"),
            as_json: bool = JsonOpt) -> None:
    """Approve (or revoke) a gate: storyboard, plates, clips, final; art_direction and brief approve the open one."""

    def go(conn, r):
        if stage == "brief":
            if revoke:
                raise MbError("INVALID_INPUT", "an approved creative brief is not revoked",
                              hint="edit it to open a revision; the creator approves the revision to replace it")
            from motionboard.cmd_brief import approve_brief

            approve_brief(conn, r, project, via)
            return
        if stage == "art_direction":
            if revoke:
                raise MbError("INVALID_INPUT", "an approved art direction is not revoked",
                              hint="save a revision with mb art draft; the creator approves it to replace this one")
            from motionboard.cmd_direction import approve_art

            approve_art(conn, r, project, via)
            return
        p = projects.get(conn, project)
        r.project = p["id"]
        r.data = {"approvals": board.approve(conn, p, stage, via or ACTOR(), revoke)}
        r.verified.append(f"{stage} {'revoked' if revoke else 'approved'}")
        if not revoke and stage == "storyboard":
            r.not_verified += board.sung_line_warnings(conn, p) + board.literal_warnings(conn, p)
            r.not_verified += board.grammar_warnings(conn, p, _look(conn, p))
        if not revoke and stage == "clips":
            r.not_verified += board.clip_warnings(conn, p)
        if not revoke:
            from motionboard.direction import critique

            r.not_verified += critique.open_for_gate(conn, p["id"], stage)

    run("mb approve", as_json, go)


@app.command("export")
def export_cmd(project: str = ProjectOpt, out: Path = typer.Option(..., "--out"),
               no_media: bool = typer.Option(False, "--no-media"),
               fmt: str = typer.Option("json", "--format", help="json (folder), pdf or html (one file)"),
               as_json: bool = JsonOpt) -> None:
    """Export the project: a JSON folder with media, a PDF board, or one self-contained HTML page."""

    def go(conn, r):
        p = projects.get(conn, project)
        r.project = p["id"]
        if fmt == "json":
            path = io_json.export(conn, p, out, with_media=not no_media)
        elif fmt == "pdf":
            path = export_docs.pdf(conn, p, out if out.suffix == ".pdf" else out.with_suffix(".pdf"))
        elif fmt == "html":
            path = export_docs.html_export(conn, p, out if out.suffix == ".html" else out.with_suffix(".html"),
                                           with_audio=not no_media)
        else:
            raise MbError("INVALID_INPUT", "format must be json, pdf or html")
        r.data = {"file": str(path), "format": fmt}
        r.verified.append(f"{fmt} written ({path.stat().st_size // 1024} KB)" if path.is_file() else f"{fmt} written")

    run("mb export", as_json, go)


@app.command("import")
def import_cmd(file: Path = typer.Option(..., "--file", help="project.json or its folder"),
               as_json: bool = JsonOpt) -> None:
    """Import a project export as a new project."""

    def go(conn, r):
        p = io_json.import_(conn, file)
        r.project = p["id"]
        r.data = {"id": p["id"], "folder": p["folder"], "title": p["title"]}

    run("mb import", as_json, go)


template_app = typer.Typer(no_args_is_help=True, help="Save boards as reusable modes")
app.add_typer(template_app, name="template")


@template_app.command("save")
def template_save(project: str = ProjectOpt, name: str = typer.Option(..., "--name"), as_json: bool = JsonOpt) -> None:
    """Save this board as a user mode. Lyrics, timing and the look's world are stripped out."""

    def go(conn, r):
        p = projects.get(conn, project)
        r.project = p["id"]
        m = templates.save_from_project(conn, p, name, ACTOR())
        r.data = {"mode": m.slug, "name": m.name, "shots": len(m.pattern), "animation": m.animation}
        r.verified.append(f"mode '{m.slug}' saved with {len(m.pattern)} pattern shots")
        r.next = f"mb draft --project <id> --mode {m.slug} --look <look>"

    run("mb template save", as_json, go)


look_app = typer.Typer(no_args_is_help=True, help="Looks: add your own visual style")
app.add_typer(look_app, name="look")


@look_app.command("add")
def look_add(file: Path = typer.Option(..., "--file", help="Look YAML: slug, name, world, style_line, "
                                       "no_figure_line, negative, realistic"),
             as_json: bool = JsonOpt) -> None:
    """Add a user look from a YAML file (stored in the database; no change to the repo)."""

    def go(conn, r):
        lk = templates.add_look(conn, file, ACTOR())
        r.data = {"look": lk.slug, "name": lk.name, "realistic": lk.realistic}
        r.verified.append(f"look '{lk.slug}' saved; mb modes lists it")
        if lk.realistic:
            r.not_verified.append("a realistic look labels videos with people as altered or synthetic content")
        r.next = f"mb draft --project <id> --mode <mode> --look {lk.slug}"

    run("mb look add", as_json, go)
