"""Dated episode summaries. Raw trajectories stay the detailed record."""

from __future__ import annotations

import hashlib
import math
import re
import uuid
from typing import Any

from app.brain import candidates
from app.core.db import execute, fetch_all, fetch_one, get_conn
from app.core.telemetry import telemetry

_MAX_SUMMARY = 2_000
_TOKEN = re.compile(r"[a-z0-9]+")
_BM25_K1 = 1.5
_BM25_B = 0.75


def init_db() -> None:
    # Shared with continuity period roll-ups. A second CREATE IF NOT EXISTS
    # would leave whichever schema ran first, so both call the same migration.
    from app.brain.schema import ensure_episodes

    ensure_episodes()


def consolidate_session(session_id: str) -> dict[str, Any] | None:
    """Summarise one session. The same trajectory set returns the same episode."""
    turns = telemetry.list_turns(session_id, limit=40)
    if not turns:
        return None
    source_ids = [str(turn["trajectory_id"]) for turn in turns]
    digest = hashlib.sha256("\n".join(source_ids).encode("utf-8")).hexdigest()[:24]
    existing = _active("session", session_id, digest)
    if existing is not None:
        return existing
    previous = _latest("session", session_id)
    summary = _summarise(turns)
    episode_id = f"ep_{uuid.uuid4().hex[:16]}"
    from datetime import UTC, datetime

    created = datetime.now(UTC).isoformat(timespec="microseconds")
    with get_conn() as conn:
        if previous is not None and previous["source_hash"] != digest:
            execute(
                conn,
                "UPDATE episodes SET status = 'superseded' WHERE episode_id = ?",
                (previous["episode_id"],),
            )
        execute(
            conn,
            """
            INSERT INTO episodes (
                episode_id, source_kind, source_ref, source_ids, source_hash,
                started_at, ended_at, summary, confidence, status, source_count,
                supersedes, created_at
            ) VALUES (?, 'session', ?, ?, ?, ?, ?, ?, 0.7, 'active', ?, ?, ?)
            """,
            (
                episode_id, session_id, ",".join(source_ids), digest,
                str(turns[0]["created_at"]), str(turns[-1]["created_at"]),
                summary, len(source_ids),
                "" if previous is None else previous["episode_id"],
                created,
            ),
        )
    _propose_from_turns(turns, episode_id)
    stored = get(episode_id)
    if stored is None:
        return None
    return stored


def consolidate_recent(limit: int = 20) -> dict[str, Any]:
    """Bounded, replay-safe pass over the newest sessions."""
    written = 0
    reused = 0
    for session_id in telemetry.recent_session_ids(limit=limit):
        before = _latest("session", session_id)
        episode = consolidate_session(session_id)
        if episode is None:
            continue
        if before is not None and before["episode_id"] == episode["episode_id"]:
            reused += 1
        else:
            written += 1
    return {"written": written, "reused": reused}


def search_episodes(query: str, limit: int = 8) -> list[dict[str, Any]]:
    """Keyword search over episode summaries (BM25-style, in-process)."""
    query = (query or "").strip()
    if not query or limit < 1:
        return []

    with get_conn() as conn:
        rows = fetch_all(
            conn,
            """
            SELECT * FROM episodes
            WHERE status = 'active' AND source_kind != ''
            ORDER BY ended_at DESC, episode_id DESC LIMIT 500
            """,
            (),
        )
    docs = [_clean(row) for row in rows]
    terms = _TOKEN.findall(query.lower())
    if not terms or not docs:
        return []

    tokenised = {d["episode_id"]: _TOKEN.findall(str(d.get("summary") or "").lower()) for d in docs}
    lengths = {eid: len(toks) for eid, toks in tokenised.items()}
    avg_len = sum(lengths.values()) / len(lengths) if lengths else 0.0
    total_docs = len(docs)
    doc_freq: dict[str, int] = {}
    for term in set(terms):
        doc_freq[term] = sum(1 for toks in tokenised.values() if term in toks)

    scores: dict[str, float] = {}
    for episode_id, tokens in tokenised.items():
        score = 0.0
        length = lengths[episode_id] or 1
        for term in terms:
            freq = tokens.count(term)
            if freq == 0:
                continue
            n_q = doc_freq[term]
            idf = math.log(1 + (total_docs - n_q + 0.5) / (n_q + 0.5))
            denom = freq + _BM25_K1 * (1 - _BM25_B + _BM25_B * length / (avg_len or 1))
            score += idf * (freq * (_BM25_K1 + 1)) / denom
        if score > 0:
            scores[episode_id] = score

    ordered = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)[:limit]
    by_id = {d["episode_id"]: d for d in docs}
    out: list[dict[str, Any]] = []
    for episode_id, score in ordered:
        item = dict(by_id[episode_id])
        item["score"] = round(score, 6)
        out.append(item)
    return out


