"""Concept directions explored from a brief (research R9 to R11; FR-025 to FR-032).

A concept is a full creative direction, not a shot list. Exploring stores a set with a distinctness check and a
Director's Recommendation; none of that selects anything. Only `select` (the creator's command, also reached as
`mb concepts choose`) selects, and it keeps `status = selected`, `chosen = 1`, `project.concept_id` and the
brief's direction in step.
"""

import json
import re
import sqlite3

from motionboard.briefing import model, service, store
from motionboard.db import repo
from motionboard.db.events import Actor
from motionboard.report import MbError

APPROACHES = ("literal narrative", "metaphorical story", "performance", "mood piece", "experimental")
TEXT_PARTS = ("interpretation", "emotional_experience", "narrative_structure", "approach", "visual_hook",
              "central_metaphor", "characters", "environments", "visual_language", "complexity", "fit")
LIST_PARTS = ("motifs", "key_moments", "risks")
CRITERIA = ("originality", "emotional_impact", "storytelling", "feasibility")
STATUSES = ("explored", "shortlisted", "rejected", "selected")
SORTABLE = ("explored", "shortlisted", "rejected")
MIN_EXPLORED = 3
_STOP = {"a", "an", "the", "of", "as", "and", "or", "that", "which", "is", "are", "in", "on", "to", "for", "with",
         "her", "his", "their", "its", "never", "were", "was"}
NOT_VERIFIED = ("whether these directions are really different, original or good is a creative judgment Motionboard "
                "did not verify")


def out(row: dict) -> dict:
    return {**{k: row[k] for k in ("id", "title", "premise", "hero_image_idea", "status", "origin", "set_id",
                                   "reject_reason", "created_at")},
            "chosen": bool(row["chosen"]), "body": json.loads(row["body"] or "{}"),
            "parents": json.loads(row["parents"] or "[]"), "sample_shots": json.loads(row["sample_shots"] or "[]")}


def listing(conn: sqlite3.Connection, project_id: str, set_id: str | None = None,
            status: str | None = None) -> list[dict]:
    rows = [out(dict(r)) for r in conn.execute("SELECT * FROM concept WHERE project_id = ? ORDER BY rowid",
                                               (project_id,))]
    return [r for r in rows if (not set_id or r["set_id"] == set_id) and (not status or r["status"] == status)]


def get(conn: sqlite3.Connection, project_id: str, concept_id: str) -> dict:
    row = repo.get(conn, "concept", concept_id)
    if not row or row["project_id"] != project_id:
        raise MbError("NOT_FOUND", f"no concept '{concept_id}' in this project", hint="mb concepts list")
    return row


def set_out(row: dict) -> dict:
    return {**{k: row[k] for k in ("id", "brief_id", "recommendation_state", "reject_reason", "created_at")},
            "distinct_ok": bool(row["distinct_ok"]), "forced": bool(row["forced"]),
            "notes": json.loads(row["notes"] or "[]"), "recommendation": json.loads(row["recommendation"] or "{}")}


def sets(conn: sqlite3.Connection, project_id: str) -> list[dict]:
    return [set_out(dict(r)) for r in conn.execute(
        "SELECT * FROM concept_set WHERE project_id = ? ORDER BY created_at, rowid", (project_id,))]


def missing_parts(item: dict) -> list[str]:
    gaps = [k for k in ("premise", *TEXT_PARTS) if not str(item.get(k) or "").strip()]
    gaps += [k for k in LIST_PARTS if not [x for x in item.get(k) or [] if str(x).strip()]]
    if item.get("approach") and item["approach"] not in APPROACHES:
        gaps.append("approach (not one of the five)")
    return gaps


def _words(text: str) -> frozenset[str]:
    return frozenset(w for w in re.findall(r"[a-z0-9]+", (text or "").lower()) if w not in _STOP)


