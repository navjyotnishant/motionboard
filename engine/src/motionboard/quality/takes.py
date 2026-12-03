"""Take check (MOT-182): did the video model keep to the plate?

A take is compared with its own plate (the first frame it was made from) at five points through the clip:
- people or faces the plate does not have (a stranger walks in, a second man morphs in),
- an animal that was in the plate and is gone (the dog leaves or loses its shape),
- the picture drifting far from the plate (a morph or a new scene by the end of the shot).

Calibrated on real takes: within a good shot the Vision feature-print distance from the plate stays below about
0.65 (a time-lapse sunrise reached 0.68); takes that morphed into other people reached 0.74 to 0.85.

What it cannot see: whether an action happened (a grape that is never plucked), and a new small object (a leaf
rising out of a glass). Those stay for the creator's review, and the report says so.
"""

import json
import sqlite3
import subprocess
import tempfile
from pathlib import Path

from motionboard.db import repo
from motionboard.quality import vision

POINTS = (0.05, 0.35, 0.65, 0.85, 0.97)
DRIFT = 0.72
DRIFT_STYLIZED = 0.85  # clay, paper and felt worlds move further from their plate in a good take
NOT_SEEN = "the take check cannot see whether an action happened or a new small object appeared; watch the take"


def _duration(clip: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(clip)],
                       capture_output=True, text=True)
    return float(r.stdout.strip() or 0)


def _frames(clip: Path, workdir: Path) -> list[tuple[float, Path]]:
    dur = _duration(clip)
    out = []
    for f in POINTS:
        t = round(dur * f, 2)
        p = workdir / f"f{int(f * 100):02d}.jpg"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", str(clip), "-frames:v", "1",
                        "-q:v", "3", str(p)], capture_output=True)
        if p.exists():
            out.append((t, p))
    return out


def flags_for(plate: dict, frames: list[tuple[float, dict]], stylized: bool = False) -> list[str]:
    """The rules, separate from Vision so they can be tested with plain numbers. In a stylized look (clay, paper,
    felt) Apple Vision names made-up creatures as dogs and cats at random, so animals are not judged there."""
    flags: list[str] = []
    ph, pf, pa = plate.get("humans", 0), plate.get("faces", 0), len(plate.get("animals", []))
    more = [(t, f) for t, f in frames if f.get("humans", 0) > ph]
    if more:
        t, f = more[0]
        flags.append(f"{f['humans']} people at {t:.1f} s; the plate has {ph}: someone who is not in the shot appears")
    faces = [(t, f) for t, f in frames if f.get("faces", 0) > pf and f.get("humans", 0) <= ph]
    if faces:
        t, f = faces[0]
        flags.append(f"{f['faces']} faces at {t:.1f} s; the plate has {pf}: a face appears or changes")
    if pa and not stylized:
        gone = [(t, f) for t, f in frames if len(f.get("animals", [])) < pa]
        if gone:
            flags.append(f"the animal in the plate is not found at {gone[0][0]:.1f} s: it leaves the frame or "
                         "loses its shape")
    new_kinds = {a for _, f in frames for a in f.get("animals", [])} - set(plate.get("animals", []))
    if new_kinds and not stylized:
        flags.append(f"an animal that is not in the plate appears ({', '.join(sorted(new_kinds))})")
    far = [(t, f) for t, f in frames if f.get("distance", 0) >= (DRIFT_STYLIZED if stylized else DRIFT)]
    if far:
        t, f = far[0]
        flags.append(f"the picture drifts far from the plate by {t:.1f} s (distance {f['distance']:.2f}): "
                     "a morph or a new scene")
    return flags


def check(plate: Path, clip: Path, stylized: bool = False) -> dict:
    """Facts and flags for one take. Raises RuntimeError when Vision is not available."""
    with tempfile.TemporaryDirectory(prefix="mb-take-") as d:
        frames = _frames(clip, Path(d))
        seen = vision.analyse([plate] + [p for _, p in frames])
    plate_facts, rest = seen[0], seen[1:]
    if plate_facts.get("error"):
        raise RuntimeError(f"plate could not be read: {plate_facts['error']}")
    timed = [(t, f) for (t, _), f in zip(frames, rest, strict=True) if not f.get("error")]
    slim = lambda f: {k: f[k] for k in ("humans", "faces", "animals", "distance") if k in f}  # noqa: E731
    return {"plate": slim(plate_facts), "frames": [{"t": t, **slim(f)} for t, f in timed],
            "flags": flags_for(plate_facts, timed, stylized)}


