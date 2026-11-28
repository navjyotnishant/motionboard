"""The creative brief body: twelve sections of entries, each with one provenance (Feature 004).

Two write paths, kept apart here (research R3):
- the creator path (`add`, `edit`, `confirm`, `reject`, `resolve`, `remove`) may write any provenance;
- the model path (`model_write`) writes only `inferred` or `recommended`, never changes an existing entry, and
  cannot touch `identity` or the selected direction.

The shape is `creative_brief.schema.json`, a copy of specs/004 contracts/creative-brief.schema.json kept equal by a
test. Functions here change a body in memory; `briefing.service` stores it.
"""

import copy
import json
from collections.abc import Iterator
from importlib import resources

from motionboard.db import repo
from motionboard.direction.bible import _check
from motionboard.report import MbError

SECTIONS = ("identity", "intention", "audience", "emotion", "direction", "metaphor", "characters", "boundaries",
            "preferences", "production", "open_questions", "rationale")
LIST_SECTIONS = ("intention", "audience", "metaphor", "characters", "boundaries", "preferences", "production",
                 "open_questions", "rationale")
ENTRY_SECTIONS = (*LIST_SECTIONS, "direction")  # where an entry can be added by name
TITLES = {
    "identity": "Project identity and source material", "intention": "Creative intention",
    "audience": "Target audience and intended experience", "emotion": "Emotional architecture",
    "direction": "Selected narrative and concept direction", "metaphor": "Central metaphor and visual opportunities",
    "characters": "Characters and relationships", "boundaries": "Creative boundaries and non-negotiables",
    "preferences": "Strong preferences and areas of creative freedom",
    "production": "Production constraints and identified risks",
    "open_questions": "Outstanding questions and unresolved decisions",
    "rationale": "Rationale behind major creative choices",
}
PROVENANCE = ("confirmed", "inferred", "recommended", "rejected")
MODEL_PROVENANCE = ("inferred", "recommended")
SETTLED = ("confirmed", "rejected")
LABELS = {"confirmed": "Confirmed by you", "inferred": "Motionboard's reading",
          "recommended": "Suggested, not accepted", "rejected": "Rejected"}
KINDS = {"boundaries": ("non_negotiable", "avoid"), "preferences": ("strong_preference", "creative_freedom"),
         "production": ("constraint", "risk")}
KIND_SECTION = {k: s for s, ks in KINDS.items() for k in ks}
ASPECTS = {"audience": ("who", "experience", "platform", "discovery"), "metaphor": ("central", "opportunity")}
CONFIDENCE = ("low", "medium", "high")
SLOTS = ("start", "stage", "resolution", "aftertaste")
RESOLUTIONS = ("resolved", "unresolved", "open")


def schema() -> dict:
    return json.loads(resources.files("motionboard.briefing").joinpath("creative_brief.schema.json").read_text())


def empty_body() -> dict:
    body: dict = {s: [] for s in LIST_SECTIONS}
    body.update(identity={}, emotion={}, direction={"entries": []})
    return {s: body[s] for s in SECTIONS}


def new_entry_id() -> str:
    return "E" + repo.new_id()[10:]


def is_stage(entry: dict) -> bool:
    return "label" in entry and "text" not in entry


def text_of(entry: dict) -> str:
    return entry.get("label", "") if is_stage(entry) else entry.get("text", "")


# --- reading -------------------------------------------------------------------------------------------------

def iter_entries(body: dict) -> Iterator[tuple[str, dict]]:
    """Every entry with its section, in document order."""
    for s in SECTIONS:
        v = body.get(s)
        if s in LIST_SECTIONS:
            for e in v or []:
                yield s, e
        elif s == "direction":
            for e in (v or {}).get("entries") or []:
                yield s, e
        elif s == "emotion":
            v = v or {}
            if v.get("start"):
                yield s, v["start"]
            for st in sorted(v.get("stages") or [], key=lambda x: x.get("order", 0)):
                yield s, st
            if (v.get("resolution") or {}).get("entry"):
                yield s, v["resolution"]["entry"]
            if v.get("aftertaste"):
                yield s, v["aftertaste"]


def find(body: dict, entry_id: str) -> tuple[str, dict]:
    for s, e in iter_entries(body):
        if e.get("id") == entry_id:
            return s, e
    raise MbError("NOT_FOUND", f"no entry '{entry_id}' in this brief", hint="mb brief show lists every entry id")


def _list_of(body: dict, section: str) -> list:
    if section == "direction":
        return body.setdefault("direction", {}).setdefault("entries", [])
    return body.setdefault(section, [])


