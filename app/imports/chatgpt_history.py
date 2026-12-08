"""Local-first extraction from a ChatGPT export.

ChatGPT archives use a `mapping` tree inside each conversation object in
`conversations.json`. Only user-authored text is eligible for memory proposals;
assistant replies are never turned into candidate facts. This module is
stdlib-only and performs no network I/O.
"""

from __future__ import annotations

import json
import re
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.memory.secrets import secret_label

MAX_CONVERSATIONS_BYTES = 256 * 1024 * 1024

_PRIVATE = re.compile(
    r"(?i)\b(diagnos\w*|medication|therapy|depressed|suicidal|salary|bank account|"
    r"my partner|dating|aadhaar|pan number|passport)\b"
)
_OBVIOUS_SECRET_KEYS = frozenset({
    "api_key",
    "apikey",
    "access_token",
    "refresh_token",
    "password",
    "secret",
    "private_key",
    "openai_api_key",
})


class ExportError(ValueError):
    """The export cannot be read, or it contains no usable conversations."""


@dataclass(frozen=True)
class Message:
    conversation_id: str
    conversation_name: str
    message_id: str
    role: str
    text: str
    created_at: str


@dataclass(frozen=True)
class Conversation:
    conversation_id: str
    name: str
    created_at: str
    messages: tuple[Message, ...] = field(default_factory=tuple)


def load_conversations(path: Path | str) -> list[Conversation]:
    """Read a ChatGPT export from a directory, zip, or conversations.json."""
    source = Path(path)
    conversations: list[Conversation] = []
    for document in _documents(source):
        if not isinstance(document, list):
            raise ExportError("conversations.json must be a list")
        for item in document:
            conversation = _conversation(item)
            if conversation is not None:
                conversations.append(conversation)
    if not conversations:
        raise ExportError("no conversations found in the export")
    return conversations


def user_messages(conversations: list[Conversation]) -> list[Message]:
    return [message for conversation in conversations for message in conversation.messages if message.role == "user"]


def count_roles(conversations: list[Conversation]) -> dict[str, int]:
    tallies = {"user": 0, "assistant": 0, "other": 0}
    for conversation in conversations:
        for message in conversation.messages:
            tallies[message.role if message.role in tallies else "other"] += 1
    return tallies


def quarantined_user_messages(conversations: list[Conversation]) -> list[Message]:
    """User messages that fail secret or sensitive-category scans."""
    kept: list[Message] = []
    for message in user_messages(conversations):
        if _should_quarantine(message.text):
            kept.append(message)
    return kept


def scaffold_proposals(conversations: list[Conversation]) -> list[dict[str, Any]]:
    """Heuristic memory-shaped rows from user text only (review still required).

    Assistant-authored text never becomes a proposal, even when it states a
    preference. This mirrors the import rule that facts must originate from the
    owner's own messages.
    """
    proposals: list[dict[str, Any]] = []
    seen: set[str] = set()
    for message in user_messages(conversations):
        text = message.text.strip()
        if not text or _should_quarantine(text):
            continue
        if not _heuristic_durable(text):
            continue
        value = text[:500]
        if value in seen:
            continue
        seen.add(value)
        proposals.append({
            "value": value,
            "candidate_type": _candidate_type(text),
            "scope": "user",
            "confidence": 0.4,
            "evidence": text[:160],
            "conversation_id": message.conversation_id,
            "conversation_name": message.conversation_name,
            "message_id": message.message_id,
            "created_at": message.created_at,
        })
    return proposals


def _should_quarantine(text: str) -> bool:
    return bool(secret_label(text) or _PRIVATE.search(text))


def _heuristic_durable(text: str) -> bool:
    lower = text.lower()
    return any(
        phrase in lower
        for phrase in ("remember that", "i prefer", "i like", "i always", "i work at", "i live in")
    )


def _candidate_type(text: str) -> str:
    lower = text.lower()
    if "prefer" in lower or "i like" in lower:
        return "preference"
    return "fact"


