"""Creative brief versions: start, the creator's edits, check, submit, send back, approve, history, changes.

One approved version and at most one open version (draft or in review) per project. An approved row is never
edited: the first write after approval opens a revision copied from it, with the same entry ids, and the approved
version stays in force until the creator approves the revision. Every function here is the creator path; model
output is stored by `briefing.ingest`.
"""

import json
import shutil
import sqlite3
from collections.abc import Callable
from pathlib import Path

from motionboard.briefing import model, sources, store
from motionboard.db import repo
from motionboard.db.events import Actor
from motionboard.report import MbError

MD_NAME = "creative-brief.md"


def via_of(actor: Actor) -> str:
    return "studio" if actor == "studio" else "chat"


def summary(row: dict) -> dict:
    return {k: row[k] for k in ("version", "status", "note", "created_at", "updated_at", "created_via",
                                "approved_at", "approved_via")}


def write_markdown(conn: sqlite3.Connection, project: dict) -> Path | None:
    """The generated view in the project folder: the approved version, then any pending revision. Never read back."""
    folder = Path(project["folder"])
    if not folder.exists():
        return None
    path = folder / MD_NAME
    rows = [r for r in (store.approved(conn, project["id"]), store.open_version(conn, project["id"])) if r]
    if not rows:
        if path.exists():
            path.unlink()
        return None
    parts = []
    for r in rows:
        if r["status"] != "approved" and len(rows) > 1:
            parts.append("\n---\n\n# Pending revision\n")
        parts.append(model.render_markdown(store.body(r) or {}, {"title": project["title"], **summary(r)}))
    path.write_text("\n".join(parts))
    return path


def seed_identity(project: dict) -> dict:
    """What the project already says. Supplied facts only; nothing is interpreted."""
    return {"title": project["title"], "format": {"aspect": project["aspect"]},
            "supplied": {"song": bool(project.get("song_path")), "lyrics": bool((project.get("lyrics") or "").strip()),
                         "idea": project.get("idea") or ""}}


def start(conn: sqlite3.Connection, project: dict, actor: Actor) -> dict:
    """Open draft version 1. Asks for no consent and implies none: a brief can be written entirely by hand."""
    pid = project["id"]
    if store.brief_led(conn, pid):
        raise MbError("INVALID_INPUT", "this project already has a creative brief",
                      hint=f"mb brief show -p {pid}; the creator's edits open a revision of an approved brief")
    body = model.empty_body()
    body["identity"] = {**seed_identity(project), "measured": sources.snapshot(conn, project)}
    ts = repo.now()
    with repo.tx(conn):
        rid = repo.insert(conn, "creative_brief", {
            "project_id": pid, "version": 1, "status": "draft", "body": body, "changes": model.diff(None, body),
            "created_at": ts, "updated_at": ts, "created_via": via_of(actor)}, actor)
        repo.update(conn, "project", pid, {"updated_at": ts}, actor)
    write_markdown(conn, project)
    return summary(repo.get(conn, "creative_brief", rid))


def writable(conn: sqlite3.Connection, project: dict, actor: Actor, if_updated_at: str | None = None) -> dict:
    """The open version, opening a revision of the approved one when none is open. Call inside a transaction."""
    pid = project["id"]
    open_, approved = store.open_version(conn, pid), store.approved(conn, pid)
    current = open_ or approved
    if not current:
        raise MbError("NOT_FOUND", "this project has no creative brief", hint=f"mb brief start -p {pid}")
    if if_updated_at and if_updated_at != current["updated_at"]:
        raise MbError("INVALID_INPUT", "the brief changed elsewhere since you read it; nothing was saved",
                      hint="read it again (mb brief show) and repeat the change",
                      data={"conflict": True, "updated_at": current["updated_at"], "version": current["version"]})
    if open_:
        return open_
    ts = repo.now()
    rid = repo.insert(conn, "creative_brief", {
        "project_id": pid, "version": store.latest(conn, pid)["version"] + 1, "status": "draft",
        "body": store.body(approved), "based_on": approved["id"], "created_at": ts, "updated_at": ts,
        "created_via": via_of(actor)}, actor)
    return repo.get(conn, "creative_brief", rid)