# --- checks --------------------------------------------------------------------------------------------------

def structure_errors(body: dict) -> list[str]:
    root = schema()
    errors: list[str] = []
    _check(body, root, root, "brief", errors)
    return [e.replace("brief.", "", 1) for e in errors]


def validate(body: dict) -> list[str]:
    """Structure plus the rules a schema cannot say."""
    errors = structure_errors(body)
    seen: set[str] = set()
    for s, e in iter_entries(body):
        if not isinstance(e, dict):
            continue
        eid = e.get("id", "?")
        if eid in seen:
            errors.append(f"{s}: entry id {eid} is used twice")
        seen.add(eid)
        if e.get("provenance") in MODEL_PROVENANCE and not str(e.get("reasoning") or "").strip():
            errors.append(f"{s}.{eid}: an {e.get('provenance')} entry needs its reasoning")
        if e.get("kind") and e["kind"] not in KINDS.get(s, ()):
            errors.append(f"{s}.{eid}: kind '{e['kind']}' does not belong in {s}")
        if s in KINDS and not is_stage(e) and not e.get("kind"):
            errors.append(f"{s}.{eid}: needs a kind ({' or '.join(KINDS[s])})")
        if e.get("aspect") and e["aspect"] not in ASPECTS.get(s, ()):
            errors.append(f"{s}.{eid}: aspect '{e['aspect']}' does not belong in {s}")
        if (e.get("resolved") or e.get("resolved_by")) and s != "open_questions":
            errors.append(f"{s}.{eid}: only an open question can be resolved")
    stages = (body.get("emotion") or {}).get("stages") or []
    if sum(1 for st in stages if isinstance(st, dict) and st.get("peak")) > 1:
        errors.append("emotion.stages: at most one stage is the peak")
    return errors


def approval_errors(body: dict) -> list[str]:
    """What must be the creator's own before approval (research R4). Everything else may stay open."""
    errors = []
    if not any(e.get("provenance") == "confirmed" for e in body.get("intention") or []):
        errors.append("intention: the creative intention has no entry confirmed by the creator")
    if not any(e.get("provenance") == "confirmed" and e.get("aspect") == "experience"
               for e in body.get("audience") or []):
        errors.append("audience: the intended audience experience (aspect experience) has no entry confirmed by "
                      "the creator")
    return errors


def _brief(section: str, e: dict) -> dict:
    out = {"id": e.get("id"), "section": section, "text": text_of(e), "provenance": e.get("provenance")}
    for k in ("kind", "aspect", "about", "turn"):
        if e.get(k) is not None:
            out[k] = e[k]
    return out


def unconfirmed(body: dict) -> list[dict]:
    return [_brief(s, e) for s, e in iter_entries(body)
            if s != "open_questions" and e.get("provenance") in MODEL_PROVENANCE]


def open_questions(body: dict) -> list[dict]:
    return [_brief("open_questions", e) for e in body.get("open_questions") or []
            if not e.get("resolved") and e.get("provenance") != "rejected"]


# --- creator path --------------------------------------------------------------------------------------------

def _touch(entry: dict, via: str) -> dict:
    entry["updated_at"] = repo.now()
    if not is_stage(entry):
        entry["via"] = via
    return entry


def _kind_and_aspect(section: str, kind: str | None, aspect: str | None) -> None:
    if kind and kind not in KINDS.get(section, ()):
        where = KIND_SECTION.get(kind)
        raise MbError("INVALID_INPUT", f"kind '{kind}' does not belong in {section}",
                      hint=f"use --section {where}" if where else f"kinds: {', '.join(KIND_SECTION)}")
    if section in KINDS and not kind:
        raise MbError("INVALID_INPUT", f"an entry in {section} needs --kind {' or '.join(KINDS[section])}")
    if aspect and aspect not in ASPECTS.get(section, ()):
        raise MbError("INVALID_INPUT", f"aspect '{aspect}' does not belong in {section}",
                      hint=f"aspects of {section}: {', '.join(ASPECTS.get(section, ())) or 'none'}")