def _documents(source: Path):
    if not source.exists():
        raise ExportError(f"export not found: {source}")
    if source.is_dir():
        plain = source / "conversations.json"
        if plain.is_file():
            yield from _read_json(plain)
        zips = sorted(source.glob("*.zip"))
        if not zips and not plain.is_file():
            raise ExportError("no conversations.json or zip archive in the export folder")
        for archive in zips:
            yield from _read_zip(archive)
        return
    if source.suffix.lower() == ".zip":
        yield from _read_zip(source)
        return
    yield from _read_json(source)


def _read_json(path: Path):
    if path.stat().st_size > MAX_CONVERSATIONS_BYTES:
        raise ExportError("conversations.json is too large")
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ExportError(f"cannot read {path.name}: {exc}") from exc
    _scan_obvious_keys(document)
    yield document


def _read_zip(path: Path):
    try:
        with zipfile.ZipFile(path) as archive:
            members = [info for info in archive.infolist() if Path(info.filename).name == "conversations.json"]
            if not members:
                raise ExportError(f"{path.name} has no conversations.json")
            member = members[0]
            if member.file_size > MAX_CONVERSATIONS_BYTES:
                raise ExportError(f"{path.name} conversations.json is too large")
            raw = archive.read(member).decode("utf-8")
            document = json.loads(raw)
    except (OSError, zipfile.BadZipFile, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ExportError(f"cannot read {path.name}: {exc}") from exc
    _scan_obvious_keys(document)
    yield document


def _scan_obvious_keys(value: Any, *, _depth: int = 0) -> None:
    if _depth > 12:
        return
    if isinstance(value, dict):
        for key, child in value.items():
            normalized = str(key).strip().lower().replace("-", "_")
            if normalized in _OBVIOUS_SECRET_KEYS and child not in (None, "", [], {}):
                raise ExportError("export JSON contains obvious secret key material")
            _scan_obvious_keys(child, _depth=_depth + 1)
    elif isinstance(value, list):
        for child in value:
            _scan_obvious_keys(child, _depth=_depth + 1)


def _conversation(item: Any) -> Conversation | None:
    if not isinstance(item, dict):
        return None
    mapping = item.get("mapping")
    if not isinstance(mapping, dict):
        return None
    conversation_id = str(item.get("id") or item.get("conversation_id") or "").strip()
    if not conversation_id:
        title_seed = str(item.get("title") or "untitled")
        conversation_id = f"chatgpt:{title_seed}"
    name = str(item.get("title") or "").strip()
    created_at = _timestamp(item.get("create_time"))
    messages = _messages_from_mapping(conversation_id, name, mapping)
    if not messages:
        return None
    return Conversation(conversation_id, name, created_at, tuple(messages))


def _messages_from_mapping(conversation_id: str, name: str, mapping: dict[str, Any]) -> list[Message]:
    rows: list[tuple[float, Message]] = []
    for node_id, node in mapping.items():
        if not isinstance(node, dict):
            continue
        payload = node.get("message")
        if not isinstance(payload, dict):
            continue
        text = _message_text(payload)
        if not text.strip():
            continue
        role = _message_role(payload)
        sort_key = _sort_key(payload.get("create_time"))
        rows.append(
            (
                sort_key,
                Message(
                    conversation_id=conversation_id,
                    conversation_name=name,
                    message_id=str(payload.get("id") or node_id),
                    role=role,
                    text=text,
                    created_at=_timestamp(payload.get("create_time")),
                ),
            )
        )
    rows.sort(key=lambda pair: (pair[0], pair[1].message_id))
    return [message for _, message in rows]


def _message_role(payload: dict[str, Any]) -> str:
    author = payload.get("author")
    if not isinstance(author, dict):
        return "other"
    role = str(author.get("role") or "").strip().lower()
    if role == "user":
        return "user"
    if role == "assistant":
        return "assistant"
    return "other"


def _message_text(payload: dict[str, Any]) -> str:
    content = payload.get("content")
    if not isinstance(content, dict):
        return ""
    parts = content.get("parts")
    if isinstance(parts, list):
        strings = [part for part in parts if isinstance(part, str) and part.strip()]
        if strings:
            return "\n".join(strings)
    if content.get("content_type") == "text" and isinstance(content.get("text"), str):
        return content["text"]
    return ""


def _timestamp(value: Any) -> str:
    if value in (None, ""):
        return ""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    return datetime.fromtimestamp(number, tz=timezone.utc).isoformat().replace("+00:00", "Z")


def _sort_key(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0