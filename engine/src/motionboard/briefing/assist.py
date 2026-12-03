"""Project consent for AI-assisted work, and the one gate project material passes through (research R16, R23, R24).

One row per project in `project_assist` holds the consent state for every Motionboard-controlled AI workflow at
every entry point: the Studio's discovery and Quick Start, the command line, and the chat skills. Only `change`
writes it, and only `mb assist` calls `change`: no prompt, reply or other command can grant consent.

`require` is the single check every gated command uses. `context` is the only way a skill obtains project
material: text and numbers, never a media file. Local paths in that text are filtered by `scrub()` wherever they can
be recognised; that is a filter, not a guarantee, and `disclosure()` says exactly what it does and does not catch.
"""

import json
import re
import sqlite3
from pathlib import Path
from urllib.parse import unquote

from motionboard.briefing import sources, store
from motionboard.db import repo
from motionboard.db.events import Actor
from motionboard.report import MbError

ACTIONS = ("allow", "decline", "pause", "resume", "allow-visual", "revoke-visual")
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
    # Never sent: guaranteed by construction. No prompt or bundle reads a media file.
    ("Song audio, any audio file", (), "never"),
    ("Reference images, plates, clips, any media file", (), "never"),
)

# Not guarantees, so kept apart from "never": what is filtered out of the text that is sent, what the filter cannot
# catch, and what the creator must keep out. SCRUB_RULES names every kind of path scrub() removes, one entry per
# rule below; FILTERED is built from it, so the disclosure cannot describe a rule the code does not have.
SCRUB_RULES = (
    ("known", "the project folder, the song file and your home folder, wherever they appear"),
    ("file_uri", "file: links"),
    ("local_host", "links to this Mac or your local network (localhost, 127.x, 0.0.0.0, [::1], *.local), with or "
                   "without http://"),
    ("windows", "Windows drive and network paths (C:\\..., \\\\server\\share)"),
    ("home_relative", "home, current and parent folder paths (~/..., ./..., ../...)"),
    ("absolute", "absolute Unix paths (/Volumes/..., /opt/...)"),
    ("relative_file", "relative paths that end in a file name (notes/draft.txt)"),
)
FILTERED = ("Local paths are removed from the text wherever they can be recognised: "
            + "; ".join(d for _, d in SCRUB_RULES) + ". Web links (https://..., navaan.online/...) are kept.")
LIMITS = ("This is a filter, not a guarantee: a bare file name (lyrics-v2.txt) or a relative folder with no file name "
          "(plates/inbox) can read like ordinary words, so it may be sent as written.")
CAUTION = ("Text you write is sent as you wrote it. Motionboard never adds its own keys or session token to a call, "
           "but it does not look for passwords, API keys or tokens in lyrics, notes or other fields: do not put "
           "them there.")


def manifest(kind: str) -> list[dict]:
    """What a prompt or bundle of this kind contains, and what it never does."""
    return [{"content": content, "sent": kind in kinds, **({"note": note} if note else {})}
            for content, kinds, note in _MANIFEST]


def disclosure() -> dict:
    """The canonical privacy disclosure: what is never sent (guaranteed), what is filtered from the text that is
    sent, what the filter cannot catch, and what the creator must keep out of their text themselves."""
    return {"never": [c for c, _, note in _MANIFEST if note == "never"], "filtered": FILTERED, "limits": LIMITS,
            "caution": CAUTION}


def disclosure_line() -> str:
    """The same disclosure in one line, for command-line reports."""
    return ("never sent: " + "; ".join(disclosure()["never"]).lower() + ". Local paths are filtered where they can "
            "be recognised, not guaranteed: a bare file name or a relative folder with no file name may remain. Text "
            "is sent as written and typed passwords, API keys or tokens are not detected")


def sends(kind: str) -> dict:
    """The manifest and the disclosure, as every prompt, bundle and refusal reports them."""
    return {"sends": manifest(kind), "disclosure": disclosure()}


