"""Project consent for AI-assisted work, and the one gate project material passes through (research R16, R23, R24).

One row per project in `project_assist` holds the consent state for every Motionboard-controlled AI workflow at
every entry point: the Studio's discovery and Quick Start, the command line, and the chat skills. Only `change`
writes it, and only `mb assist` calls `change`: no prompt, reply or other command can grant consent.

`require` is the single check every gated command uses. `context` is the only way a skill obtains project
material: text and numbers, no media and no local file path.
"""

import json
import sqlite3
from pathlib import Path

from motionboard.briefing import sources, store
from motionboard.db import repo
from motionboard.db.events import Actor
from motionboard.report import MbError

ACTIONS = ("allow", "decline", "pause", "resume")
ROLES = ("writer", "composer", "emotion-editor", "director", "production-designer", "cinematographer", "editor",
         "creative-development")
# Roles that work on the picture also get the approved Bible and the storyboard, as text.
PICTURE_ROLES = ("emotion-editor", "director", "production-designer", "cinematographer", "editor")
REMOVED = "[local path removed]"
CREW_DOCUMENTS = ("story.md", "treatment.md", "emotion.md", "music.md", "brief.md", "script.txt")
DOCUMENT_LIMIT = 200_000  # bytes; these are short text documents

_MANIFEST = (
    ("Title, idea, format, intended audience", ("brief", "quick_start", "context"), ""),
    ("Lyrics text", ("brief", "quick_start", "context"), "when supplied"),
    ("Measured song facts (numbers: duration, tempo, beat count, line times, loudest passages)",
     ("brief", "quick_start", "context"), ""),
    ("Brief entries with their provenance, recent turns", ("brief", "context"), ""),
    ("Quick Start answers (mood, world, characters, look), mode and look names", ("quick_start",), ""),
    ("Reference notes and links (the creator's text)", ("brief", "context"), ""),
    ("Approved Bible as text, storyboard text fields", ("context",), "picture roles"),
    ("Song audio, any audio file", (), "never"),
    ("Reference images, plates, clips, any media file", (), "never"),
    ("File paths, the project folder, keys or tokens", (), "never"),
)


def manifest(kind: str) -> list[dict]:
    """What a prompt or bundle of this kind contains, and what it never does."""
    return [{"content": content, "sent": kind in kinds, **({"note": note} if note else {})}
            for content, kinds, note in _MANIFEST]


def state(conn: sqlite3.Connection, project_id: str) -> dict:
    row = repo.get(conn, "project_assist", project_id, key="project_id") or {}
    out = {"assist": row.get("assist", "not_asked"), "paused": bool(row.get("paused", 0)),
           "allowed_at": row.get("allowed_at"), "via": row.get("allowed_via"), "note": row.get("note", ""),
           "updated_at": row.get("updated_at")}
    out["active"] = out["assist"] == "allowed" and not out["paused"]
    return out


def change(conn: sqlite3.Connection, project: dict, action: str, actor: Actor, note: str = "") -> dict:
    """Record the creator's decision. This is the only writer of consent state."""
    if action not in ACTIONS:
        raise MbError("INVALID_INPUT", f"action must be one of {', '.join(ACTIONS)}")
    via = "studio" if actor == "studio" else "chat"
    note = (note or "").strip()
    if via == "chat" and not note:
        raise MbError("INVALID_INPUT", "a consent change made in chat needs the creator's own words",
                      hint='--note "<what the creator said>"; never run this without their explicit instruction')
    pid = project["id"]
    now = state(conn, pid)
    if action in ("pause", "resume") and now["assist"] != "allowed":
        raise MbError("INVALID_INPUT", f"nothing to {action}: AI assistance is not allowed for this project",
                      hint="mb assist --allow after the creator says yes")
    ts = repo.now()
    fields = {"allowed_via": via, "note": note, "updated_at": ts}
    if action == "allow":
        fields.update(assist="allowed", paused=False, allowed_at=ts)
    elif action == "decline":
        fields.update(assist="declined", paused=False)
    else:
        fields["paused"] = action == "pause"
    with repo.tx(conn):
        if now["updated_at"] is None:
            repo.insert(conn, "project_assist", {"project_id": pid, **fields}, actor, key="project_id")
        else:
            repo.update(conn, "project_assist", pid, fields, actor, key="project_id")
    return state(conn, pid)


