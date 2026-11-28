"""Storing a model's reply: the model path into the brief (research R3, R20).

One transaction. A reply that cannot be read or does not have the reply shape stores nothing, and the creator's
message stays pending. What is stored is only ever `inferred` or `recommended`; a claimed `confirmed` is
downgraded and reported. Nothing here can touch consent, the brief's identity, the selected direction, or an entry
the creator settled.
"""

import json
import re
import sqlite3
from pathlib import Path

from motionboard.briefing import assist, coverage, model, service, store, turns
from motionboard.db import repo
from motionboard.db.events import Actor
from motionboard.report import MbError

MAX_QUESTIONS = 2
STRUCTURE = re.compile(r"\b(verse|chorus|bridge|pre-?chorus|hook|refrain|intro|outro|drop|build-?up)\b", re.I)


def read_reply(path: Path) -> dict:
    """The reply as an object. Models sometimes wrap JSON in prose; the outermost object is taken."""
    try:
        text = Path(path).expanduser().read_text()
    except OSError as e:
        raise MbError("NOT_FOUND", f"cannot read {path}: {e}") from e
    start, end = text.find("{"), text.rfind("}")
    try:
        data = json.loads(text[start:end + 1]) if 0 <= start < end else None
    except json.JSONDecodeError:
        data = None
    if not isinstance(data, dict):
        raise MbError("INVALID_INPUT", "the reply is not a JSON object; nothing was stored",
                      hint="the creator's message is still waiting: ask again (mb brief prompt)")
    return data


def _shape(reply: dict) -> None:
    problems = []
    if not isinstance(reply.get("reply"), str) or not reply["reply"].strip():
        problems.append("reply: text for the creator is required")
    for key in ("questions", "proposals"):
        if not isinstance(reply.get(key, []), list):
            problems.append(f"{key}: must be a list")
    if problems:
        raise MbError("INVALID_INPUT", "the reply does not have the reply shape; nothing was stored",
                      hint="; ".join(problems), data={"errors": problems})


def discover(conn: sqlite3.Connection, project: dict, reply: dict, reply_to: int | None, model_name: str | None,
             actor: Actor) -> dict:
    assist.require(conn, project, "brief")  # a withdrawn or paused consent stops stored replies too
    pid = project["id"]
    _shape(reply)
    if reply_to is None:
        waiting = turns.pending(conn, pid)
        reply_to = waiting["seq"] if waiting else None
    answered = turns.by_seq(conn, pid, reply_to) if reply_to is not None else None
    if not answered or answered["speaker"] != "creator":
        raise MbError("INVALID_INPUT", "this reply answers no creator message; nothing was stored",
                      hint="--reply-to is the seq that mb brief prompt returned")
    if turns.replied(conn, pid, reply_to):
        raise MbError("INVALID_INPUT", f"turn {reply_to} already has a reply; nothing was stored",
                      hint="a repeated or late reply is not stored twice", data={"duplicate": True})
    with repo.tx(conn):
        row = service.writable(conn, project, actor)
        body = store.body(row) or model.empty_body()
        cov = coverage.compute(conn, pid, body)
        reopened = answered["topic"] if answered["kind"] == "answer" else None
        questions, refused = [], []
        for i, q in enumerate(reply.get("questions") or []):
            if not isinstance(q, dict) or not str(q.get("text") or "").strip():
                refused.append({"question": i + 1, "reason": "no text"})
                continue
            topic = q.get("topic") if q.get("topic") in turns.TOPICS else "other"
            state = cov["topics"].get(topic)
            if len(questions) == MAX_QUESTIONS:
                refused.append({"question": i + 1, "topic": topic, "reason": "more than two questions"})
            elif state and topic != reopened and (state["covered"] or state["skipped"]):
                refused.append({"question": i + 1, "topic": topic, "text": q["text"],
                                "reason": "the creator already answered this topic" if state["covered"]
                                else "the creator skipped this topic"})
            else:
                questions.append({"topic": topic, "text": str(q["text"]).strip()})
        written = model.model_write(body, reply.get("proposals") or [], turn=answered["seq"])
        # The turn number proposals carry is the creator turn they came from (FR-010).
        refused += [{"proposal": r.pop("index") + 1, **r} for r in written["refused"]]
        service.save(conn, project, row, body, actor)
        ids = [s["id"] for s in written["stored"]]
        # A statement about the song's structure, or a time range, is the model's reading: say so in the report.
        proposals = reply.get("proposals") or []
        readings = []
        for s in written["stored"]:
            said = proposals[s.pop("index")]
            stage = said.get("stage") if isinstance(said.get("stage"), dict) else {}
            if STRUCTURE.search(str(said.get("text") or "")) or stage.get("from") is not None:
                readings.append({**s, "said": str(said.get("text") or "")})
        turn = turns.reply(conn, pid, actor, reply_to, reply["reply"].strip(), questions, ids, model_name,
                           questions[0]["topic"] if questions else answered["topic"])
    service.write_markdown(conn, project)
    return {"turn": turn, "stored": written["stored"], "downgraded": written["downgraded"], "refused": refused,
            "readings": readings, "version": row["version"]}


