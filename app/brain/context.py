"""Assemble one turn's context from server-side rows. The client does not supply history."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from app.brain.persona import render
from app.core.telemetry import telemetry
from app.memory import search as memory_search

_TOKEN = re.compile(r"[a-z0-9]+")
# Vector search ranks the whole allowed corpus. A weak cosine is not a memory
# the assistant may claim it used. Keyword overlap still counts on its own.
_MIN_SIMILARITY = 0.55

_MAX_TURNS = 6
_MAX_TURN_CHARS = 1_500
_MAX_MEMORIES = 4
_MAX_SECTION_CHARS = 4_000


@dataclass
class ContextItem:
    kind: str
    text: str
    source_id: str
    timestamp: str = ""
    scope: str = ""
    confidence: float | None = None
    sensitivity: str = "normal"


@dataclass
class Assembled:
    persona_version: str
    system: str
    messages: list[dict[str, str]]
    items: list[ContextItem] = field(default_factory=list)
    truncated: bool = False
    memory_ids: list[str] = field(default_factory=list)


def assemble(
    *,
    session_id: str,
    user_prompt: str,
    capability_prompt: str,
    evidence_notes: list[str] | None = None,
    include_memory: bool = True,
) -> Assembled:
    """Contract, then this session's turns, then allowed memory, mood, and evidence."""
    version, contract = render()
    items: list[ContextItem] = [
        ContextItem(kind="contract", text=contract, source_id=version, scope="persona")
    ]
    truncated = False
    sections = [
        contract,
        capability_prompt.strip(),
        "The current user message overrides any conflicting earlier turn or retrieved memory.",
    ]

    turns, cut = _turns(session_id)
    truncated = truncated or cut
    items.extend(turns)

    if include_memory:
        memories, cut = _memories(user_prompt)
        truncated = truncated or cut
        items.extend(memories)
        if memories:
            lines = [_label(item) for item in memories]
            sections.append("Relevant memory (included in this turn):\n" + "\n".join(lines))
        else:
            sections.append("Relevant memory: none was included.")

    mood = _mood(session_id)
    if mood is not None:
        items.append(mood)
        sections.append("Explicit mood check-in (not a diagnosis):\n" + _label(mood))

    for note in evidence_notes or []:
        text = note.strip()
        if not text:
            continue
        if len(text) > _MAX_SECTION_CHARS:
            text = text[:_MAX_SECTION_CHARS] + "\n[truncated]"
            truncated = True
        items.append(ContextItem(kind="evidence", text=text, source_id="turn-evidence"))
        sections.append(text)

    if truncated:
        sections.append("Some earlier context was truncated to stay inside the turn limit.")

    messages: list[dict[str, str]] = [{"role": "system", "content": "\n\n".join(sections)}]
    for item in turns:
        role = "assistant" if item.scope == "assistant" else "user"
        messages.append({"role": role, "content": item.text})
    messages.append({"role": "user", "content": user_prompt})
    return Assembled(
        persona_version=version,
        system=messages[0]["content"],
        messages=messages,
        items=items,
        truncated=truncated,
        memory_ids=[item.source_id for item in items if item.kind == "memory"],
    )


def _label(item: ContextItem) -> str:
    confidence = "" if item.confidence is None else f" confidence={item.confidence:.2f}"
    when = f" at={item.timestamp}" if item.timestamp else ""
    return (
        f"- [{item.kind} scope={item.scope or '-'} source={item.source_id}"
        f"{confidence} sensitivity={item.sensitivity}{when}] {item.text}"
    )


def _turns(session_id: str) -> tuple[list[ContextItem], bool]:
    try:
        rows = telemetry.list_turns(session_id, limit=_MAX_TURNS + 8)
    except Exception:  # noqa: BLE001 - history must not sink the turn
        return [], False
    truncated = len(rows) > _MAX_TURNS
    chosen = rows[-_MAX_TURNS:]
    items: list[ContextItem] = []
    for row in chosen:
        user = str(row.get("user") or "")
        assistant = str(row.get("assistant") or "")
        stamp = str(row.get("created_at") or "")
        source = str(row.get("trajectory_id") or "")
        if user:
            text, cut = _clip(user)
            truncated = truncated or cut
            items.append(
                ContextItem(
                    kind="turn", text=text, source_id=source, timestamp=stamp, scope="user",
                )
            )
        if assistant:
            text, cut = _clip(assistant)
            truncated = truncated or cut
            items.append(
                ContextItem(
                    kind="turn", text=text, source_id=source, timestamp=stamp, scope="assistant",
                )
            )
    return items, truncated


def _memories(query: str) -> tuple[list[ContextItem], bool]:
    try:
        outcome = memory_search.search(query, limit=_MAX_MEMORIES + 4)
    except Exception:  # noqa: BLE001 - recall must not sink the turn
        return [], False
    query_tokens = set(_TOKEN.findall(query.lower()))
    relevant: list[ContextItem] = []
    for row in outcome.get("results") or []:
        if row.get("sensitivity") == "private" or row.get("scope") == "mission":
            continue
        text = f"{row.get('mem_key') or ''} {row.get('value') or ''}"
        overlap = bool(query_tokens & set(_TOKEN.findall(text.lower())))
        similarity = row.get("similarity")
        if not overlap and (similarity is None or float(similarity) < _MIN_SIMILARITY):
            continue
        relevant.append(
            ContextItem(
                kind="memory",
                text=f"{row.get('mem_key')}: {row.get('value')}",
                source_id=str(row.get("entry_id") or ""),
                timestamp=str(row.get("updated_at") or row.get("created_at") or ""),
                scope=str(row.get("scope") or ""),
                confidence=float(row.get("confidence") or 0),
                sensitivity=str(row.get("sensitivity") or "normal"),
            )
        )
    return relevant[:_MAX_MEMORIES], len(relevant) > _MAX_MEMORIES


def _mood(session_id: str) -> ContextItem | None:
    row = telemetry.latest_mood(session_id)
    if row is None:
        return None
    note = str(row.get("note") or "").strip()
    text = f"score {row['mood_score']}/5 ({row['mood_label']})"
    if note:
        text += f". Note: {note}"
    return ContextItem(
        kind="mood",
        text=text,
        source_id=str(row.get("checkin_id") or ""),
        timestamp=str(row.get("created_at") or ""),
        scope="session",
        confidence=1.0,
        sensitivity="normal",
    )


def _clip(text: str) -> tuple[str, bool]:
    if len(text) <= _MAX_TURN_CHARS:
        return text, False
    return text[:_MAX_TURN_CHARS] + " [truncated]", True