def save(conn: sqlite3.Connection, project: dict, row: dict, body: dict, actor: Actor,
         note: str | None = None) -> None:
    """Validate and store a body on an open version, with its changes from the version it revises."""
    # The engine alone writes the measured snapshot, so a saved brief stays readable if the song is analysed again.
    body.setdefault("identity", {})["measured"] = sources.snapshot(conn, project)
    errors = model.validate(body)
    if errors:
        raise MbError("INVALID_INPUT", "the brief would not be valid; nothing was saved", hint="; ".join(errors[:8]),
                      data={"errors": errors})
    base = store.by_id(conn, row.get("based_on"))
    ts = repo.now()
    fields = {"body": body, "changes": model.diff(store.body(base), body), "updated_at": ts}
    if note is not None:
        fields["note"] = note
    repo.update(conn, "creative_brief", row["id"], fields, actor)
    repo.update(conn, "project", project["id"], {"updated_at": ts}, actor)


def mutate(conn: sqlite3.Connection, project: dict, actor: Actor, fn: Callable[[dict], object],
           if_updated_at: str | None = None) -> tuple[object, dict]:
    """One creator-path change: all of it is stored, or none of it."""
    with repo.tx(conn):
        row = writable(conn, project, actor, if_updated_at)
        body = store.body(row) or model.empty_body()
        result = fn(body)
        save(conn, project, row, body, actor)
    write_markdown(conn, project)
    return result, repo.get(conn, "creative_brief", row["id"])


def _entry_result(res: tuple[object, dict]) -> dict:
    (section, entry), row = res
    return {"entry": entry, "section": section, **summary(row)}


def set_entry(conn, project, actor, section: str, text: str, kind=None, aspect=None, about=None,
              if_updated_at=None) -> dict:
    res = mutate(conn, project, actor, lambda b: (section, model.add(
        b, section, text, via_of(actor), kind=kind, aspect=aspect, about=about)), if_updated_at)
    return _entry_result(res)


def edit_entry(conn, project, actor, entry_id: str, text: str, if_updated_at=None) -> dict:
    return _entry_result(mutate(conn, project, actor, lambda b: model.edit(b, entry_id, text, via_of(actor)),
                                if_updated_at))


def confirm_entry(conn, project, actor, entry_id: str, kind=None, if_updated_at=None) -> dict:
    return _entry_result(mutate(conn, project, actor, lambda b: model.confirm(b, entry_id, via_of(actor), kind),
                                if_updated_at))


def reject_entry(conn, project, actor, entry_id: str, reason: str = "", if_updated_at=None) -> dict:
    return _entry_result(mutate(conn, project, actor, lambda b: model.reject(b, entry_id, via_of(actor), reason),
                                if_updated_at))


def resolve_question(conn, project, actor, entry_id: str, by=None, if_updated_at=None) -> dict:
    return _entry_result(mutate(conn, project, actor, lambda b: model.resolve(b, entry_id, via_of(actor), by),
                                if_updated_at))


def remove_entry(conn, project, actor, entry_id: str, if_updated_at=None) -> dict:
    return _entry_result(mutate(conn, project, actor, lambda b: model.remove(b, entry_id), if_updated_at))


def set_emotion(conn, project, actor, arc: dict, if_updated_at=None) -> dict:
    res, row = mutate(conn, project, actor, lambda b: model.set_emotion(b, arc, via_of(actor)), if_updated_at)
    return {**res, **summary(row)}


IDEA_LIMIT = 1500