def state(conn: sqlite3.Connection, project_id: str) -> dict:
    row = repo.get(conn, "project_assist", project_id, key="project_id") or {}
    out = {"assist": row.get("assist", "not_asked"), "paused": bool(row.get("paused", 0)),
           "allowed_at": row.get("allowed_at"), "via": row.get("allowed_via"), "note": row.get("note", ""),
           "updated_at": row.get("updated_at"), "visual": bool(row.get("visual", 0)),
           "visual_at": row.get("visual_at"), "visual_note": row.get("visual_note", "")}
    out["active"] = out["assist"] == "allowed" and not out["paused"]
    out["visual_active"] = out["active"] and out["visual"]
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
    if action in ("pause", "resume", "allow-visual") and now["assist"] != "allowed":
        raise MbError("INVALID_INPUT", f"nothing to {action}: AI assistance is not allowed for this project",
                      hint="mb assist --allow after the creator says yes")
    ts = repo.now()
    fields = {"allowed_via": via, "note": note, "updated_at": ts}
    if action == "allow-visual":  # a separate yes: the crew may look at plates and frames from takes to review them
        fields = {"visual": True, "visual_at": ts, "visual_note": note, "updated_at": ts}
    elif action == "revoke-visual":
        fields = {"visual": False, "visual_note": note, "updated_at": ts}
    elif action == "allow":
        fields.update(assist="allowed", paused=False, allowed_at=ts)
    elif action == "decline":
        fields.update(assist="declined", paused=False, visual=False)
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
        data={"assist": st["assist"], "paused": st["paused"], **sends(kind)})


# --- local path removal ---------------------------------------------------------------------------------------
# Every text given to a model or handed to a crew skill passes through scrub(). It removes anything that names a
# place on this machine, wherever it appears (the creator's notes, lyrics, crew documents, the brief), and keeps
# web links and ordinary words. Rules, in order:
#   1. the project folder, the song file and the home folder, exactly (also when the creator typed them);
#   2. file: URIs, and links to this machine (localhost, 127.x, ::1, 0.0.0.0, *.local), with or without http://;
#   3. other links, with or without http(s)://, are kept as they are, unless they carry a path of rule 1;
#   4. absolute paths: "/" plus at least two parts ("/Volumes/Music/a.wav", "/tmp/x"), or one part under a
#      known root ("/Users", "/Volumes", "/tmp", ...); spaces only between plain words ("/My Music/take 1.wav");
#   5. "~/..." and "~name/...", "./..." and "../...", Windows drive and network paths;
#   6. relative paths that end in a file name ("plates/shot-01.png", "audio/segment.wav").
# A lone slash between words ("and/or", "24/7", "AC/DC", "I fall / you rise") is not a path and stays.
# The boundary: a path is removed when it can be recognised as one. A bare file name ("take1.wav") and a relative
# path with no file name ("plates/inbox") read the same as ordinary words, so they are left as written; the consent
# manifest and docs/creative-brief.md say so.

_ROOTS = ("Users", "Volumes", "tmp", "private", "var", "home", "opt", "etc", "mnt", "media", "Applications",
          "Library", "System", "usr", "srv", "root", "dev", "net", "Network", "cores")
_SEG = r"[^\s/\\\"'<>|`\x00]+"
_WORD = r"[\w.&+'-]+"  # a folder or file name part that may sit next to a space ("My Music", "take 1.wav")
_EXT = r"\.[A-Za-z][A-Za-z0-9]{0,4}\b"
_PARTS = rf"(?:/(?:{_WORD}(?: {_WORD})+|{_SEG})(?=/))"  # a middle part: spaces only between plain words
_LAST = rf"(?:/{_WORD}(?: {_WORD})*{_EXT}|/{_SEG})"  # a last part: spaces only if it ends in a file name
_LEAD = r"(?<![\w:/.~\\-])"  # a path starts at a word boundary, never inside a link or a word
_URL = re.compile(r"\b[a-zA-Z][a-zA-Z0-9+.-]*://[^\s\"'<>`\x00]+")
_TLDS = ("com|org|net|io|co|ai|app|dev|me|tv|fm|be|ly|gl|so|to|uk|us|ca|au|de|fr|es|it|nl|in|jp|online|music|art|"
         "studio|xyz|info|edu|gov|link|site|page|video|band|audio")
_WEB = re.compile(rf"(?<![\w@/.~-])(?:www\.[\w-]+(?:\.[\w-]+)+|[\w-]+(?:\.[\w-]+)*\.(?:{_TLDS}))(?::\d+)?/"
                  r"[^\s\"'<>`\x00]*", re.I)  # a link written without http(s)://