def require(conn: sqlite3.Connection, project: dict, kind: str) -> dict:
    """Refuse unless the creator allowed AI assistance for this project and it is not paused. Never asks."""
    st = state(conn, project["id"])
    if st["active"]:
        return st
    why = {"not_asked": "the creator has not been asked yet", "declined": "the creator declined or withdrew"}.get(
        st["assist"], "it is paused")
    raise MbError(
        "CONSENT_REQUIRED", f"AI assistance is not active for this project: {why}",
        hint=("resume it with mb assist --resume when the creator says so" if st["paused"] else
              "show the creator what would be given to a model, and on their explicit yes run "
              f"mb assist -p {project['id']} --allow --note \"<their words>\". The brief stays editable by hand"),
        data={"assist": st["assist"], "paused": st["paused"], "sends": manifest(kind)})


def scrub(text: str, project: dict) -> str:
    """Remove local paths from text that is about to be given to a model."""
    for p in {project.get("folder"), project.get("song_path"), str(Path.home())}:
        if p:
            text = text.replace(p, REMOVED)
    return text


def scrub_obj(obj, project: dict):
    return json.loads(scrub(json.dumps(obj), project))


def brief_for_handoff(body: dict | None) -> dict | None:
    """A brief body without anything that is a file: image references keep only the creator's note."""
    if body is None:
        return None
    body = json.loads(json.dumps(body))
    for r in (body.get("identity") or {}).get("references") or []:
        r.pop("path", None)
    return body


def context(conn: sqlite3.Connection, project: dict, role: str) -> dict:
    """The text-only bundle a crew skill works from. Refuses without active consent."""
    if role not in ROLES:
        raise MbError("INVALID_INPUT", f"--for must be one of {', '.join(ROLES)}")
    require(conn, project, "context")
    pid = project["id"]
    approved = store.approved(conn, pid)
    src = sources.gather(conn, project)
    material: dict = {
        "project": {"title": project["title"], "idea": project.get("idea") or "", "aspect": project["aspect"],
                    "look": project.get("look"), "mode": project.get("mode"),
                    "visual_look": project.get("visual_look")},
        "lyrics": project.get("lyrics") or "",
        "song": {"measured": src["measured"], "derived": src["derived"], "not_measured": src["not_measured"]},
        "brief": {"version": approved["version"], "status": "approved",
                  "body": brief_for_handoff(store.body(approved))} if approved else None,
        "concepts": [{"id": c["id"], "title": c["title"], "premise": c["premise"], "status": c["status"]}
                     for c in repo.find(conn, "concept", project_id=pid)],
    }
    docs = {}
    for name in CREW_DOCUMENTS:  # the crew's own working documents, as text; a role writes them, the next reads them
        f = Path(project["folder"]) / name
        if f.is_file() and f.stat().st_size <= DOCUMENT_LIMIT:
            docs[name] = f.read_text(errors="replace")
    material["documents"] = docs
    if not approved and store.brief_led(conn, pid):
        material["brief_note"] = "this project has a brief that is not approved yet; a draft is never handed off"
    if role in PICTURE_ROLES:
        from motionboard.direction import bible
        from motionboard.direction import store as art_store

        art = art_store.approved(conn, pid)
        material["art_direction"] = bible.render_markdown(art_store.body(art) or {}, {
            "title": project["title"], **{k: art[k] for k in ("version", "status", "profile", "approved_at",
                                                              "approved_via", "note")}}) if art else None
        material["characters"] = [{"name": c["name"], "style_line": c["style_line"]}
                                  for c in repo.find(conn, "character", project_id=pid)]
        material["storyboard"] = [
            {k: s[k] for k in ("ord", "start", "end", "lyric", "visual", "action", "camera", "plate_prompt",
                               "motion_prompt", "state")}
            | {"has_figure": bool(s["has_figure"]), "lip_sync": bool(s["lip_sync"])}
            for s in conn.execute("SELECT * FROM shot WHERE project_id = ? ORDER BY ord", (pid,))]
    return {"role": role, "material": scrub_obj(material, project), "sends": manifest("context")}