def add(body: dict, section: str, text: str, via: str, *, kind: str | None = None, aspect: str | None = None,
        about: str | None = None, turn: int | None = None) -> dict:
    """The creator adds an entry. It is confirmed: they said it."""
    if section not in ENTRY_SECTIONS:
        raise MbError("INVALID_INPUT", f"entries are added to: {', '.join(ENTRY_SECTIONS)}",
                      hint="identity follows the project; the emotional architecture is set with mb brief emotion")
    if not str(text or "").strip():
        raise MbError("INVALID_INPUT", "an entry needs text")
    _kind_and_aspect(section, kind, aspect)
    entry = {"id": new_entry_id(), "text": text.strip(), "provenance": "confirmed"}
    for k, v in (("kind", kind), ("aspect", aspect), ("about", about), ("turn", turn)):
        if v is not None:
            entry[k] = v
    _list_of(body, section).append(_touch(entry, via))
    return entry


def edit(body: dict, entry_id: str, text: str, via: str) -> tuple[str, dict]:
    """The creator rewrites an entry. The new words are theirs, so it becomes confirmed."""
    if not str(text or "").strip():
        raise MbError("INVALID_INPUT", "an entry needs text")
    section, e = find(body, entry_id)
    e["label" if is_stage(e) else "text"] = text.strip()
    e["provenance"] = "confirmed"
    for k in ("reasoning", "confidence", "reject_reason"):
        e.pop(k, None)
    return section, _touch(e, via)


def confirm(body: dict, entry_id: str, via: str, kind: str | None = None) -> tuple[str, dict]:
    """The creator accepts an entry, optionally into another boundary kind (which may move it to that section)."""
    section, e = find(body, entry_id)
    if kind:
        target = KIND_SECTION.get(kind)
        if not target or section not in KINDS:
            raise MbError("INVALID_INPUT", f"--kind applies to entries in {', '.join(KINDS)}",
                          hint=f"kinds: {', '.join(KIND_SECTION)}")
        e["kind"] = kind
        if target != section:
            body[section].remove(e)
            _list_of(body, target).append(e)
            section = target
    e["provenance"] = "confirmed"
    e.pop("confidence", None)
    e.pop("reject_reason", None)
    return section, _touch(e, via)


def reject(body: dict, entry_id: str, via: str, reason: str = "") -> tuple[str, dict]:
    """The creator rejects an entry. It stays in the brief as rejected, so the reason is not lost."""
    section, e = find(body, entry_id)
    e["provenance"] = "rejected"
    e.pop("confidence", None)
    if reason.strip() and not is_stage(e):
        e["reject_reason"] = reason.strip()
    return section, _touch(e, via)


def resolve(body: dict, entry_id: str, via: str, by: str | None = None) -> tuple[str, dict]:
    section, e = find(body, entry_id)
    if section != "open_questions":
        raise MbError("INVALID_INPUT", "only an open question can be resolved", hint="mb brief check lists them")
    if by:
        find(body, by)
        e["resolved_by"] = by
    e["resolved"] = True
    return section, _touch(e, via)


def remove(body: dict, entry_id: str) -> tuple[str, dict]:
    section, e = find(body, entry_id)
    if section == "emotion":
        em = body["emotion"]
        if em.get("start") is e:
            del em["start"]
        elif em.get("aftertaste") is e:
            del em["aftertaste"]
        elif (em.get("resolution") or {}).get("entry") is e:
            del em["resolution"]["entry"]
        else:
            em["stages"].remove(e)
    else:
        _list_of(body, section).remove(e)
    return section, e


