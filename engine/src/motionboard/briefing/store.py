"""Reading creative brief versions. Writes go through briefing.service."""

import json
import sqlite3


def _row(conn: sqlite3.Connection, sql: str, args: tuple) -> dict | None:
    r = conn.execute(sql, args).fetchone()
    return dict(r) if r else None


def approved(conn: sqlite3.Connection, project_id: str) -> dict | None:
    return _row(conn, "SELECT * FROM creative_brief WHERE project_id = ? AND status = 'approved'", (project_id,))


def open_version(conn: sqlite3.Connection, project_id: str) -> dict | None:
    return _row(conn, "SELECT * FROM creative_brief WHERE project_id = ? AND status IN ('draft', 'in_review')",
                (project_id,))


def latest(conn: sqlite3.Connection, project_id: str) -> dict | None:
    return _row(conn, "SELECT * FROM creative_brief WHERE project_id = ? ORDER BY version DESC LIMIT 1", (project_id,))


def by_version(conn: sqlite3.Connection, project_id: str, version: int) -> dict | None:
    return _row(conn, "SELECT * FROM creative_brief WHERE project_id = ? AND version = ?", (project_id, version))


def by_id(conn: sqlite3.Connection, brief_id: str | None) -> dict | None:
    return _row(conn, "SELECT * FROM creative_brief WHERE id = ?", (brief_id,)) if brief_id else None


def versions(conn: sqlite3.Connection, project_id: str) -> list[dict]:
    return [dict(r) for r in conn.execute("SELECT * FROM creative_brief WHERE project_id = ? ORDER BY version",
                                          (project_id,))]


def body(row: dict | None) -> dict | None:
    return json.loads(row["body"] or "{}") if row else None


def brief_led(conn: sqlite3.Connection, project_id: str) -> bool:
    return latest(conn, project_id) is not None


def gate_problem(conn: sqlite3.Connection, project_id: str) -> str | None:
    """A project that has a brief needs an approved one before its storyboard. No brief never blocks."""
    if brief_led(conn, project_id) and not approved(conn, project_id):
        return "approve the creative brief first (mb brief approve after the creator says yes)"
    return None