def distinctness(items: list[dict]) -> tuple[bool, list[str]]:
    """A cheap check for the commonest failure: the same approach and the same metaphor in every direction."""
    if len(items) < 2:
        return True, []
    approaches = {i.get("approach") for i in items}
    metaphors = {_words(i.get("central_metaphor", "")) for i in items}
    if len(approaches) == 1 and len(metaphors) == 1 and next(iter(metaphors)):
        return False, [f"not meaningfully different: every direction is a {next(iter(approaches))} built on the "
                       "same central metaphor"]
    return True, []


def store_set(conn: sqlite3.Connection, project: dict, reply: dict, actor: Actor, origin: str,
              parents: list[dict] | None = None, forced: bool = False, model_name: str | None = None) -> dict:
    """Store explored directions as one set. Every concept is `explored`; nothing here selects."""
    from motionboard.briefing import turns

    pid = project["id"]
    raw = reply.get("concepts")
    items = [c for c in raw if isinstance(c, dict) and str(c.get("title") or "").strip()] if isinstance(
        raw, list) else []
    need = MIN_EXPLORED if origin == "brief" else 1
    if len(items) < need:
        raise MbError("INVALID_INPUT", f"the reply has {len(items)} usable directions and {need} are needed; "
                      "nothing was stored", hint="every direction needs at least a title")
    notes: list[str] = []
    if any("shots" in c or "sample_shots" in c for c in items):
        notes.append("shot lists in the reply were dropped: exploring a direction does not draft a storyboard")
    for c in items:
        gaps = missing_parts(c)
        if gaps:
            notes.append(f"incomplete: \"{c['title'].strip()}\" is missing {', '.join(gaps)}")
    ok, why = distinctness(items)
    notes += why
    brief = store.open_version(conn, pid) or store.approved(conn, pid)
    ts = repo.now()
    with repo.tx(conn):
        set_id = repo.insert(conn, "concept_set", {
            "project_id": pid, "brief_id": brief["id"] if brief else None, "distinct_ok": ok, "notes": notes,
            "forced": forced, "created_at": ts}, actor)
        ids = []
        for c in items:
            body = {k: str(c.get(k) or "").strip() for k in TEXT_PARTS}
            body.update({k: [str(x).strip() for x in c.get(k) or [] if str(x).strip()] for k in LIST_PARTS})
            took = c.get("took") if isinstance(c.get("took"), dict) else {}
            ids.append(repo.insert(conn, "concept", {
                "project_id": pid, "title": c["title"].strip(), "premise": str(c.get("premise") or "").strip(),
                "hero_image_idea": body["visual_hook"], "sample_shots": [], "chosen": False, "body": body,
                "status": "explored", "origin": origin, "set_id": set_id, "created_at": ts,
                "parents": [{"id": p["id"], "took": str(took.get(p["id"]) or "")} for p in parents or []]}, actor))
        rec = reply.get("recommendation") if isinstance(reply.get("recommendation"), dict) else None
        recommendation: dict = {}
        if rec is not None:
            i = rec.get("concept")
            if isinstance(i, int) and not isinstance(i, bool) and 0 <= i < len(ids):
                criteria = rec.get("criteria") if isinstance(rec.get("criteria"), dict) else {}
                recommendation = {"concept_id": ids[i], "summary": str(rec.get("summary") or "").strip(),
                                  "criteria": {k: str(criteria.get(k) or "").strip() for k in CRITERIA}}
                absent = [k for k, v in recommendation["criteria"].items() if not v]
                if absent:
                    notes.append("the recommendation does not argue: " + ", ".join(absent))
            else:
                notes.append("the recommendation named no direction of this set and was dropped")
        elif origin == "brief":
            notes.append("the reply gave no Director's Recommendation")
        repo.update(conn, "concept_set", set_id, {"recommendation": recommendation, "notes": notes}, actor)
        turns.record(conn, pid, actor, kind="explore", topic="concepts",
                     text=f"Explored {len(ids)} direction(s)" + (" from a thin brief, on the creator's choice"
                                                                 if forced else ""),
                     proposals=ids, model=model_name)
    return {"set": set_out(repo.get(conn, "concept_set", set_id)),
            "concepts": [out(repo.get(conn, "concept", i)) for i in ids], "selected": None}


