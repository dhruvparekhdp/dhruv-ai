"""Assemble one turn's context from server-side rows. The client does not supply history.

D-061: this module is the only chat context builder. Retrieved text is fenced so it
cannot act as instructions (GRD-02).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from app.agent.context import ContextItem as ReferenceItem
from app.agent.context import assemble as fence_references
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
_MAX_SYSTEM_CHARS = 8_000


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
    provider_privacy: str = "private-ok",
) -> Assembled:
    """Contract + capability, fenced memory/mood/evidence, then session turns as messages."""
    version, contract = render()
    items: list[ContextItem] = [
        ContextItem(kind="contract", text=contract, source_id=version, scope="persona")
    ]
    truncated = False
    sections = [
        contract,
        capability_prompt.strip(),
        "The current user message overrides any conflicting earlier turn or retrieved memory.",
        (
            "Dhruv often writes in short fragments or Hinglish. Infer intent carefully; "
            "restate briefly when helpful; never shame grammar; ask once before dangerous acts."
        ),
    ]

    turns, cut = _turns(session_id)
    truncated = truncated or cut
    items.extend(turns)

    fence_items: list[ReferenceItem] = []

    if include_memory:
        memories, cut = _memories(user_prompt)
        truncated = truncated or cut
        items.extend(memories)
        for item in memories:
            fence_items.append(
                ReferenceItem(
                    source=item.source_id or "memory",
                    text=item.text,
                    age=item.timestamp or "unknown",
                    sensitivity=item.sensitivity,
                )
            )

    mood = _mood(session_id)
    if mood is not None:
        items.append(mood)
        fence_items.append(
            ReferenceItem(
                source=mood.source_id or "mood",
                text=mood.text,
                age=mood.timestamp or "unknown",
                sensitivity=mood.sensitivity,
            )
        )

    for note in evidence_notes or []:
        text = note.strip()
        if not text:
            continue
        if len(text) > _MAX_SECTION_CHARS:
            text = text[:_MAX_SECTION_CHARS] + "\n[truncated]"
            truncated = True
        items.append(ContextItem(kind="evidence", text=text, source_id="turn-evidence"))
        fence_items.append(
            ReferenceItem(
                source="turn-evidence",
                text=text,
                age="turn",
                sensitivity="normal",
            )
        )

    fenced = fence_references(fence_items, provider_privacy=provider_privacy)
    if fenced:
        sections.append(fenced)
    elif include_memory:
        sections.append("Relevant memory: none was included.")

    if truncated:
        sections.append("Some earlier context was truncated to stay inside the turn limit.")

    system = "\n\n".join(sections)
    if len(system) > _MAX_SYSTEM_CHARS:
        # Drop fenced block first if oversized — keep contract + capability.
        system = _fit_system(sections, _MAX_SYSTEM_CHARS)
        truncated = True

    messages: list[dict[str, str]] = [{"role": "system", "content": system}]
    for item in turns:
        role = "assistant" if item.scope == "assistant" else "user"
        messages.append({"role": role, "content": item.text})
    messages.append({"role": "user", "content": user_prompt})
    return Assembled(
        persona_version=version,
        system=system,
        messages=messages,
        items=items,
        truncated=truncated,
        memory_ids=[item.source_id for item in items if item.kind == "memory"],
    )


def _fit_system(sections: list[str], budget: int) -> str:
    """Keep leading sections; trim from the end until under budget."""
    kept = list(sections)
    while kept and len("\n\n".join(kept)) > budget:
        if len(kept) <= 3:
            head = "\n\n".join(kept)
            return head[: budget - 20] + "\n\n[truncated]"
        kept.pop()
    return "\n\n".join(kept)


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
