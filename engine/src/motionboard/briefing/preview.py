"""Checking a model's suggestion for one brief field, the idea or the emotional architecture (a preview).

A preview is shown to the creator and stored nowhere: this module writes nothing, opens no version and records no
turn. What the suggestion is for (section, kind, aspect) comes from the creator's request, never from the reply.
Consent is checked again here, so a reply that arrives after the creator withdrew or paused consent is refused.
The creator keeps a suggestion only through their own creator path: mb brief set, mb brief idea, mb brief emotion.
"""

import sqlite3

from motionboard.briefing import assist, model
from motionboard.report import MbError

TEXT_LIMIT = 1200
IDEA_LIMIT = 1500
MAX_STAGES = 8
TIMING = "a reading of the sung lines, not a measured marker"


def _text(reply: dict, key: str, limit: int, required: bool = True) -> str:
    value = reply.get(key)
    if value is None and not required:
        return ""
    if not isinstance(value, str) or (required and not value.strip()):
        raise MbError("INVALID_INPUT", f"the reply has no usable \"{key}\"; nothing was shown or stored",
                      hint="ask again (regenerate)")
    value = value.strip()
    if len(value) > limit:
        raise MbError("INVALID_INPUT", f"the reply's \"{key}\" is longer than {limit} characters; nothing was shown "
                      "or stored", hint="ask again (regenerate)")
    return value


def field(conn: sqlite3.Connection, project: dict, reply: dict, section: str, kind: str | None,
          aspect: str | None) -> dict:
    assist.require(conn, project, "brief")
    return {"for": "field", "section": section, "field_kind": kind, "aspect": aspect,
            "text": _text(reply, "text", TEXT_LIMIT), "reasoning": _text(reply, "reasoning", TEXT_LIMIT, False)}


def idea(conn: sqlite3.Connection, project: dict, reply: dict, original: str) -> dict:
    assist.require(conn, project, "brief")
    return {"for": "idea", "original": original, "idea": _text(reply, "idea", IDEA_LIMIT),
            "kept": _text(reply, "kept", TEXT_LIMIT, False), "changed": _text(reply, "changed", TEXT_LIMIT, False),
            "reasoning": _text(reply, "reasoning", TEXT_LIMIT, False)}


def _seconds(value, limit: float | None) -> float | None:
    if value is None or isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    v = round(float(value), 2)
    return v if v >= 0 and (limit is None or v <= limit) else None


def emotion(conn: sqlite3.Connection, project: dict, reply: dict, segment_s: float | None) -> dict:
    """The arc in the shape `mb brief emotion` takes, checked by the same rules, plus which times were dropped."""
    assist.require(conn, project, "brief")
    stages = reply.get("stages")
    if not isinstance(stages, list) or not 2 <= len(stages) <= MAX_STAGES:
        raise MbError("INVALID_INPUT", f"the reply needs 2 to {MAX_STAGES} stages; nothing was shown or stored",
                      hint="ask again (regenerate)")
    if sum(1 for s in stages if isinstance(s, dict) and s.get("peak") is True) != 1:
        raise MbError("INVALID_INPUT", "the reply needs exactly one peak; nothing was shown or stored",
                      hint="ask again (regenerate)")
    arc: dict = {"stages": []}
    dropped = []
    for i, s in enumerate(stages, 1):
        if not isinstance(s, dict) or not str(s.get("label") or "").strip():
            raise MbError("INVALID_INPUT", f"stage {i} has no label; nothing was shown or stored",
                          hint="ask again (regenerate)")
        st: dict = {"label": str(s["label"]).strip()[:120]}
        if str(s.get("change") or "").strip():
            st["change"] = str(s["change"]).strip()[:TEXT_LIMIT]
        if s.get("peak") is True:
            st["peak"] = True
        frm, to = _seconds(s.get("from"), segment_s), _seconds(s.get("to"), segment_s)
        if frm is not None and to is not None and to > frm:
            st["from"], st["to"] = frm, to
        elif s.get("from") is not None or s.get("to") is not None:
            dropped.append(i)  # a time outside the segment, or an empty range, is left out rather than guessed
        arc["stages"].append(st)
    start = reply.get("start")
    if isinstance(start, str) and start.strip():
        arc["start"] = start.strip()[:TEXT_LIMIT]
    res = reply.get("resolution")
    if isinstance(res, dict) and res.get("type") in model.RESOLUTIONS:
        arc["resolution"] = {"type": res["type"], **({"text": str(res["text"]).strip()[:TEXT_LIMIT]}
                                                    if str(res.get("text") or "").strip() else {})}
    after = reply.get("aftertaste")
    if isinstance(after, str) and after.strip():
        arc["aftertaste"] = after.strip()[:TEXT_LIMIT]
    model.set_emotion(model.empty_body(), arc, "chat")  # the creator path's own rules, on a scratch body
    return {"for": "emotion", "arc": arc, "reasoning": _text(reply, "reasoning", TEXT_LIMIT, False),
            "times": TIMING if any("from" in s for s in arc["stages"]) else None, "dropped_times": dropped}
