"""The discovery conversation: ordered turns per project (research R7, R20).

There is no session object. The conversation is these rows, so resuming on either surface is reading them. A
creator turn with no reply is the pending turn. A Motionboard turn names the creator turn it answers, once.
"""

import json
import sqlite3

from motionboard.briefing import model, service, store
from motionboard.db import repo
from motionboard.db.events import Actor
from motionboard.report import MbError

TOPICS = ("intent", "emotion", "story", "visual", "audience", "boundaries", "concepts", "other")
RECENT = 8


def _out(row: dict) -> dict:
    return {**{k: row[k] for k in ("seq", "speaker", "kind", "topic", "text", "reply_to", "model", "surface",
                                   "created_at")},
            "questions": json.loads(row["questions"] or "[]"), "proposals": json.loads(row["proposals"] or "[]")}


def listing(conn: sqlite3.Connection, project_id: str, last: int | None = None) -> list[dict]:
    rows = [dict(r) for r in conn.execute("SELECT * FROM brief_turn WHERE project_id = ? ORDER BY seq", (project_id,))]
    return [_out(r) for r in (rows[-last:] if last else rows)]


def next_seq(conn: sqlite3.Connection, project_id: str) -> int:
    return conn.execute("SELECT coalesce(max(seq), 0) + 1 FROM brief_turn WHERE project_id = ?",
                        (project_id,)).fetchone()[0]


def by_seq(conn: sqlite3.Connection, project_id: str, seq: int) -> dict | None:
    r = conn.execute("SELECT * FROM brief_turn WHERE project_id = ? AND seq = ?", (project_id, seq)).fetchone()
    return _out(dict(r)) if r else None


def replied(conn: sqlite3.Connection, project_id: str, seq: int) -> bool:
    return conn.execute("SELECT 1 FROM brief_turn WHERE project_id = ? AND reply_to = ?",
                        (project_id, seq)).fetchone() is not None


def pending(conn: sqlite3.Connection, project_id: str) -> dict | None:
    """The last creator turn that has no reply yet."""
    r = conn.execute("SELECT * FROM brief_turn WHERE project_id = ? AND speaker = 'creator' ORDER BY seq DESC LIMIT 1",
                     (project_id,)).fetchone()
    return _out(dict(r)) if r and not replied(conn, project_id, r["seq"]) else None


def last_motionboard(conn: sqlite3.Connection, project_id: str) -> dict | None:
    r = conn.execute("SELECT * FROM brief_turn WHERE project_id = ? AND speaker = 'motionboard' "
                     "ORDER BY seq DESC LIMIT 1", (project_id,)).fetchone()
    return _out(dict(r)) if r else None


def skipped_topics(conn: sqlite3.Connection, project_id: str) -> list[str]:
    """Topics the creator skipped and has not come back to since."""
    out: dict[str, bool] = {}
    for t in listing(conn, project_id):
        if t["speaker"] == "creator":
            if t["kind"] == "skip":
                out[t["topic"]] = True
            elif t["kind"] == "answer":
                out[t["topic"]] = False
    return sorted(k for k, v in out.items() if v and k != "other")


def _insert(conn, project_id: str, actor: Actor, **fields) -> dict:
    seq = next_seq(conn, project_id)
    repo.insert(conn, "brief_turn", {"project_id": project_id, "seq": seq, "created_at": repo.now(),
                                     "surface": service.via_of(actor), **fields}, actor)
    return by_seq(conn, project_id, seq)


def _need_brief(conn, project: dict) -> None:
    if not store.brief_led(conn, project["id"]):
        raise MbError("NOT_FOUND", "this project has no creative brief", hint=f"mb brief start -p {project['id']}")


def say(conn: sqlite3.Connection, project: dict, text: str, topic: str | None, actor: Actor) -> dict:
    """Store the creator's message. It stays pending until a reply to it is stored."""
    _need_brief(conn, project)
    if not str(text or "").strip():
        raise MbError("INVALID_INPUT", "a message needs text")
    if topic and topic not in TOPICS:
        raise MbError("INVALID_INPUT", f"topic must be one of {', '.join(TOPICS)}")
    if not topic:  # an answer is about what was just asked
        asked = (last_motionboard(conn, project["id"]) or {}).get("questions") or []
        topic = asked[0]["topic"] if len(asked) == 1 else "other"
    return _insert(conn, project["id"], actor, speaker="creator", kind="answer", topic=topic, text=text.strip())


def skip(conn: sqlite3.Connection, project: dict, question: int, leave_open: bool, actor: Actor) -> dict:
    """The creator skips a question, or leaves it open for later. Either way it becomes an outstanding question in
    the brief, with the turn it came from. A skipped topic is not asked again; one left open may be."""
    _need_brief(conn, project)
    asked_turn = last_motionboard(conn, project["id"])
    asked = (asked_turn or {}).get("questions") or []
    if not 1 <= question <= len(asked):
        raise MbError("INVALID_INPUT", f"there is no question {question} to skip",
                      hint="the last Motionboard turn asked " + (f"{len(asked)} question(s)" if asked else "nothing"))
    q = asked[question - 1]
    with repo.tx(conn):
        (_, entry), _row = service.mutate(conn, project, actor, lambda b: ("open_questions", model.add(
            b, "open_questions", q["text"], service.via_of(actor), turn=asked_turn["seq"])))
        turn = _insert(conn, project["id"], actor, speaker="creator", kind="note" if leave_open else "skip",
                       topic=q.get("topic") or "other", text=q["text"], proposals=[entry["id"]])
    return {"turn": turn, "entry": entry}


def reply(conn: sqlite3.Connection, project_id: str, actor: Actor, reply_to: int, text: str, questions: list,
          proposals: list[str], model_name: str | None, topic: str) -> dict:
    """Store Motionboard's turn. Call inside the ingest transaction."""
    return _insert(conn, project_id, actor, speaker="motionboard", kind="question" if questions else "proposal",
                   topic=topic, text=text, questions=questions, proposals=proposals, reply_to=reply_to,
                   model=model_name)


def record(conn: sqlite3.Connection, project_id: str, actor: Actor, kind: str, topic: str, text: str,
           proposals: list[str], model: str | None = None) -> dict:
    """A Motionboard turn that answers no single message: an exploration or a challenge."""
    return _insert(conn, project_id, actor, speaker="motionboard", kind=kind, topic=topic, text=text,
                   proposals=proposals, model=model)