def list_episodes(limit: int = 50) -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = fetch_all(
            conn,
            """
            SELECT * FROM episodes
            WHERE status != 'deleted' AND source_kind != ''
            ORDER BY ended_at DESC, episode_id DESC LIMIT ?
            """,
            (limit,),
        )
    return [_clean(row) for row in rows]


def get(episode_id: str) -> dict[str, Any] | None:
    with get_conn() as conn:
        row = fetch_one(conn, "SELECT * FROM episodes WHERE episode_id = ?", (episode_id,))
    return _clean(row) if row else None


def delete(episode_id: str) -> bool:
    """Hide the summary. The trajectories it cites are not removed."""
    row = get(episode_id)
    if row is None or row["status"] == "deleted":
        return False
    with get_conn() as conn:
        execute(
            conn, "UPDATE episodes SET status = 'deleted' WHERE episode_id = ?", (episode_id,)
        )
    return True


def _summarise(turns: list[dict[str, Any]]) -> str:
    first = str(turns[0].get("user") or "").strip().replace("\n", " ")
    last = str(turns[-1].get("assistant") or "").strip().replace("\n", " ")
    text = (
        f"{len(turns)} turn(s). Started with: {first[:240]}. "
        f"Latest reply: {last[:240]}."
    )
    return text[:_MAX_SUMMARY]


def _propose_from_turns(turns: list[dict[str, Any]], episode_id: str) -> None:
    """Preferences noticed while consolidating stay proposals."""
    made = 0
    for turn in turns:
        user = str(turn.get("user") or "")
        if "prefer" not in user.lower() and "i like" not in user.lower():
            continue
        if "remember that" in user.lower():
            continue
        candidates.create(
            value=user[:400],
            candidate_type="preference",
            rationale=f"consolidation:{episode_id}",
            source_trajectory_id=str(turn.get("trajectory_id") or episode_id),
            dedupe_key=f"consolidation:{episode_id}",
            confidence=0.4,
        )
        made += 1
        if made >= 3:
            return


def _active(kind: str, ref: str, digest: str) -> dict[str, Any] | None:
    with get_conn() as conn:
        row = fetch_one(
            conn,
            """
            SELECT * FROM episodes
            WHERE source_kind = ? AND source_ref = ? AND source_hash = ? AND status = 'active'
            """,
            (kind, ref, digest),
        )
    return _clean(row) if row else None


def _latest(kind: str, ref: str) -> dict[str, Any] | None:
    with get_conn() as conn:
        row = fetch_one(
            conn,
            """
            SELECT * FROM episodes
            WHERE source_kind = ? AND source_ref = ? AND status = 'active'
            ORDER BY created_at DESC LIMIT 1
            """,
            (kind, ref),
        )
    return _clean(row) if row else None


def _clean(row: dict[str, Any]) -> dict[str, Any]:
    cleaned = dict(row)
    for key in ("started_at", "ended_at", "created_at"):
        if cleaned.get(key) is not None:
            cleaned[key] = str(cleaned[key])
    cleaned["confidence"] = float(cleaned.get("confidence") or 0)
    cleaned["source_ids"] = [
        part for part in str(cleaned.get("source_ids") or "").split(",") if part
    ]
    return cleaned