def record(conn: sqlite3.Connection, asset_id: str, shot_id: str, result: dict) -> None:
    facts = {"plate": result["plate"], "frames": result["frames"]}
    conn.execute("INSERT INTO take_check(asset_id, shot_id, checked_at, facts, flags) VALUES (?, ?, ?, ?, ?) "
                 "ON CONFLICT(asset_id) DO UPDATE SET checked_at = excluded.checked_at, facts = excluded.facts, "
                 "flags = excluded.flags, accepted = 0",
                 (asset_id, shot_id, repo.now(), json.dumps(facts), json.dumps(result["flags"])))


def plate_of(conn: sqlite3.Connection, clip_asset: dict) -> Path | None:
    """The plate a take was rendered from (its render job's settings), else the shot's plate in use."""
    for row in conn.execute("SELECT settings FROM render_job WHERE shot_id = ? AND state = 'done' "
                            "ORDER BY ended_at DESC", (clip_asset["shot_id"],)):
        try:
            s = json.loads(row["settings"])
        except (TypeError, json.JSONDecodeError):
            continue
        if s.get("out") == clip_asset["path"] and s.get("plate") and Path(s["plate"]).exists():
            return Path(s["plate"])
    row = conn.execute("SELECT path FROM asset_version WHERE shot_id = ? AND kind = 'plate' AND active = 1",
                       (clip_asset["shot_id"],)).fetchone()
    return Path(row["path"]) if row and row["path"] and Path(row["path"]).exists() else None


def _stylized(conn: sqlite3.Connection, shot_id: str) -> bool:
    from motionboard.storyboard import templates

    p = conn.execute("SELECT p.look, p.visual_look FROM project p JOIN shot s ON s.project_id = p.id "
                     "WHERE s.id = ?", (shot_id,)).fetchone()
    if not p:
        return False
    try:
        look = templates.get_look(p["visual_look"], conn) if p["visual_look"] else None
    except Exception:  # noqa: BLE001 - an unknown look is treated by the project's realistic flag
        look = None
    return not (look.realistic if look else p["look"] == "realistic")


def check_asset(conn: sqlite3.Connection, clip_asset: dict) -> dict:
    """Run and store the check for one clip version against the plate it was rendered from."""
    plate = plate_of(conn, clip_asset)
    if plate is None:
        raise RuntimeError("the shot has no plate file to compare with")
    result = check(plate, Path(clip_asset["path"]), _stylized(conn, clip_asset["shot_id"]))
    record(conn, clip_asset["id"], clip_asset["shot_id"], result)
    return result


def get(conn: sqlite3.Connection, asset_id: str) -> dict | None:
    row = conn.execute("SELECT * FROM take_check WHERE asset_id = ?", (asset_id,)).fetchone()
    if not row:
        return None
    return {"flags": json.loads(row["flags"]), "facts": json.loads(row["facts"]), "accepted": bool(row["accepted"]),
            "checked_at": row["checked_at"]}


def accept(conn: sqlite3.Connection, asset_id: str) -> None:
    conn.execute("UPDATE take_check SET accepted = 1 WHERE asset_id = ?", (asset_id,))


def open_flags(conn: sqlite3.Connection, project_id: str) -> list[str]:
    """Flags on the takes in use that the creator has not accepted, as gate problems."""
    out = []
    for r in conn.execute(
            "SELECT s.ord, t.flags FROM shot s JOIN asset_version v ON v.shot_id = s.id AND v.kind = 'clip' "
            "AND v.active = 1 JOIN take_check t ON t.asset_id = v.id WHERE s.project_id = ? AND t.accepted = 0 "
            "ORDER BY s.ord", (project_id,)):
        for f in json.loads(r["flags"]):
            out.append(f"shot {r['ord']} take: {f}")
    return out
