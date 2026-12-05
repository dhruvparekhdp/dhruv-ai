"""BE-FIX-02: brain and continuity schemas coexist without SQLite fights."""

from __future__ import annotations

from app.brain import candidates as brain_candidates
from app.brain import episodes as brain_episodes
from app.brain import procedures as brain_procedures
from app.continuity import candidates as continuity_candidates
from app.continuity import episodes as continuity_episodes
from app.core.db import fetch_all, get_conn, is_postgres
from app.procedures import registry as procedure_registry


def _tables() -> set[str]:
    with get_conn() as conn:
        if is_postgres():
            rows = fetch_all(
                conn,
                "SELECT table_name AS name FROM information_schema.tables "
                "WHERE table_schema = 'public'",
            )
        else:
            rows = fetch_all(
                conn,
                "SELECT name FROM sqlite_master WHERE type = 'table'",
            )
    return {str(row["name"]) for row in rows}


def test_brain_and_continuity_init_db_coexist() -> None:
    brain_episodes.init_db()
    brain_candidates.init_db()
    continuity_episodes.init_db()
    continuity_candidates.init_db()
    names = _tables()
    assert "episodes" in names
    assert "memory_candidates" in names
    assert "continuity_episodes" in names
    assert "continuity_memory_candidates" in names


def test_procedures_canonical_and_registry_tables_coexist() -> None:
    brain_procedures.init_db()
    procedure_registry.init_db()
    names = _tables()
    assert "procedures" in names  # canonical: app/brain/procedures.py
    assert "procedure_registry" in names  # renamed non-canonical registry table


def test_continuity_round_trip_uses_renamed_tables() -> None:
    continuity_episodes.init_db()
    continuity_candidates.init_db()
    stored = continuity_episodes.consolidate(
        period="day",
        starts_at="2026-12-05",
        ends_at="2026-12-05",
        summary="shipped BE-FIX-02",
        decisions=["rename tables"],
        open_threads=[],
        source_turn_ids=["turn_1"],
    )
    assert stored["summary"] == "shipped BE-FIX-02"
    pending = continuity_candidates.consider(
        "I live in Bengaluru",
        source_turn_id="turn_1",
    )
    assert pending is not None
    assert pending["status"] == "pending"
