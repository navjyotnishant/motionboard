"""Migration 0005 on a populated schema-4 database (FR-038, SC-007): the critique rebuild loses nothing, the
additive changes touch no existing value, and a failure leaves schema 4 untouched. The ten points of the plan's
"Migration safety"."""

import json
import sqlite3
from pathlib import Path

import pytest
from typer.testing import CliRunner

from motionboard.briefing import store as brief_store
from motionboard.cli import app
from motionboard.db import connection
from motionboard.db.connection import connect, current_version, latest_version, migrate

runner = CliRunner()
FIX = Path(__file__).resolve().parents[1] / "fixtures" / "almost-yours"
STAGES = ("concept", "art_direction", "plate", "rough_cut")
ROLES = ("director", "production_designer", "cinematographer", "editor", "emotion_editor", "creator")
CRITIQUE_COLUMNS = ("id", "project_id", "stage", "role", "verdict", "summary", "findings", "checked", "not_checked",
                    "art_direction_id", "created_at", "resolved_at")


def mb(*args):
    return json.loads(runner.invoke(app, [*args, "--json"]).stdout)


def rows(conn, table, order="id"):
    return [dict(r) for r in conn.execute(f"SELECT * FROM {table} ORDER BY {order}")]


def pragma(conn, what):
    return [tuple(r) for r in conn.execute(f"PRAGMA {what}")]


@pytest.fixture
def schema4(mb_home, fixtures_dir, monkeypatch):
    """A database as a Feature 003 install left it: real projects, a Bible, concepts and critiques, at schema 4."""
    monkeypatch.setenv("MB_BACKEND", "stub")
    files = connection._migration_files
    with monkeypatch.context() as m:
        m.setattr(connection, "_migration_files", lambda: [f for f in files() if f[0] <= 4])
        # A Feature 003 install had no brief tables and no code that asked about them.
        m.setattr(brief_store, "gate_problem", lambda *a: None)
        m.setattr(brief_store, "approved", lambda *a: None)
        pid = mb("project", "new", "--title", "Museum", "--song", str(fixtures_dir / "song10s.wav"),
                 "--lyrics-file", str(fixtures_dir / "lyrics.txt"), "--idea", "a museum of almosts")["project"]
        assert mb("analyze", "-p", pid)["ok"]
        assert mb("draft", "-p", pid, "--mode", "two-lovers", "--look", "origami",
                  "--shots-file", str(FIX / "shots.json"))["ok"]
        assert mb("art", "draft", "-p", pid, "--file", str(FIX / "bible.json"), "--profile", "full")["ok"]
        assert mb("art", "approve", "-p", pid)["ok"]
        other = mb("project", "new", "--title", "Other", "--song", str(fixtures_dir / "song10s.wav"))["project"]
        conn = connect()
        assert current_version(conn) == 4
        bible = conn.execute("SELECT id FROM art_direction WHERE project_id = ?", (pid,)).fetchone()[0]
        for i, title in enumerate(("Glass", "Thread", "Tide")):
            conn.execute("INSERT INTO concept(id, project_id, title, premise, hero_image_idea, sample_shots, chosen) "
                         "VALUES (?, ?, ?, ?, ?, ?, ?)",
                         (f"C{i}", pid, title, f"premise {i}", f"hero {i}", json.dumps([f"shot {i}"]), int(i == 1)))
        conn.execute("UPDATE project SET concept_id = 'C1' WHERE id = ?", (pid,))
        n = 0
        for stage in STAGES:
            for role in ROLES:
                n += 1
                conn.execute(
                    "INSERT INTO critique(id, project_id, stage, role, verdict, summary, findings, checked, "
                    "not_checked, art_direction_id, created_at, resolved_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                    (f"K{n:02d}", pid if n % 5 else other, stage, role, ("ready", "revise", "blocked")[n % 3],
                     f"summary {n}", json.dumps([{"observation": f"o{n}", "shots": [n]}]), json.dumps([f"c{n}"]),
                     json.dumps([f"n{n}"]), bible if n % 2 and n % 5 else None, f"2026-11-{n:02d}T00:00:00Z",
                     f"2026-11-{n:02d}T09:00:00Z" if n % 4 == 0 else None))
        conn.close()
    return {"pid": pid, "other": other, "bible": bible}