def set_idea(conn: sqlite3.Connection, project: dict, actor: Actor, text: str,
             if_updated_at: str | None = None) -> dict:
    """The creator sets the project's idea. The project and the brief's supplied identity change together, in one
    transaction: an approved brief gets a revision (the approved version keeps the idea it was approved with)."""
    idea = (text or "").strip()
    if len(idea) > IDEA_LIMIT:
        raise MbError("INVALID_INPUT", f"an idea is at most {IDEA_LIMIT} characters")
    pid = project["id"]
    before = project.get("idea") or ""

    def put(body: dict) -> None:
        body.setdefault("identity", {}).setdefault("supplied", {})["idea"] = idea
        repo.update(conn, "project", pid, {"idea": idea}, actor)

    if not store.brief_led(conn, pid):
        with repo.tx(conn):
            repo.update(conn, "project", pid, {"idea": idea, "updated_at": repo.now()}, actor)
        return {"idea": idea, "previous": before, "brief": None}
    _, row = mutate(conn, {**project, "idea": idea}, actor, put, if_updated_at)
    return {"idea": idea, "previous": before, "brief": summary(row)}


def emotion_view(conn: sqlite3.Connection, project: dict, body: dict) -> dict:
    """The arc beside what was measured, each labelled for what it is. A stage's time range is the creator's when
    they confirmed the stage, otherwise Motionboard's reading; neither is ever a measured marker."""
    measured = sources.gather(conn, project)
    return {
        "stages": [{"label": s["label"], "order": s.get("order"), "from": s.get("from"), "to": s.get("to"),
                    "peak": bool(s.get("peak")), "provenance": s["provenance"],
                    "time_range": None if "from" not in s else
                    "set by the creator" if s["provenance"] == "confirmed" else "Motionboard's reading, not measured"}
                   for s in sorted((body.get("emotion") or {}).get("stages") or [], key=lambda x: x.get("order", 0))],
        "measured": {"label": "measured", "duration_s": next(
            (m["value"] for m in measured["measured"] if m["name"] == "duration_s"), None),
            "loudest_passages": next((d["value"] for d in measured["derived"] if d["name"] == "loudest_passages"), [])},
        "not_measured": measured["not_measured"]}


def _open_or_fail(conn: sqlite3.Connection, pid: str) -> dict:
    row = store.open_version(conn, pid)
    if not row:
        raise MbError("NOT_FOUND", "no creative brief draft or revision is open",
                      hint="mb brief start, or edit the approved brief to open a revision")
    return row


def check(conn: sqlite3.Connection, project: dict) -> dict:
    row = store.open_version(conn, project["id"]) or store.approved(conn, project["id"])
    if not row:
        raise MbError("NOT_FOUND", "this project has no creative brief", hint=f"mb brief start -p {project['id']}")
    body = store.body(row) or {}
    return {**summary(row), "errors": model.validate(body) + model.approval_errors(body),
            "unconfirmed": model.unconfirmed(body), "open_questions": model.open_questions(body)}


def submit(conn: sqlite3.Connection, project: dict, actor: Actor) -> dict:
    row = _open_or_fail(conn, project["id"])
    body = store.body(row) or {}
    errors = model.validate(body)
    if errors:
        raise MbError("INVALID_INPUT", f"version {row['version']} is not valid", hint="; ".join(errors[:8]),
                      data={"errors": errors})
    repo.update(conn, "creative_brief", row["id"], {"status": "in_review", "updated_at": repo.now()}, actor)
    write_markdown(conn, project)
    return {**summary(repo.get(conn, "creative_brief", row["id"])), "errors": model.approval_errors(body),
            "unconfirmed": model.unconfirmed(body), "open_questions": model.open_questions(body)}


def send_back(conn: sqlite3.Connection, project: dict, note: str, actor: Actor) -> dict:
    row = _open_or_fail(conn, project["id"])
    if not note.strip():
        raise MbError("INVALID_INPUT", "say what to change, so the brief can be revised")
    repo.update(conn, "creative_brief", row["id"], {"status": "draft", "note": note.strip(),
                                                    "updated_at": repo.now()}, actor)
    write_markdown(conn, project)
    return summary(repo.get(conn, "creative_brief", row["id"]))