def explored(conn: sqlite3.Connection, project: dict, reply: dict, model_name: str | None, actor: Actor,
             concept_ids: list[str] | None = None) -> dict:
    """Store explored, combined or alternative directions. Every one is `explored`: a reply selects nothing."""
    from motionboard.briefing import concepts

    assist.require(conn, project, "brief")
    pid = project["id"]
    if not store.brief_led(conn, pid):
        raise MbError("NOT_FOUND", "this project has no creative brief", hint=f"mb brief start -p {pid}")
    if concept_ids is None:
        row = store.open_version(conn, pid) or store.approved(conn, pid)
        thin = not coverage.compute(conn, pid, store.body(row) or {})["ready_for_concepts"]
        return concepts.store_set(conn, project, reply, actor, "brief", forced=thin, model_name=model_name)
    if not concept_ids:
        raise MbError("INVALID_INPUT", "name the directions this was made from: --concepts A,B")
    # Parents come from the request, never from the reply: a reply cannot claim a lineage.
    parents = [concepts.get(conn, pid, c) for c in concept_ids]
    return concepts.store_set(conn, project, reply, actor, "combined" if len(parents) > 1 else "alternative",
                              parents=parents, model_name=model_name)


def challenge(conn: sqlite3.Connection, project: dict, reply: dict, about: str | None, model_name: str | None,
              actor: Actor) -> dict:
    """Store a challenge as a structured review. It changes no entry and no concept."""
    from motionboard.briefing import concepts
    from motionboard.direction import critique

    assist.require(conn, project, "brief")
    pid = project["id"]
    if reply.get("verdict") not in critique.VERDICTS:
        raise MbError("INVALID_INPUT", f"verdict must be one of {', '.join(critique.VERDICTS)}; nothing was stored")
    stage = "brief"
    if about:
        row = store.open_version(conn, pid) or store.approved(conn, pid)
        if not any(e.get("id") == about for _, e in model.iter_entries(store.body(row) or {})):
            concepts.get(conn, pid, about)
            stage = "concept"
    findings = critique._clean_findings(reply.get("findings") or [], set())
    if reply["verdict"] != "ready" and not findings:
        raise MbError("INVALID_INPUT", f"a {reply['verdict']} challenge needs at least one finding; nothing was stored")
    with repo.tx(conn):
        cid = repo.insert(conn, "critique", {
            "project_id": pid, "stage": stage, "role": "creative_developer", "verdict": reply["verdict"],
            "summary": str(reply.get("summary") or "").strip(), "findings": findings,
            "checked": [f"about: {about}" if about else "the brief as a whole"],
            "not_checked": ["this is a model's challenge, not a verified fault"], "created_at": repo.now()}, actor)
        turns.record(conn, pid, actor, kind="challenge", topic="concepts" if stage == "concept" else "other",
                     text=str(reply.get("summary") or "").strip(), proposals=[cid], model=model_name)
    return {"critique": critique._out(repo.get(conn, "critique", cid)), "about": about, "stage": stage}
