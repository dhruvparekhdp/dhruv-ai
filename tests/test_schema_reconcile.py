"""SB-01: episodes and memory_candidates survive either module initialising first."""

from __future__ import annotations

from app.brain import candidates as brain_candidates
from app.brain import episodes as brain_episodes
from app.continuity.candidates import accept, consider
from app.continuity.episodes import consolidate
from app.core.db import execute, get_conn


def _create_legacy_continuity_episodes() -> None:
    with get_conn() as conn:
        execute(
            conn,
            """CREATE TABLE episodes (
                episode_id TEXT PRIMARY KEY,
                period TEXT NOT NULL,
                period_key TEXT NOT NULL UNIQUE,
                starts_at TEXT NOT NULL,
                ends_at TEXT NOT NULL,
                summary TEXT NOT NULL,
                decisions TEXT NOT NULL,
                open_threads TEXT NOT NULL,
                source_turn_ids TEXT NOT NULL,
                source_mission_ids TEXT NOT NULL,
                source_episode_ids TEXT NOT NULL,
                fingerprint TEXT NOT NULL,
                confidence TEXT NOT NULL,
                stale INTEGER NOT NULL,
                superseded_by TEXT NOT NULL,
                created_at TEXT NOT NULL
            )""",
        )


def _create_legacy_brain_episodes() -> None:
    with get_conn() as conn:
        execute(
            conn,
            """CREATE TABLE episodes (
                episode_id TEXT PRIMARY KEY,
                source_kind TEXT NOT NULL,
                source_ref TEXT NOT NULL,
                source_ids TEXT NOT NULL,
                source_hash TEXT NOT NULL,
                started_at TEXT NOT NULL,
                ended_at TEXT NOT NULL,
                summary TEXT NOT NULL,
                confidence REAL NOT NULL,
                status TEXT NOT NULL,
                source_count INTEGER NOT NULL,
                supersedes TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            )""",
        )


def _day() -> dict[str, object]:
    return consolidate(
        period="day",
        starts_at="2026-12-01",
        ends_at="2026-12-02",
        summary="Decided the schema stays one table.",
        decisions=["one episodes table"],
        open_threads=[],
        source_turn_ids=["turn-schema"],
    )


def test_legacy_continuity_episodes_accept_brain_init(env: object) -> None:
    del env
    _create_legacy_continuity_episodes()
    brain_episodes.init_db()
    from app.continuity import episodes as continuity_episodes

    continuity_episodes.init_db()
    saved = _day()
    assert saved["confidence"] == "recorded"
    assert brain_episodes.list_episodes() == []
    again = _day()
    assert again["episode_id"] == saved["episode_id"]


def test_legacy_brain_episodes_accept_continuity_init(env: object) -> None:
    del env
    _create_legacy_brain_episodes()
    from app.continuity import episodes as continuity_episodes

    continuity_episodes.init_db()
    brain_episodes.init_db()
    saved = _day()
    assert saved["episode_id"]
    assert brain_episodes.list_episodes() == []


def test_episode_init_order_is_irrelevant(env: object) -> None:
    del env
    from app.continuity import episodes as continuity_episodes

    continuity_episodes.init_db()
    brain_episodes.init_db()
    brain_episodes.init_db()
    continuity_episodes.init_db()
    saved = _day()
    assert str(saved["summary"]).startswith("Decided")


def _create_legacy_continuity_candidates() -> None:
    with get_conn() as conn:
        execute(
            conn,
            """CREATE TABLE memory_candidates (
                candidate_id TEXT PRIMARY KEY,
                body TEXT NOT NULL,
                status TEXT NOT NULL,
                source_turn_id TEXT NOT NULL,
                created_at TEXT NOT NULL
            )""",
        )


def _create_legacy_brain_candidates() -> None:
    with get_conn() as conn:
        execute(
            conn,
            """CREATE TABLE memory_candidates (
                candidate_id TEXT PRIMARY KEY,
                status TEXT NOT NULL,
                scope TEXT NOT NULL,
                mem_key TEXT NOT NULL,
                value TEXT NOT NULL,
                candidate_type TEXT NOT NULL,
                confidence REAL NOT NULL,
                sensitivity TEXT NOT NULL,
                rationale TEXT NOT NULL,
                source_trajectory_id TEXT NOT NULL DEFAULT '',
                entry_id TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            )""",
        )


def test_legacy_continuity_candidates_accept_brain_writes(env: object) -> None:
    del env
    _create_legacy_continuity_candidates()
    brain_candidates.init_db()
    from app.continuity import candidates as continuity_candidates

    continuity_candidates.init_db()
    row = brain_candidates.create(
        value="lives in Pune",
        candidate_type="fact",
        rationale="schema test",
    )
    assert row["value"] == "lives in Pune"
    pending = consider("I moved to Pune", source_turn_id="turn-schema")
    assert pending is not None
    assert pending["status"] == "pending"
    assert accept(pending["candidate_id"])["status"] == "accepted"


def test_legacy_brain_candidates_accept_continuity_writes(env: object) -> None:
    del env
    _create_legacy_brain_candidates()
    from app.continuity import candidates as continuity_candidates

    continuity_candidates.init_db()
    brain_candidates.init_db()
    pending = consider("I live in Pune", source_turn_id="turn-schema-2")
    assert pending is not None
    assert pending["status"] == "pending"
    listed = brain_candidates.list_open()
    assert listed == []