def set_emotion(body: dict, arc: dict, via: str) -> dict:
    """The creator sets the emotional architecture: a start, ordered stages with one peak at most, how it resolves
    and what is left afterwards. One mood alone is a starting state, not an architecture (FR-021): it is stored as
    the start and the missing arc is left as an open question."""
    if not isinstance(arc, dict):
        raise MbError("INVALID_INPUT", "an emotional architecture is one object: start, stages, resolution, aftertaste")
    unknown = sorted(set(arc) - {"start", "stages", "resolution", "aftertaste"})
    if unknown:
        raise MbError("INVALID_INPUT", f"unknown part(s): {', '.join(unknown)}",
                      hint="parts: start, stages, resolution, aftertaste")

    def entry(value) -> dict | None:
        text = str((value.get("text") if isinstance(value, dict) else value) or "").strip()
        return _touch({"id": new_entry_id(), "text": text, "provenance": "confirmed"}, via) if text else None

    stages = arc.get("stages") or []
    if not isinstance(stages, list) or not all(isinstance(s, dict) and str(s.get("label") or "").strip()
                                               for s in stages):
        raise MbError("INVALID_INPUT", "stages is a list, and every stage needs a label (the emotion)")
    if sum(1 for s in stages if s.get("peak")) > 1:
        raise MbError("INVALID_INPUT", "an emotional architecture has one peak at most",
                      hint="mark the single moment the film builds to")
    start = entry(arc.get("start"))
    if len(stages) == 1 and not start:  # one stage alone is a mood
        start, stages = entry(stages[0]["label"]), []
    em: dict = {}
    if start:
        em["start"] = start
    built = []
    for i, s in enumerate(stages, 1):
        st = {"id": new_entry_id(), "label": str(s["label"]).strip(), "order": i, "provenance": "confirmed",
              "updated_at": repo.now()}
        for k in ("from", "to"):
            if s.get(k) is not None:
                if isinstance(s[k], bool) or not isinstance(s[k], (int, float)):
                    raise MbError("INVALID_INPUT", f"stage {i}: {k} is a time in seconds")
                st[k] = float(s[k])
        if "from" in st and "to" in st and st["to"] <= st["from"]:
            raise MbError("INVALID_INPUT", f"stage {i}: to must be after from")
        if s.get("change"):
            st["change"] = str(s["change"]).strip()
        if s.get("peak"):
            st["peak"] = True
        built.append(st)
    if built:
        em["stages"] = built
    res = arc.get("resolution")
    if res:
        res = res if isinstance(res, dict) else {"type": res}
        if res.get("type") not in RESOLUTIONS:
            raise MbError("INVALID_INPUT", f"resolution type is one of {', '.join(RESOLUTIONS)}")
        em["resolution"] = {"type": res["type"]}
        if entry(res.get("text")):
            em["resolution"]["entry"] = entry(res.get("text"))
    if entry(arc.get("aftertaste")):
        em["aftertaste"] = entry(arc.get("aftertaste"))
    if not em:
        raise MbError("INVALID_INPUT", "nothing to store: give at least a start")
    body["emotion"] = em
    single = bool(start) and not built and "resolution" not in em and "aftertaste" not in em
    if single:
        body.setdefault("open_questions", []).append(_touch({
            "id": new_entry_id(), "provenance": "recommended", "about": start["id"],
            "text": f"\"{start['text']}\" is one mood, not yet an arc. Where does the feeling turn, where does it "
                    "peak, and how does it end?",
            "reasoning": "an emotional architecture needs a progression; a single mood is stored as the start"}, via))
    return {"emotion": em, "single_mood": single}


# --- model path ----------------------------------------------------------------------------------------------

def _model_entry(p: dict, turn: int | None, downgraded: list, label: str) -> tuple[dict | None, str | None]:
    """A proposal as an entry, or the reason it is refused. Never `confirmed` or `rejected`."""
    text = str(p.get("text") or "").strip()
    if not text:
        return None, "no text"
    prov = p.get("provenance")
    if prov not in MODEL_PROVENANCE:
        downgraded.append({"text": text, "claimed": prov, "stored_as": "inferred", "where": label})
        prov = "inferred"
    reasoning = str(p.get("reasoning") or "").strip()
    if not reasoning:
        return None, "no reasoning: a reading or a suggestion must say what it rests on"
    entry = {"id": new_entry_id(), "text": text, "provenance": prov, "reasoning": reasoning,
             "updated_at": repo.now()}
    if prov == "inferred" and p.get("confidence") in CONFIDENCE:
        entry["confidence"] = p["confidence"]
    if turn is not None:
        entry["turn"] = turn
    return entry, None


def _settled(body: dict, entry_id: str | None) -> bool:
    if not entry_id:
        return False
    return any(e.get("id") == entry_id and e.get("provenance") in SETTLED for _, e in iter_entries(body))


def _model_emotion(body: dict, p: dict, entry: dict) -> dict:
    """Place an emotional-architecture proposal. A slot the creator settled is never replaced: the proposal is kept
    beside it as a suggestion about that entry."""
    stage = p.get("stage") if isinstance(p.get("stage"), dict) else {}
    slot = stage.get("slot") if stage.get("slot") in SLOTS else "stage"
    em = body.setdefault("emotion", {})
    if slot == "stage":
        order = stage.get("order")
        st = {"id": entry["id"], "label": str(stage.get("label") or entry["text"]).strip(),
              "order": order if isinstance(order, int) and not isinstance(order, bool)
              else len(em.get("stages") or []) + 1,
              "provenance": entry["provenance"], "reasoning": entry["reasoning"], "updated_at": entry["updated_at"]}
        for k in ("from", "to"):
            if isinstance(stage.get(k), (int, float)) and not isinstance(stage[k], bool):
                st[k] = float(stage[k])
        if stage.get("change"):
            st["change"] = str(stage["change"])
        if stage.get("peak") and not any(x.get("peak") for x in em.get("stages") or []):
            st["peak"] = True
        for k in ("confidence", "turn"):
            if k in entry:
                st[k] = entry[k]
        em.setdefault("stages", []).append(st)
        return st
    current = (em.get("resolution") or {}).get("entry") if slot == "resolution" else em.get(slot)
    if current and current.get("provenance") in SETTLED:
        entry.update(provenance="recommended", about=current["id"])
        entry.pop("confidence", None)
        body.setdefault("rationale", []).append(entry)
        return entry
    if slot == "resolution":
        res = em.setdefault("resolution", {})
        res["entry"] = entry
        if stage.get("resolution") in RESOLUTIONS and "type" not in res:
            res["type"] = stage["resolution"]
    else:
        em[slot] = entry
    return entry