def _clear_selection(body: dict) -> None:
    for k in ("concept_id", "approach", "selected_at", "selected_via"):
        body.setdefault("direction", {}).pop(k, None)


def select(conn: sqlite3.Connection, project: dict, concept_id: str, actor: Actor) -> dict:
    """The creator selects the direction. The only way a concept becomes selected."""
    pid = project["id"]
    c = get(conn, pid, concept_id)
    approach = json.loads(c["body"] or "{}").get("approach")
    ts = repo.now()
    with repo.tx(conn):
        for row in conn.execute("SELECT id FROM concept WHERE project_id = ? AND (chosen = 1 OR status = 'selected') "
                                "AND id != ?", (pid, concept_id)).fetchall():
            repo.update(conn, "concept", row["id"], {"chosen": False, "status": "shortlisted"}, actor)
        repo.update(conn, "concept", concept_id, {"chosen": True, "status": "selected", "reject_reason": ""}, actor)
        repo.update(conn, "project", pid, {"concept_id": concept_id, "updated_at": ts}, actor)
        if store.brief_led(conn, pid):  # with an approved brief this opens a revision; the approved one stays
            def write(body: dict) -> None:
                _clear_selection(body)
                body["direction"].update(concept_id=concept_id, selected_at=ts, selected_via=service.via_of(actor))
                if approach in APPROACHES:
                    body["direction"]["approach"] = approach

            service.mutate(conn, project, actor, write)
    return repo.get(conn, "concept", concept_id)


def set_status(conn: sqlite3.Connection, project: dict, concept_id: str, to: str, reason: str, actor: Actor) -> dict:
    """The creator sorts a concept. Moving the selected one away clears the selection and leaves a question open."""
    if to not in SORTABLE:
        raise MbError("INVALID_INPUT", f"--to must be one of {', '.join(SORTABLE)}",
                      hint="a direction is selected only with mb concepts select")
    pid = project["id"]
    c = get(conn, pid, concept_id)
    was_selected = bool(c["chosen"]) or c["status"] == "selected"
    question = None
    with repo.tx(conn):
        repo.update(conn, "concept", concept_id, {
            "status": to, "chosen": False, "reject_reason": reason.strip() if to == "rejected" else ""}, actor)
        if was_selected:
            repo.update(conn, "project", pid, {"concept_id": None, "updated_at": repo.now()}, actor)
            if store.brief_led(conn, pid):
                def write(body: dict) -> dict:
                    _clear_selection(body)
                    return model.add(body, "open_questions", f"The selected direction \"{c['title']}\" was set "
                                     f"aside ({to}). Which direction does the film take?", service.via_of(actor),
                                     about=concept_id)

                question, _ = service.mutate(conn, project, actor, write)
    return {"concept": out(repo.get(conn, "concept", concept_id)), "selection_cleared": was_selected,
            "open_question": question}


def answer_recommendation(conn: sqlite3.Connection, project: dict, set_id: str, accept: bool, reason: str,
                          actor: Actor) -> dict:
    """The creator agrees or disagrees with the Director's Recommendation. Agreeing selects nothing."""
    row = repo.get(conn, "concept_set", set_id)
    if not row or row["project_id"] != project["id"]:
        raise MbError("NOT_FOUND", f"no concept set '{set_id}' in this project", hint="mb concepts list shows set ids")
    if not json.loads(row["recommendation"] or "{}"):
        raise MbError("INVALID_INPUT", "this set has no recommendation to answer")
    repo.update(conn, "concept_set", set_id, {"recommendation_state": "accepted" if accept else "rejected",
                                              "reject_reason": "" if accept else reason.strip()}, actor)
    return set_out(repo.get(conn, "concept_set", set_id))


def rejected_recommendations(conn: sqlite3.Connection, project_id: str) -> list[dict]:
    """What the creator turned down and why, for the next exploration."""
    found = []
    for s in sets(conn, project_id):
        if s["recommendation_state"] == "rejected" and s["recommendation"].get("concept_id"):
            c = repo.get(conn, "concept", s["recommendation"]["concept_id"])
            found.append({"title": c["title"] if c else "", "reason": s["reject_reason"]})
    return found
