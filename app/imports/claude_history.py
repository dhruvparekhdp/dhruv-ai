"""Local-first extraction from a Claude export.

The raw archive never leaves the machine that holds it. A local model reads
only the user's own messages and proposes memory candidates; every proposal
must quote its evidence verbatim from those messages, so a fabricated memory
cannot reach the review queue. Assistant text is never parsed for candidates.

This module is stdlib-only on purpose: it runs on the private Tailscale box,
next to Ollama and the export, not on the machine that serves the app.
"""

from __future__ import annotations

import hashlib
import json
import re
import urllib.error
import urllib.request
import zipfile
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

MAX_CONVERSATIONS_BYTES = 256 * 1024 * 1024
MAX_MESSAGE_CHARS = 1_200
DEFAULT_BATCH_SIZE = 10
VALID_TYPES = frozenset({"fact", "preference", "hypothesis"})
VALID_SCOPES = frozenset({"user", "project"})
# Deep-profile buckets. They only label the review card; the store still keeps
# the coarse type, so an unknown bucket must never fail a good proposal.
CATEGORIES = frozenset({
    "identity", "career", "business", "project", "family", "goal",
    "preference", "tool", "habit", "constraint", "other",
})

_WHITESPACE = re.compile(r"\s+")
_COMPACT = re.compile(r"[^a-z0-9]+")
# Never proposed, even when the model thinks it is durable. These are the
# categories the brain plan keeps out of memory entirely (D-042, PRV-07).
_PRIVATE = re.compile(
    r"(?i)\b(diagnos\w*|medication|therapy|depressed|suicidal|salary|bank account|"
    r"my partner|dating|aadhaar|pan number|passport)\b"
)

SYSTEM_PROMPT = """You extract durable memory about Dhruv from his own messages.

Rules:
- Record only what stays true beyond this conversation: who he is, durable
  preferences, standing rules or decisions, ongoing projects and their context.
- Do not record tasks, requests, one-off instructions, formatting changes, or
  anything he asked to be done. Work is not memory.
- Ignore questions, greetings, small talk, and anything he merely quoted,
  imagined, or asked about.
- Never attribute to him something he did not state about himself.
- Skip secrets, credentials, account or salary figures, medical details, and
  information about other people.
- Each value is one self-contained sentence that still makes sense without the
  conversation. Write it in the third person ("Dhruv prefers ...").
- evidence must be copied verbatim from exactly one numbered message, at most
  160 characters. If you cannot quote it, do not propose it.
- An empty list is the correct answer when nothing durable is stated.

Return JSON: {"candidates": [{"value": str, "type": "fact"|"preference"|
"hypothesis", "scope": "user"|"project", "confidence": number,
"evidence": str}]}"""

DEEP_SYSTEM_PROMPT = """You maintain a private profile of Dhruv from his own messages.

Extract personal facts he states about himself:
- career: employer, role, package, experience, skills, certifications
- identity: city, age, education, languages, family
- business and projects: ventures, clients, side income, stack, state
- goals and plans: job search, learning, relocation, timelines
- preferences: tools, formats, working style, communication
- habits and constraints: schedule, devices, budget

Never output these:
- requests or instructions ("add a column", "convert this", "make a dashboard")
- what Dhruv asked the assistant to produce, or what he is doing in this chat
- questions, greetings, opinions about the assistant
- anything only the assistant said

A request may reveal a lasting fact; rewrite it, do not summarise it:
- "can you add the ageing column" -> nothing
- "i am attaching the invoices here" -> "Dhruv handles client invoicing at work" (career)
- "i will always go in product company on direct payroll or i am sitting here at
  16.5lpa" -> "Dhruv works at a product company on direct payroll at 16.5 LPA" (career)
- "mummy actually runs the business on joint account" -> "Dhruv's mother runs a
  business with him on its joint account" (family)

Rules:
- One atomic fact per item, third person, self-contained. Keep numbers, names,
  places and dates exactly as stated.
- evidence must be copied verbatim from exactly one numbered message, at most
  160 characters. If you cannot quote it, do not propose it.
- Skip secrets, credentials, account numbers, Aadhaar/PAN/passport numbers,
  medical diagnoses, and private details about other people.
- Do not guess. An empty list is the correct answer for task-only messages.

Return JSON: {"facts": [{"value": str, "category": "identity"|"career"|
"business"|"project"|"family"|"goal"|"preference"|"tool"|"habit"|"constraint",
"type": "fact"|"preference", "scope": "user"|"project", "confidence": number,
"evidence": str}]}"""