def model_write(body: dict, proposals: list, turn: int | None = None) -> dict:
    """Store model proposals. Returns what was stored, what was downgraded and what was refused, with reasons."""
    stored, downgraded, refused = [], [], []
    for i, p in enumerate(proposals if isinstance(proposals, list) else []):
        if not isinstance(p, dict):
            refused.append({"index": i, "reason": "not an object"})
            continue
        section = p.get("section")
        if section not in (*ENTRY_SECTIONS, "emotion"):
            refused.append({"index": i, "section": section,
                            "reason": "a model reply cannot write this section" if section in SECTIONS
                            else "unknown section"})
            continue
        entry, why = _model_entry(p, turn, downgraded, f"{section}[{i}]")
        if not entry:
            refused.append({"index": i, "section": section, "reason": why})
            continue
        kind, aspect = p.get("kind") or None, p.get("aspect") or None
        if (kind and kind not in KINDS.get(section, ())) or (section in KINDS and not kind):
            refused.append({"index": i, "section": section,
                            "reason": f"kind must be one of: {', '.join(KINDS.get(section, ())) or 'none here'}"})
            continue
        if aspect and aspect not in ASPECTS.get(section, ()):
            refused.append({"index": i, "section": section, "reason": f"aspect '{aspect}' does not belong here"})
            continue
        if kind:
            entry["kind"] = kind
        if aspect:
            entry["aspect"] = aspect
        if p.get("about"):
            entry["about"] = str(p["about"])
            if _settled(body, entry["about"]):  # the creator settled that entry: this can only be a suggestion
                entry["provenance"] = "recommended"
                entry.pop("confidence", None)
        if section == "open_questions":  # Motionboard flags a decision as open; only the creator resolves one
            entry["provenance"] = "recommended"
            entry.pop("confidence", None)
        if section == "emotion":
            placed = _model_emotion(body, p, entry)
        else:
            _list_of(body, section).append(entry)
            placed = entry
        stored.append({"id": placed["id"], "section": section, "text": text_of(placed),
                       "provenance": placed["provenance"], "index": i})
    return {"stored": stored, "downgraded": downgraded, "refused": refused}


# --- changes between versions --------------------------------------------------------------------------------

_IGNORED = ("updated_at",)


def _scalars(body: dict) -> dict[str, object]:
    """Everything in a body that is not an entry, by path."""
    out: dict[str, object] = {}
    ident = body.get("identity") or {}
    for k, v in ident.items():
        if k == "references":
            for r in v or []:
                out[f"identity.references.{r.get('id')}"] = r
        elif isinstance(v, dict) and k != "measured":
            for k2, v2 in v.items():
                out[f"identity.{k}.{k2}"] = v2
        else:
            out[f"identity.{k}"] = v
    for k, v in (body.get("direction") or {}).items():
        if k != "entries":
            out[f"direction.{k}"] = v
    res = (body.get("emotion") or {}).get("resolution") or {}
    if "type" in res:
        out["emotion.resolution.type"] = res["type"]
    return out