def test_populated_schema_4_database_migrates_without_loss(schema4, monkeypatch):
    pid, other, bible = schema4["pid"], schema4["other"], schema4["bible"]
    conn = connect()
    before = {t: rows(conn, t) for t in ("critique", "concept", "art_direction", "project", "shot")}
    info = pragma(conn, "table_info(critique)")
    fks = sorted(r[2:] for r in pragma(conn, "foreign_key_list(critique)"))
    index = pragma(conn, "index_info(critique_by_project)")
    assert len(before["critique"]) == 24

    # 1. version 5, and exactly this migration applied
    assert migrate(conn, target=5) == ["0005_creative_brief.sql"]  # 0006 is checked on its own below
    assert current_version(conn) == 5 and latest_version() == 6

    # 2. every critique row and value equal, ids included
    assert rows(conn, "critique") == before["critique"]
    # 3. same columns, order, types, defaults, NOT NULL and key
    assert pragma(conn, "table_info(critique)") == info
    assert [c[1] for c in info] == list(CRITIQUE_COLUMNS)
    # 4. same foreign keys and index; the database is sound
    assert sorted(r[2:] for r in pragma(conn, "foreign_key_list(critique)")) == fks
    assert pragma(conn, "index_info(critique_by_project)") == index
    assert pragma(conn, "foreign_key_check") == []
    assert pragma(conn, "integrity_check") == [("ok",)]
    # 6. nothing left of the rebuild
    names = [r[0] for r in conn.execute("SELECT name FROM sqlite_master")]
    assert "critique_new" not in names
    assert "critique_new" not in conn.execute("SELECT sql FROM sqlite_master WHERE name = 'critique'").fetchone()[0]

    # 7. concepts: every old value unchanged; the chosen one is selected, the rest explored
    after = rows(conn, "concept")
    for old, new in zip(before["concept"], after, strict=True):
        assert {k: new[k] for k in old} == old
        assert new["status"] == ("selected" if old["chosen"] else "explored")
        assert (new["body"], new["parents"], new["origin"], new["set_id"], new["created_at"]) == (
            "{}", "[]", "brainstorm", None, None)
    assert conn.execute("SELECT concept_id FROM project WHERE id = ?", (pid,)).fetchone()[0] == "C1"
    # 8. the Bible: every old value unchanged, no brief recorded
    for old, new in zip(before["art_direction"], rows(conn, "art_direction"), strict=True):
        assert {k: new[k] for k in old} == old and new["brief_id"] is None
    assert rows(conn, "project") == before["project"] and rows(conn, "shot") == before["shot"]
    # no project gained a brief or a consent row
    for t in ("creative_brief", "brief_turn", "project_assist", "concept_set"):
        assert rows(conn, t, "1") == []

    # 5. the CHECKs: old values still refused or accepted as before, the two new values accepted
    def add(cid, stage="concept", role="director", verdict="ready"):
        conn.execute("INSERT INTO critique(id, project_id, stage, role, verdict, created_at) VALUES (?,?,?,?,?,'x')",
                     (cid, pid, stage, role, verdict))

    for bad in ({"stage": "storyboard"}, {"role": "producer"}, {"verdict": "fine"}):
        with pytest.raises(sqlite3.IntegrityError):
            add("KBAD", **bad)
    add("KNEW", stage="brief", role="creative_developer")
    conn.execute("DELETE FROM critique WHERE id = 'KNEW'")
    conn.close()

    # 9. the commands that read these tables still work, and a project with no brief still drafts
    listed = mb("critique", "list", "-p", pid)
    assert listed["ok"] and {c["id"] for c in listed["data"]["critiques"]} == {
        c["id"] for c in before["critique"] if c["project_id"] == pid}
    assert mb("art", "show", "-p", pid)["data"]["status"] == "approved"
    chosen = mb("concepts", "choose", "-p", pid, "--concept", "C2")
    assert chosen["ok"], chosen
    assert mb("draft", "-p", pid, "--mode", "two-lovers", "--look", "origami", "--replace",
              "--shots-file", str(FIX / "shots.json"))["ok"]

    # 5 (continued). the foreign keys behave as before
    conn = connect()
    linked = [c["id"] for c in before["critique"] if c["art_direction_id"] == bible]
    assert linked
    conn.execute("DELETE FROM art_direction WHERE id = ?", (bible,))
    marks = ",".join("?" * len(linked))
    assert {r[0] for r in conn.execute(f"SELECT art_direction_id FROM critique WHERE id IN ({marks})", linked)} == {
        None}
    conn.execute("DELETE FROM project WHERE id = ?", (other,))
    assert conn.execute("SELECT count(*) FROM critique WHERE project_id = ?", (other,)).fetchone()[0] == 0
    assert conn.execute("SELECT count(*) FROM critique").fetchone()[0] == sum(
        1 for c in before["critique"] if c["project_id"] == pid)
    conn.close()


def test_a_failure_mid_migration_leaves_schema_4_and_every_row(schema4, monkeypatch):
    # 10. the last statement fails after the critique table was already rebuilt: all of it must roll back
    conn = connect()
    before = {t: rows(conn, t) for t in ("critique", "concept", "art_direction")}
    tables = sorted(r[0] for r in conn.execute("SELECT name FROM sqlite_master"))
    files = connection._migration_files
    monkeypatch.setattr(connection, "_migration_files", lambda: [
        (v, n, sql + "\nINSERT INTO no_such_table VALUES (1);" if v == 5 else sql) for v, n, sql in files()])
    with pytest.raises(sqlite3.OperationalError):
        migrate(conn)
    assert current_version(conn) == 4
    assert sorted(r[0] for r in conn.execute("SELECT name FROM sqlite_master")) == tables
    assert {t: rows(conn, t) for t in before} == before
    assert "brief" not in conn.execute("SELECT sql FROM sqlite_master WHERE name = 'critique'").fetchone()[0]
    monkeypatch.undo()
    assert migrate(conn) == ["0005_creative_brief.sql", "0006_ads_quality.sql"] and current_version(conn) == 6
    assert rows(conn, "critique") == before["critique"]
    conn.close()