REVIEW_PROMPT = """You are a strict reviewer of proposed long-term memories about Dhruv.

For each proposal decide whether it is DURABLE or a TASK.

DURABLE: stays true months from now - identity, a stable preference, a standing
rule, a decision that governs future work, or lasting project context.
TASK: a request to do work now, a layout or formatting choice for one
deliverable, small talk, or a restatement of the conversation.

Examples:
- "Dhruv prefers tabs over spaces" / evidence "I prefer tabs in every repo" -> DURABLE
- "Dhruv prefers pastel shades over red and green for corporate charts" / evidence
  "no we can't share in green and red some pastel shades may be more of corporate colours" -> DURABLE
- "Dhruv wants an ageing column in this invoice sheet" / evidence
  "can you add the ageing column from the invoice date" -> TASK
- "Dhruv prefers a dashboard with pie charts" / evidence
  "help me with a client friendly dashboard with pie charts" -> TASK
- "Dhruv wants the text of this PDF unchanged" / evidence
  "convert this in editable word file but nothing should change" -> TASK

Be strict: when in doubt, call it a TASK.
Return JSON {"durable": [numbers], "task": [numbers]}."""


class ExportError(ValueError):
    """The export cannot be read, or a proposal fails its evidence check."""


class ModelUnavailableError(ExportError):
    """The local model could not answer. Retrying smaller batches will not help."""


class BadReplyError(ExportError):
    """The model answered with something that is not the requested JSON."""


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