_LOCAL_WEB = re.compile(r"(?<![\w@/.~-])(?:localhost|127(?:\.\d+){3}|0\.0\.0\.0|\[::1\]|"
                        r"[\w-]+(?:\.[\w-]+)*\.local(?![\w-]|\.[\w-]))"
                        r"(?::\d+)?(?:[/?#][^\s\"'<>`\x00]*)?", re.I)  # this machine or the local network, without http://
_FILE_URI = re.compile(r"\bfile:(?://)?[^\s\"'<>`\x00]*", re.I)
_LOCAL_HOST = re.compile(r"^(?:[a-z][a-z0-9+.-]*://)?(?:[^/@\s]*@)?(?:localhost|127(?:\.\d+){3}|0\.0\.0\.0|\[::1\]|"
                         r"[^/:\s]+\.local)(?::\d+)?(?:[/?#]|$)", re.I)
_ABSOLUTE = re.compile(_LEAD + rf"{_PARTS}+{_LAST}|" + _LEAD + rf"/(?:{'|'.join(_ROOTS)})\b/?")
_TILDE = re.compile(_LEAD + rf"~[\w.-]*{_PARTS}*{_LAST}")
_DOTTED = re.compile(_LEAD + rf"\.{{1,2}}/(?:{_SEG}/)*{_SEG}")
_WINDOWS = re.compile(r"(?<![\w])(?:[A-Za-z]:[\\/]|\\\\[\w.$-]+\\)[^\s\"'<>|`\x00]*")
_RELATIVE = re.compile(_LEAD + r"(?:[\w.-]+/)+[\w.-]*\.[A-Za-z][A-Za-z0-9]{0,4}\b")
_TRAILING = ".,;:!?)]}"


def _paths(project: dict) -> list[str]:
    known = {project.get("folder"), project.get("song_path"), str(Path.home())}
    return sorted((p for p in known if p and len(p) > 1), key=len, reverse=True)


def _cut(m: re.Match) -> str:
    """Replace a match, keeping sentence punctuation that followed the path."""
    s = m.group(0)
    tail = len(s) - len(s.rstrip(_TRAILING))
    return REMOVED + (s[len(s) - tail:] if tail else "")


def scrub(text: str, project: dict) -> str:
    """Remove local paths from text that is about to be given to a model (rules above)."""
    if not text:
        return text
    exact = _paths(project)
    for p in exact:
        text = text.replace(p, REMOVED)
    text = _FILE_URI.sub(_cut, text)
    text = _LOCAL_WEB.sub(_cut, text)
    links: list[str] = []

    def keep(m: re.Match) -> str:
        url = m.group(0)
        if _LOCAL_HOST.match(url) or any(p in unquote(url) for p in exact):
            return _cut(m)
        links.append(url)
        return f"\x00{len(links) - 1}\x00"

    text = _URL.sub(keep, text)  # links are set aside so their own slashes are never read as paths
    text = _WEB.sub(keep, text)
    for rule in (_WINDOWS, _TILDE, _DOTTED, _ABSOLUTE, _RELATIVE):
        text = rule.sub(_cut, text)
    return re.sub(r"\x00(\d+)\x00", lambda m: links[int(m.group(1))], text)


def scrub_obj(obj, project: dict):
    """scrub() applied to every string in a JSON-shaped value, keys included. Works on the values themselves, so a
    path is found whatever characters it contains and the structure is never altered."""
    if isinstance(obj, str):
        return scrub(obj, project)
    if isinstance(obj, dict):
        return {scrub(k, project) if isinstance(k, str) else k: scrub_obj(v, project) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [scrub_obj(v, project) for v in obj]
    return obj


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
    return {"role": role, "material": scrub_obj(material, project), **sends("context")}


VISUAL_SENDS = ("the project's plates and frames taken from its clips, so the crew can review them; nothing is sent "
                "anywhere else, and audio is never included")


def require_visual(conn: sqlite3.Connection, project: dict) -> dict:
    """Refuse unless the creator allowed visual review for this project (on top of active assistance)."""
    st = require(conn, project, "context")
    if st["visual"]:
        return st
    raise MbError("CONSENT_REQUIRED", "visual review is not allowed for this project: images and video stay with "
                  "the creator", hint="tell the creator the model would then see " + VISUAL_SENDS + ", and on "
                  "their explicit yes run mb assist -p " + project["id"] + ' --allow-visual --note "<their words>"')