def _bible_note(conn: sqlite3.Connection, pid: str, changes: dict) -> dict | None:
    """When a Bible exists: which brief version it was built on and which changed sections its identity drew from.
    Reported only. Nothing in the Bible, the board or any asset changes."""
    from motionboard.briefing import handoff
    from motionboard.direction import store as art_store

    art = art_store.approved(conn, pid) or art_store.open_version(conn, pid)
    if not art:
        return None
    touched = {s for k in ("added", "removed", "changed") for s in changes.get(k, {})}
    return {"version": art["version"], "status": art["status"], **handoff.bible_link(conn, pid, art),
            "changed_sections": sorted(touched & set(handoff.SECTION_OF.values()))}


def approve(conn: sqlite3.Connection, project: dict, via: str, actor: Actor) -> dict:
    """The creator approves the open version. No entry's provenance changes; what is still open is reported."""
    pid = project["id"]
    row = _open_or_fail(conn, pid)
    body = store.body(row) or {}
    errors = model.validate(body) + model.approval_errors(body)
    if errors:
        raise MbError("GATE_NOT_APPROVED", f"creative brief version {row['version']} cannot be approved yet",
                      hint="; ".join(errors[:8]) + ". Only the creator's own words can fill these: mb brief set, "
                      "or mb brief confirm on an entry they accept",
                      data={"errors": errors, "unconfirmed": model.unconfirmed(body),
                            "open_questions": model.open_questions(body)})
    previous = store.approved(conn, pid)
    changes = model.diff(store.body(previous), body)
    ts = repo.now()
    with repo.tx(conn):
        if previous:
            repo.update(conn, "creative_brief", previous["id"], {"status": "superseded", "updated_at": ts}, actor)
        repo.update(conn, "creative_brief", row["id"], {
            "status": "approved", "approved_at": ts, "approved_via": "studio" if via == "studio" else "chat",
            "changes": changes, "updated_at": ts}, actor)
        repo.update(conn, "project", pid, {"updated_at": ts}, actor)
    write_markdown(conn, project)
    return {**summary(repo.get(conn, "creative_brief", row["id"])),
            "superseded": previous["version"] if previous else None, "changes": changes,
            "unconfirmed": model.unconfirmed(body), "open_questions": model.open_questions(body),
            "bible": _bible_note(conn, pid, changes)}


def show(conn: sqlite3.Connection, project: dict, version: int | None, pending: bool, markdown: bool) -> dict:
    pid = project["id"]
    if version:
        row = store.by_version(conn, pid, version)
    elif pending:
        row = store.open_version(conn, pid)
    else:
        row = store.approved(conn, pid) or store.open_version(conn, pid)
    if not row:
        raise MbError("NOT_FOUND", "no such creative brief version", hint="mb brief history, or mb brief start")
    open_ = store.open_version(conn, pid)
    out = {**summary(row), "pending": summary(open_) if open_ and open_["id"] != row["id"] else None,
           "changes": json.loads(row["changes"] or "{}")}
    body = store.body(row) or {}
    out["emotion_view"] = emotion_view(conn, project, body)
    if markdown:
        out["markdown"] = model.render_markdown(body, {"title": project["title"], **summary(row)})
    else:
        out["body"] = body
    return out


def history(conn: sqlite3.Connection, project_id: str) -> list[dict]:
    return [summary(r) for r in store.versions(conn, project_id)]


def diff(conn: sqlite3.Connection, project_id: str, from_version: int | None, to_version: int | None) -> dict:
    """Changes between two versions. Defaults: the newest version against the one it revises."""
    to = store.by_version(conn, project_id, to_version) if to_version else store.latest(conn, project_id)
    if not to:
        raise MbError("NOT_FOUND", "no such creative brief version", hint="mb brief history")
    if from_version:
        frm = store.by_version(conn, project_id, from_version)
        if not frm:
            raise MbError("NOT_FOUND", f"no creative brief version {from_version}", hint="mb brief history")
    else:
        frm = store.by_id(conn, to.get("based_on")) or store.by_version(conn, project_id, to["version"] - 1)
    return {"from": frm["version"] if frm else None, "to": to["version"], **model.diff(store.body(frm), store.body(to))}