def diff(old: dict | None, new: dict) -> dict:
    """Entries added, removed and changed by section (matched by id), plus every other difference by path."""
    old = old or empty_body()
    a = {e["id"]: (s, e) for s, e in iter_entries(old)}
    b = {e["id"]: (s, e) for s, e in iter_entries(new)}
    added: dict[str, list] = {}
    removed: dict[str, list] = {}
    changed: dict[str, list] = {}
    for eid, (s, e) in b.items():
        if eid not in a:
            added.setdefault(s, []).append(_brief(s, e))
            continue
        s0, e0 = a[eid]
        fields = {k: {"from": e0.get(k), "to": e.get(k)} for k in sorted(set(e0) | set(e))
                  if k not in _IGNORED and e0.get(k) != e.get(k)}
        if s0 != s:
            fields["section"] = {"from": s0, "to": s}
        if fields:
            changed.setdefault(s, []).append({"id": eid, "text": text_of(e), "fields": fields})
    for eid, (s, e) in a.items():
        if eid not in b:
            removed.setdefault(s, []).append(_brief(s, e))
    sa, sb = _scalars(old), _scalars(new)
    fields = [{"path": k, "from": sa.get(k), "to": sb.get(k)} for k in sorted(set(sa) | set(sb))
              if sa.get(k) != sb.get(k)]
    return {"added": added, "removed": removed, "changed": changed, "fields": fields,
            "counts": {"added": sum(map(len, added.values())), "removed": sum(map(len, removed.values())),
                       "changed": sum(map(len, changed.values())), "fields": len(fields)}}


def clone(body: dict) -> dict:
    return copy.deepcopy(body)


# --- readable view -------------------------------------------------------------------------------------------

def _line(e: dict) -> str:
    tags = [str(e[k]).replace("_", " ") for k in ("kind", "aspect") if e.get(k)]
    if is_stage(e):
        if "from" in e and "to" in e:
            span = f"{e['from']:g}s to {e['to']:g}s"
            tags.append(span if e.get("provenance") == "confirmed" else f"{span}, a reading of the time")
        if e.get("peak"):
            tags.append("peak")
    line = f"- {text_of(e)}" + (f" ({'; '.join(tags)})" if tags else "")
    if is_stage(e) and e.get("change"):
        line += f". {e['change']}"
    if e.get("resolved"):
        line += " (resolved)"
    extra = []
    if e.get("provenance") in MODEL_PROVENANCE and e.get("reasoning"):
        extra.append(f"Why: {e['reasoning']}" + (f" Confidence: {e['confidence']}." if e.get("confidence") else ""))
    if e.get("reject_reason"):
        extra.append(f"Reason: {e['reject_reason']}")
    return line + "".join(f"\n  {x}" for x in extra) + f"\n  `{e.get('id')}`"


def render_markdown(body: dict, meta: dict) -> str:
    """The readable brief. Each section groups its entries by where they came from, so a reading is never mistaken
    for a decision."""
    out = [f"# Creative brief: {meta.get('title', '')}", "",
           f"Version {meta.get('version')} ({meta.get('status')})"
           + (f", approved {meta['approved_at']}" if meta.get("approved_at") else ""), "",
           "Generated from the Motionboard database. Editing this file changes nothing.", ""]
    by_section: dict[str, list[dict]] = {}
    for s, e in iter_entries(body):
        by_section.setdefault(s, []).append(e)
    for n, s in enumerate(SECTIONS, 1):
        out += [f"## {n}. {TITLES[s]}", ""]
        if s == "identity":
            ident = body.get("identity") or {}
            fmt, sup = ident.get("format") or {}, ident.get("supplied") or {}
            out.append(f"- Title: {ident.get('title', '')}")
            if fmt:
                out.append("- Format: " + ", ".join(f"{k.replace('_', ' ')} {v}" for k, v in fmt.items() if v))
            out.append(f"- Supplied: song {'yes' if sup.get('song') else 'no'}, lyrics "
                       f"{'yes' if sup.get('lyrics') else 'no'}"
                       + (f", idea: {sup['idea']}" if sup.get("idea") else ""))
            for r in ident.get("references") or []:
                out.append(f"- Reference ({r.get('kind')}): {r.get('text') or r.get('path') or ''}"
                           + (f". {r['note']}" if r.get("note") else ""))
            out.append("")
            continue
        if s == "direction":
            d = body.get("direction") or {}
            out.append(f"- Selected concept: {d['concept_id']}" + (f" ({d['approach']})" if d.get("approach") else "")
                       if d.get("concept_id") else "- No direction selected yet.")
            out.append("")
        if s == "emotion" and ((body.get("emotion") or {}).get("resolution") or {}).get("type"):
            out += [f"- Resolution: {body['emotion']['resolution']['type']}", ""]
        entries = by_section.get(s, [])
        if not entries and s != "direction":
            out += ["Nothing yet.", ""]
        for prov in PROVENANCE:
            group = [e for e in entries if e.get("provenance") == prov]
            if group:
                out += [f"**{LABELS[prov]}**", "", *[_line(e) for e in group], ""]
    return "\n".join(out).rstrip() + "\n"
