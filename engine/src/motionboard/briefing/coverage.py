"""What the brief already holds, per topic and boundary kind (research R6). Deterministic, so "do not ask again"
can be checked: a topic with an entry confirmed by the creator is covered, and a topic they skipped is closed
until they come back to it."""

import sqlite3

from motionboard.briefing import model, turns

TOPICS = ("intent", "emotion", "story", "visual", "audience")
SECTION_TOPIC = {"intention": "intent", "emotion": "emotion", "direction": "story", "characters": "story",
                 "metaphor": "visual", "audience": "audience"}


def compute(conn: sqlite3.Connection, project_id: str, body: dict) -> dict:
    skipped = turns.skipped_topics(conn, project_id)
    history = turns.listing(conn, project_id)
    topic_of_turn = {t["seq"]: t["topic"] for t in history}
    # A skipped or left-open question knows its own topic: the creator's skip turn names the entry it made.
    topic_of_entry = {eid: t["topic"] for t in history if t["speaker"] == "creator" and t["kind"] in ("skip", "note")
                      for eid in t["proposals"]}
    topics = {t: {"confirmed": 0, "inferred": 0, "open": 0, "skipped": t in skipped, "covered": False} for t in TOPICS}
    kinds = {k: {"confirmed": 0, "inferred": 0} for k in model.KIND_SECTION}
    for section, e in model.iter_entries(body):
        prov = e.get("provenance")
        bucket = "confirmed" if prov == "confirmed" else "inferred" if prov in model.MODEL_PROVENANCE else None
        if section == "open_questions":
            topic = topic_of_entry.get(e.get("id")) or topic_of_turn.get(e.get("turn"))
            if topic in topics and not e.get("resolved") and prov != "rejected":
                topics[topic]["open"] += 1
            continue
        if not bucket:
            continue
        if section in SECTION_TOPIC:
            topics[SECTION_TOPIC[section]][bucket] += 1
        if e.get("kind") in kinds:
            kinds[e["kind"]][bucket] += 1
    for t in topics.values():
        t["covered"] = t["confirmed"] > 0
    feeling = topics["emotion"]["confirmed"] + topics["emotion"]["inferred"] + sum(
        1 for e in body.get("audience") or [] if e.get("aspect") == "experience" and e.get("provenance") != "rejected")
    missing = ([] if topics["intent"]["confirmed"] else ["a creative intention confirmed by the creator"]) + (
        [] if feeling else ["the intended feeling (emotional architecture or audience experience)"])
    return {"topics": topics, "boundaries": kinds, "skipped": skipped,
            "askable": [t for t in TOPICS if not topics[t]["covered"] and not topics[t]["skipped"]],
            "ready_for_concepts": len(missing) < 2, "missing": missing}