@dataclass
class Extractor:
    """A local Ollama chat endpoint. No hosted provider is ever used here."""

    base_url: str = "http://127.0.0.1:11434"
    model: str = "qwen3:14b"
    timeout: float = 300.0
    num_ctx: int = 8_192
    # 0 forces CPU. The box's iGPU cannot hold the 14B KV cache, and a stronger
    # reviewer is worth a slow pass.
    num_gpu: int | None = None

    def propose(self, messages: list[Message], *, deep: bool = False) -> list[dict[str, Any]]:
        """Ask the local model, halving the batch when a reply is unusable."""
        if not messages:
            return []
        raw = self._chat(
            _batch_prompt(messages),
            system=DEEP_SYSTEM_PROMPT if deep else SYSTEM_PROMPT,
            num_predict=2_000 if deep else 1_200,
        )
        try:
            parsed = _parse_facts(raw) if deep else _parse_reply(raw)
        except BadReplyError:
            if len(messages) == 1:
                raise
            middle = len(messages) // 2
            return self.propose(messages[:middle], deep=deep) + self.propose(messages[middle:], deep=deep)
        return validate_candidates(parsed, messages, deep=deep)

    def review(self, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Drop anything a second pass judges task-shaped rather than durable.

        The small local models are eager to record a request as a preference.
        Asking once more, with the evidence in view, is much cheaper than making
        the owner reject those rows by hand. A malformed verdict keeps the rows:
        losing a real memory is worse than one extra review card.
        """
        kept: list[dict[str, Any]] = []
        for start in range(0, len(rows), 10):
            chunk = rows[start : start + 10]
            try:
                verdict = _parse_object(self._chat(_review_prompt(chunk), system=REVIEW_PROMPT, num_predict=200))
            except BadReplyError:
                kept.extend(chunk)
                continue
            durable = _indices(verdict.get("durable"))
            kept.extend(row for position, row in enumerate(chunk, 1) if position in durable)
        return kept

    def _chat(self, prompt: str, *, system: str = SYSTEM_PROMPT, num_predict: int = 1_200) -> str:
        options: dict[str, Any] = {
            "temperature": 0.1,
            "num_ctx": self.num_ctx,
            "num_predict": num_predict,
        }
        if self.num_gpu is not None:
            options["num_gpu"] = self.num_gpu
        payload = {
            "model": self.model,
            "stream": False,
            "format": "json",
            "think": False,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
            "options": options,
        }
        request = urllib.request.Request(  # noqa: S310 - fixed loopback/Tailscale Ollama URL
            f"{self.base_url.rstrip('/')}/api/chat",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:  # noqa: S310
                body = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raise ModelUnavailableError(f"local model returned HTTP {exc.code}") from exc
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            raise ModelUnavailableError(f"local model is unavailable: {exc}") from exc
        message = body.get("message") if isinstance(body, dict) else None
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, str) or not content.strip():
            raise ModelUnavailableError("local model returned no content")
        return content


def load_conversations(path: Path | str) -> list[Conversation]:
    """Read a Claude export from a directory, a zip, or a conversations.json."""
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


def batch_messages(messages: list[Message], size: int = DEFAULT_BATCH_SIZE) -> Iterator[list[Message]]:
    if size < 1:
        raise ExportError("batch size must be at least 1")
    for start in range(0, len(messages), size):
        yield messages[start : start + size]


def validate_candidates(raw: list[Any], messages: list[Message], *, deep: bool = False) -> list[dict[str, Any]]:
    """Keep only proposals whose evidence really exists in a user message."""
    kept: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in raw:
        if not isinstance(item, dict):
            continue
        value = _clean_value(item.get("value"))
        if value is None:
            continue
        if value in seen:
            continue
        quote = _clean_evidence(item.get("evidence"))
        origin = _locate(quote, messages) if quote else None
        if origin is None:
            continue
        candidate_type = str(item.get("type") or "").strip().lower()
        scope = str(item.get("scope") or "").strip().lower()
        category = str(item.get("category") or "").strip().lower()
        if deep:
            if category not in CATEGORIES:
                category = "other"
            if candidate_type not in VALID_TYPES:
                candidate_type = "preference" if category in {"preference", "tool", "habit"} else "fact"
            if scope not in VALID_SCOPES:
                scope = "user"
        elif candidate_type not in VALID_TYPES or scope not in VALID_SCOPES:
            continue
        if _PRIVATE.search(value):
            continue
        seen.add(value)
        kept.append({
            "value": value,
            "candidate_type": candidate_type,
            "scope": scope,
            "confidence": _confidence(item.get("confidence")),
            "evidence": quote,
            "conversation_id": origin.conversation_id,
            "conversation_name": origin.conversation_name,
            "message_id": origin.message_id,
            "created_at": origin.created_at,
            **({"category": category} if deep else {}),
        })
    return kept


def value_key(value: str) -> str:
    """Stable dedupe key: case, punctuation and spacing do not split a fact."""
    return hashlib.sha256(_COMPACT.sub("", value.lower()).encode("utf-8")).hexdigest()


def _documents(source: Path) -> Iterator[Any]:
    if not source.exists():
        raise ExportError(f"export not found: {source}")
    if source.is_dir():
        plain = source / "conversations.json"
        if plain.is_file():
            yield from _read_json(plain)
        zips = sorted(source.glob("conversations*.zip"))
        if not zips and not plain.is_file():
            raise ExportError("no conversations.json or conversations-*.zip in the export folder")
        for archive in zips:
            yield from _read_zip(archive)
        return
    if source.suffix.lower() == ".zip":
        yield from _read_zip(source)
        return
    yield from _read_json(source)


def _read_json(path: Path) -> Iterator[Any]:
    if path.stat().st_size > MAX_CONVERSATIONS_BYTES:
        raise ExportError("conversations.json is too large")
    try:
        yield json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ExportError(f"cannot read {path.name}: {exc}") from exc


def _read_zip(path: Path) -> Iterator[Any]:
    try:
        with zipfile.ZipFile(path) as archive:
            members = [info for info in archive.infolist() if Path(info.filename).name == "conversations.json"]
            if not members:
                raise ExportError(f"{path.name} has no conversations.json")
            member = members[0]
            if member.file_size > MAX_CONVERSATIONS_BYTES:
                raise ExportError(f"{path.name} conversations.json is too large")
            yield json.loads(archive.read(member).decode("utf-8"))
    except (OSError, zipfile.BadZipFile, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ExportError(f"cannot read {path.name}: {exc}") from exc


def _conversation(item: Any) -> Conversation | None:
    if not isinstance(item, dict):
        return None
    conversation_id = str(item.get("uuid") or "").strip()
    rows = item.get("chat_messages")
    if not conversation_id or not isinstance(rows, list):
        return None
    name = str(item.get("name") or "").strip()
    created_at = str(item.get("created_at") or "")
    messages: list[Message] = []
    for row in rows:
        message = _message(conversation_id, name, row)
        if message is not None:
            messages.append(message)
    return Conversation(conversation_id, name, created_at, tuple(messages))


def _message(conversation_id: str, name: str, row: Any) -> Message | None:
    if not isinstance(row, dict):
        return None
    text = _text_of(row)
    if not text.strip():
        return None
    sender = str(row.get("sender") or "").strip().lower()
    role = "user" if sender in {"human", "user"} else "assistant" if sender == "assistant" else "other"
    return Message(
        conversation_id=conversation_id,
        conversation_name=name,
        message_id=str(row.get("uuid") or ""),
        role=role,
        text=text,
        created_at=str(row.get("created_at") or ""),
    )


def _text_of(row: dict[str, Any]) -> str:
    text = row.get("text")
    if isinstance(text, str) and text.strip():
        return text
    parts: list[str] = []
    content = row.get("content")
    if isinstance(content, list):
        for block in content:
            if isinstance(block, dict) and block.get("type") == "text" and isinstance(block.get("text"), str):
                parts.extend([block["text"]])
    return "\n".join(parts)


def _batch_prompt(messages: list[Message]) -> str:
    lines = [f"Conversation: {messages[0].conversation_name or 'untitled'}", ""]
    for index, message in enumerate(messages, 1):
        text = _WHITESPACE.sub(" ", message.text).strip()[:MAX_MESSAGE_CHARS]
        lines.append(f"[{index}] {text}")
    return "\n".join(lines)


def _parse_object(content: str) -> dict[str, Any]:
    text = content.strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\s*|\s*```$", "", text)
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as exc:
        raise BadReplyError("model reply is not JSON") from exc
    if not isinstance(parsed, dict):
        raise BadReplyError("model reply is not a JSON object")
    return parsed


def _parse_reply(content: str) -> list[Any]:
    parsed = _parse_object(content).get("candidates")
    if not isinstance(parsed, list):
        raise BadReplyError("model reply has no candidates list")
    return parsed


def _parse_facts(content: str) -> list[Any]:
    parsed = _parse_object(content).get("facts")
    if not isinstance(parsed, list):
        raise BadReplyError("model reply has no facts list")
    return parsed


def _review_prompt(rows: list[dict[str, Any]]) -> str:
    lines = ["Proposals:"]
    for position, row in enumerate(rows, 1):
        lines.append(f"[{position}] {row['value']}")
        lines.append(f"Evidence: {row['evidence']}")
    return "\n".join(lines)


def _indices(value: Any) -> set[int]:
    if not isinstance(value, list):
        return set()
    result: set[int] = set()
    for item in value:
        try:
            result.add(int(item))
        except (TypeError, ValueError):
            continue
    return result


def _clean_value(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    text = _WHITESPACE.sub(" ", value).strip().strip('"\'`')
    if len(text) < 12 or len(text) > 400 or text.endswith("?"):
        return None
    if not any(character.isalpha() for character in text):
        return None
    return text


def _clean_evidence(evidence: Any) -> str:
    if not isinstance(evidence, str):
        return ""
    return _WHITESPACE.sub(" ", evidence).strip().strip('"\'`')[:300]


def _locate(quote: str, messages: list[Message]) -> Message | None:
    needle = _COMPACT.sub("", quote.lower())
    if len(needle) < 12:
        return None
    for message in messages:
        if needle in _COMPACT.sub("", message.text.lower()):
            return message
    return None


def _confidence(value: Any) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return 0.5
    if number != number:  # NaN
        return 0.5
    return round(min(0.95, max(0.3, number)), 2)
