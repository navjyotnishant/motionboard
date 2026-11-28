"""Source material for a brief: what was supplied and what was measured, kept apart (FR-003, FR-004, FR-046).

Nothing here is an interpretation. Measured values come from `song_analysis` and `project`, each with how it was
measured. Derived values are arithmetic on a measurement and say what they were derived from. Song sections are
not measured, so no section name can appear here: a statement about structure exists only as a brief entry with
provenance `inferred` (research R8).
"""

import json
import sqlite3

from motionboard.db import repo

FPS = 24  # loudness is stored per video frame (audio.analyze.FPS)
NOT_MEASURED = ["song sections and their boundaries", "key and harmony", "mood or emotion",
                "what the lyrics mean"]
WINDOW_S = 4.0
PASSAGES = 3


def loudest_passages(loudness: list[float], duration: float, fps: int = FPS) -> list[dict]:
    """The windows with the highest mean loudness, not overlapping, in time order. Level is relative, 0 to 1."""
    if not loudness or duration <= 0:
        return []
    win = max(1, int(round(min(WINDOW_S, duration / 3) * fps)))
    step = max(1, fps // 2)
    scored = [(sum(loudness[i:i + win]) / win, i) for i in range(0, max(1, len(loudness) - win + 1), step)]
    picked: list[tuple[float, int]] = []
    for level, i in sorted(scored, reverse=True):
        if all(abs(i - j) >= win for _, j in picked):
            picked.append((level, i))
        if len(picked) == PASSAGES:
            break
    return [{"from": round(i / fps, 2), "to": round(min(duration, (i + win) / fps), 2), "level": round(level, 3)}
            for level, i in sorted(picked, key=lambda x: x[1])]


def gather(conn: sqlite3.Connection, project: dict, references: list[dict] | None = None) -> dict:
    lyrics = (project.get("lyrics") or "").strip()
    supplied = {"title": project["title"], "idea": project.get("idea") or "", "aspect": project["aspect"],
                "song": bool(project.get("song_path")), "lyrics": bool(lyrics),
                "lyrics_lines": len([ln for ln in lyrics.splitlines() if ln.strip()]),
                "references": [{k: r[k] for k in ("id", "kind", "text", "note") if r.get(k)}
                               for r in references or []]}
    a = repo.get(conn, "song_analysis", project["id"], key="project_id")
    measured: list[dict] = []
    derived: list[dict] = []
    not_measured = list(NOT_MEASURED)
    start, end = project.get("segment_start"), project.get("segment_end")
    if not project.get("song_path"):
        not_measured.insert(0, "the song: none was supplied")
    elif not a or start is None or end is None:
        not_measured.insert(0, "the song: not analysed yet (mb analyze)")
    else:
        duration = round(end - start, 3)
        beats = json.loads(a["beats"] or "[]")
        lines = json.loads(a["lines"] or "[]")
        voiced = bool(a["verified_vocal_alignment"])
        measured += [
            {"name": "segment", "value": {"start": start, "end": end}, "how": "position of the working segment in "
             "the song file, in seconds"},
            {"name": "duration_s", "value": duration, "how": "length of the cut segment"},
            {"name": "tempo_bpm", "value": a["tempo_bpm"], "how": "beat tracking on the segment"},
            {"name": "beat_count", "value": len(beats), "how": "beat tracking on the segment"},
            {"name": "sung_lines", "value": len(lines), "how": "lines of the supplied lyrics placed in the segment"},
            {"name": "line_times", "value": [{"start": ln["start"], "end": ln["end"]} for ln in lines],
             "how": "matched to the voice" if voiced else "spread on the beat grid, not matched to the voice"},
        ]
        passages = loudest_passages(json.loads(a["loudness"] or "[]"), duration)
        if passages:
            derived.append({"name": "loudest_passages", "value": passages,
                            "from": "measured loudness (highest mean level over a short window)"})
    return {"supplied": supplied, "measured": measured, "derived": derived, "not_measured": not_measured}


def snapshot(conn: sqlite3.Connection, project: dict) -> dict:
    """What a saved brief keeps of the measurements, so it stays readable if the song is analysed again."""
    g = gather(conn, project)
    return {"measured": g["measured"], "derived": g["derived"], "not_measured": g["not_measured"]}
