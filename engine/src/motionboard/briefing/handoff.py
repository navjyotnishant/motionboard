"""Brief to Bible (research R13, contracts/handoff.md). Two artifacts, never merged.

`seed` builds a starter for the Bible's identity section from the creator-confirmed entries of the approved brief,
each field traced to its entry. Readings appear only in a part marked for reference. It returns a document; the
command writes it to one file and touches no `art_direction` row.
"""

import sqlite3

from motionboard.briefing import model, store
from motionboard.report import MbError

KIND = "motionboard.art-seed.v1"
NOT_FILLED = ["world", "materials", "objects", "color", "lighting", "camera", "motifs", "motion", "constraints"]
# Which brief section each Bible identity field may be taken from, and how to pick the entry.
FIELDS = ("concept", "premise", "emotional_intention", "audience_experience", "central_metaphor",
          "song_relationship")
SECTION_OF = {"concept": "direction", "premise": "direction", "emotional_intention": "emotion",
              "audience_experience": "audience", "central_metaphor": "metaphor"}


def _candidates(body: dict, field: str, provenance: tuple[str, ...]) -> list[dict]:
    section = SECTION_OF[field]
    found = [e for s, e in model.iter_entries(body) if s == section and e.get("provenance") in provenance]
    if field == "audience_experience":
        found = [e for e in found if e.get("aspect") == "experience"]
    if field == "central_metaphor":
        found = [e for e in found if e.get("aspect") == "central"] or [e for e in found if not e.get("aspect")]
    if field == "premise":
        found = found[1:]  # the first confirmed direction entry is the concept; the next is its premise
    return found


def seed(conn: sqlite3.Connection, project: dict) -> dict:
    row = store.approved(conn, project["id"])
    if not row:
        raise MbError("GATE_NOT_APPROVED", "the Bible starter is made from an approved creative brief",
                      hint="mb brief check, then mb brief approve after the creator says yes")
    body = store.body(row) or {}
    identity, readings = {}, []
    for field in FIELDS:
        if field == "song_relationship":  # no brief section states it; the designer writes it with the creator
            identity[field] = {"value": None, "from": None, "entry": None}
            continue
        confirmed = _candidates(body, field, ("confirmed",))
        e = confirmed[0] if confirmed else None
        identity[field] = {"value": model.text_of(e) if e else None, "from": SECTION_OF[field] if e else None,
                           "entry": e["id"] if e else None}
        readings += [{"field": field, "text": model.text_of(r), "entry": r["id"], "reasoning": r.get("reasoning", ""),
                      **({"confidence": r["confidence"]} if r.get("confidence") else {})}
                     for r in _candidates(body, field, ("inferred",))]

    def confirmed_texts(section: str, kind: str | None = None) -> list[str]:
        return [model.text_of(e) for s, e in model.iter_entries(body)
                if s == section and e.get("provenance") == "confirmed" and (kind is None or e.get("kind") == kind)]

    return {
        "kind": KIND, "from_brief_version": row["version"], "identity": identity,
        "carry_forward": {
            "non_negotiable": confirmed_texts("boundaries", "non_negotiable"),
            "avoid": confirmed_texts("boundaries", "avoid"),
            "strong_preference": confirmed_texts("preferences", "strong_preference"),
            "characters": confirmed_texts("characters"),
            "production": confirmed_texts("production"),
            "intention": confirmed_texts("intention")},
        "for_reference_only": {
            "note": "Motionboard's readings and open decisions. Not direction: raise them with the creator.",
            "readings": readings,
            "open_questions": [q["text"] for q in model.open_questions(body)]},
        "not_filled": NOT_FILLED}


def bible_link(conn: sqlite3.Connection, project_id: str, art_row: dict | None) -> dict:
    """Which brief version a Bible version was built on, and whether a newer brief is approved now."""
    built_on = store.by_id(conn, (art_row or {}).get("brief_id"))
    approved = store.approved(conn, project_id)
    return {"brief_version": built_on["version"] if built_on else None,
            "brief_newer": bool(art_row and approved
                                and (built_on is None or approved["version"] > built_on["version"]))}