def discard(conn: sqlite3.Connection, project: dict, actor: Actor) -> dict:
    """Delete the open version. Approved versions and the conversation are kept."""
    row = _open_or_fail(conn, project["id"])
    with repo.tx(conn):
        repo.delete(conn, "creative_brief", row["id"], actor)
        repo.update(conn, "project", project["id"], {"updated_at": repo.now()}, actor)
    write_markdown(conn, project)
    approved = store.approved(conn, project["id"])
    return {"discarded": row["version"], "approved": approved["version"] if approved else None}


def export(conn: sqlite3.Connection, project: dict, out: Path, markdown: bool) -> Path:
    row = store.approved(conn, project["id"]) or store.open_version(conn, project["id"])
    if not row:
        raise MbError("NOT_FOUND", "this project has no creative brief", hint=f"mb brief start -p {project['id']}")
    out = Path(out).expanduser()
    out.parent.mkdir(parents=True, exist_ok=True)
    body = store.body(row) or {}
    out.write_text(model.render_markdown(body, {"title": project["title"], **summary(row)}) if markdown
                   else json.dumps({"kind": "motionboard.creative-brief.v1", **summary(row), "body": body}, indent=2))
    return out


# --- references (FR-002, FR-005) -----------------------------------------------------------------------------

IMAGE_TYPES = (".png", ".jpg", ".jpeg", ".webp", ".gif")


def references(conn: sqlite3.Connection, project: dict) -> list[dict]:
    row = store.open_version(conn, project["id"]) or store.approved(conn, project["id"])
    return ((store.body(row) or {}).get("identity") or {}).get("references") or [] if row else []


def add_reference(conn: sqlite3.Connection, project: dict, actor: Actor, file: Path | None = None,
                  note: str | None = None, link: str | None = None, about: str | None = None) -> dict:
    """Add a reference to the brief. An image is copied into the project's references folder and is listed with
    the creator's note; the image itself is never given to a model, only the note can be."""
    given = [x for x in (file, note, link) if x]
    if len(given) != 1:
        raise MbError("INVALID_INPUT", "give exactly one of --file, --note or --link")
    rid = "R" + repo.new_id()[10:]
    ref: dict = {"id": rid}
    copied: Path | None = None
    if file:
        src = Path(file).expanduser()
        if not src.is_file():
            raise MbError("NOT_FOUND", f"reference image not found: {file}")
        if src.suffix.lower() not in IMAGE_TYPES:
            raise MbError("INVALID_INPUT", f"a reference image is one of {', '.join(IMAGE_TYPES)}")
        copied = Path(project["folder"]) / "references" / f"{rid}{src.suffix.lower()}"
        copied.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, copied)
        ref.update(kind="image", path=f"references/{copied.name}")  # relative: no local path enters the brief
    elif link:
        if not link.startswith(("http://", "https://")):
            raise MbError("INVALID_INPUT", "a link starts with http:// or https://")
        ref.update(kind="link", text=link.strip())
    else:
        ref.update(kind="note", text=note.strip())
    if about and about.strip():
        ref["note"] = about.strip()
    try:
        _, row = mutate(conn, project, actor,
                        lambda b: b.setdefault("identity", {}).setdefault("references", []).append(ref))
    except Exception:
        if copied and copied.exists():
            copied.unlink()
        raise
    return {"reference": ref, **summary(row)}


def remove_reference(conn: sqlite3.Connection, project: dict, actor: Actor, ref_id: str) -> dict:
    def go(body: dict) -> dict:
        refs = (body.get("identity") or {}).get("references") or []
        found = next((r for r in refs if r.get("id") == ref_id), None)
        if not found:
            raise MbError("NOT_FOUND", f"no reference '{ref_id}'", hint="mb brief ref list")
        refs.remove(found)
        return found

    found, row = mutate(conn, project, actor, go)
    # The copied image goes only when no version of the brief lists it any more.
    still = any(r.get("id") == ref_id for v in store.versions(conn, project["id"])
                for r in ((store.body(v) or {}).get("identity") or {}).get("references") or [])
    if found.get("path") and not still:
        (Path(project["folder"]) / found["path"]).unlink(missing_ok=True)
    return {"removed": found, "file_kept": bool(found.get("path")) and still, **summary(row)}
