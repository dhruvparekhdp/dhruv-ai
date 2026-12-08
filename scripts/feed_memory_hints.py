"""Verify Claude's own memory notes against Dhruv's messages, then propose.

Claude's memory is assistant-authored, so it is never a fact source (D-057).
It is useful as a checklist: the model wrote it after months of conversation and
it names things the short extraction pass missed. Every claim below has to be
supported by a verbatim fragment of a message Dhruv wrote; that fragment becomes
the evidence on the candidate. Unsupported claims are dropped.

    python scripts/feed_memory_hints.py split  --export ~/dhruv-exports/claude2-12-26 --out claims.jsonl
    python scripts/feed_memory_hints.py verify --claims claims.jsonl \
        --export ~/dhruv-exports/claude2-12-26 --out verified.jsonl
    python scripts/feed_claude_memory.py import --input verified.jsonl --apply
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
import time
import zipfile
from collections import Counter
from collections.abc import Sequence
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.imports.claude_history import (  # noqa: E402 - path setup must run first
    BadReplyError,
    Extractor,
    Message,
    load_conversations,
    user_messages,
    validate_candidates,
    value_key,
)

SPLIT_SYSTEM = """You split a private profile into atomic, checkable claims."""

SPLIT_PROMPT = """Split the profile below into atomic claims about Dhruv.

Rules:
- One fact per claim, third person, self-contained without the profile.
- Keep every name, number, date, employer and place exactly as written.
- Never merge two facts into one sentence, and never add anything not in the text.
- Skip advice, summaries of what an assistant did, and anything about other people.
- Categories: identity, career, business, project, family, goal, preference, tool,
  habit, constraint.

Return JSON {"claims": [{"text": str, "category": str}]}.

Profile:
"""

VERIFY_SYSTEM = """You check one claim about Dhruv against messages he wrote himself.

The claim comes from an assistant's notes and may be wrong or exaggerated.
Return supported=false unless Dhruv's own words state it. Do not accept a claim
just because it sounds plausible.

When supported:
- evidence: the shortest contiguous verbatim fragment (<=160 chars) from ONE message.
- value: one self-contained third-person sentence that uses only details present in
  the evidence and the messages. Never add a name, number or date that is not in the
  evidence.
- confidence: 0.5-0.95 depending on how directly he states it.

Return JSON {"supported": bool, "value": str, "evidence": str, "confidence": number}"""

_STOP = frozenset(
    {
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "been",
        "being",
        "but",
        "by",
        "can",
        "could",
        "did",
        "do",
        "does",
        "for",
        "from",
        "had",
        "has",
        "have",
        "he",
        "her",
        "here",
        "him",
        "his",
        "how",
        "i",
        "if",
        "in",
        "into",
        "is",
        "it",
        "its",
        "me",
        "more",
        "most",
        "my",
        "no",
        "not",
        "of",
        "on",
        "or",
        "our",
        "she",
        "should",
        "so",
        "some",
        "such",
        "than",
        "that",
        "the",
        "their",
        "them",
        "then",
        "there",
        "these",
        "they",
        "this",
        "those",
        "to",
        "too",
        "up",
        "us",
        "was",
        "we",
        "were",
        "what",
        "when",
        "where",
        "which",
        "who",
        "why",
        "will",
        "with",
        "would",
        "you",
        "your",
        "also",
        "about",
        "after",
        "before",
        "during",
        "over",
        "under",
        "between",
        "both",
        "each",
        "few",
        "other",
        "same",
        "very",
        "just",
        "now",
        "while",
        "because",
        "through",
        "against",
        "above",
        "below",
        "off",
        "again",
        "further",
        "once",
        "only",
        "own",
    }
)

_TOKEN = re.compile(r"[a-z0-9][a-z0-9.'-]*")


def memory_text(export: Path) -> str:
    """Read conversations_memory from a memories-*.zip or a memories/ folder."""
    for path in sorted(export.glob("memories*.zip")):
        with zipfile.ZipFile(path) as archive:
            for name in archive.namelist():
                if not name.endswith(".json"):
                    continue
                data = json.loads(archive.read(name))
                text = data.get("conversations_memory")
                if isinstance(text, str) and text.strip():
                    return text
    raise SystemExit(f"no conversations_memory found under {export}")


def memory_sections(text: str) -> list[tuple[str, str]]:
    """The memory file is already grouped; one section per call keeps each reply short."""
    sections: list[tuple[str, str]] = []
    heading = "profile"
    body: list[str] = []
    for line in text.splitlines():
        match = re.fullmatch(r"\*\*(.+?)\*\*", line.strip())
        if match:
            if "".join(body).strip():
                sections.append((heading, "\n".join(body).strip()))
            heading, body = match.group(1).strip(), []
        else:
            body.append(line)
    if "".join(body).strip():
        sections.append((heading, "\n".join(body).strip()))
    return sections


def split_claims(extractor: Extractor, text: str) -> list[dict[str, str]]:
    reply = extractor._chat(SPLIT_PROMPT + text, system=SPLIT_SYSTEM, num_predict=1_200)
    parsed = _object(reply).get("claims")
    if not isinstance(parsed, list):
        raise BadReplyError("model reply has no claims list")
    claims: list[dict[str, str]] = []
    seen: set[str] = set()
    for item in parsed:
        if not isinstance(item, dict):
            continue
        claim = " ".join(str(item.get("text") or "").split())
        if len(claim) < 12 or claim in seen:
            continue
        seen.add(claim)
        category = str(item.get("category") or "other").strip().lower()
        claims.append({"text": claim, "category": category})
    return claims


class Index:
    """Cheap keyword retrieval: rare shared tokens beat common ones."""

    def __init__(self, messages: list[Message]) -> None:
        self.messages = messages
        self.tokens = [_tokens(message.text) for message in messages]
        document_frequency: Counter[str] = Counter()
        for tokens in self.tokens:
            document_frequency.update(tokens)
        self.idf = {token: math.log(1 + len(messages) / count) for token, count in document_frequency.items()}

    def top(self, claim: str, count: int = 2) -> list[Message]:
        wanted = _tokens(claim)
        scored: list[tuple[float, int]] = []
        for position, tokens in enumerate(self.tokens):
            shared = [token for token in wanted if token in tokens]
            if not shared:
                continue
            score = sum(self.idf.get(token, 0.0) for token in shared)
            if score >= 1.0:
                scored.append((score, position))
        scored.sort(reverse=True)
        picked: list[Message] = []
        seen_conversations: set[str] = set()
        for _score, position in scored:
            message = self.messages[position]
            if message.conversation_id in seen_conversations:
                continue
            picked.append(message)
            seen_conversations.add(message.conversation_id)
            if len(picked) == count:
                break
        return picked


def verify(extractor: Extractor, claim: dict[str, str], picked: list[Message]) -> dict[str, Any] | None:
    prompt = f"Claim: {claim['text']}\n\nMessages written by Dhruv:\n"
    for position, message in enumerate(picked, 1):
        text = " ".join(message.text.split())[:600]
        prompt += f"[{position}] ({message.conversation_name or 'untitled'}) {text}\n"
    reply = extractor._chat(prompt, system=VERIFY_SYSTEM, num_predict=300)
    try:
        verdict = _object(reply)
    except BadReplyError:
        return None
    if verdict.get("supported") is not True:
        return None
    value = " ".join(str(verdict.get("value") or "").split())
    evidence = " ".join(str(verdict.get("evidence") or "").split())
    if len(value) < 12 or len(evidence) < 12:
        return None
    confidence = verdict.get("confidence")
    if isinstance(confidence, (int, float)) and not isinstance(confidence, bool):
        score = min(0.95, max(0.5, float(confidence)))
    else:
        score = 0.7
    raw = [
        {
            "value": value,
            "category": claim.get("category") or "other",
            "type": "preference" if claim.get("category") in {"preference", "tool", "habit"} else "fact",
            "scope": "user",
            "confidence": score,
            "evidence": evidence,
        }
    ]
    rows = validate_candidates(raw, picked, deep=True)
    if not rows:
        return None
    return {**rows[0], "hint": claim["text"]}


def _object(reply: str) -> dict[str, Any]:
    text = reply.strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\s*|\s*```$", "", text)
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as exc:
        raise BadReplyError("model reply is not JSON") from exc
    if not isinstance(parsed, dict):
        raise BadReplyError("model reply is not a JSON object")
    return parsed


def _tokens(text: str) -> set[str]:
    found: set[str] = set()
    for token in _TOKEN.findall(text.lower()):
        token = token.strip(".")
        if len(token) >= 2 and token not in _STOP:
            found.add(token)
    return found


def _load_rows(path: Path) -> list[dict[str, Any]]:
    return [
        row
        for row in (json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip())
        if isinstance(row, dict)
    ]


def _batch_id(text: str) -> str:
    return f"imp_{hashlib.sha256(text.encode()).hexdigest()[:16]}"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    split_cmd = commands.add_parser("split", help="turn the memory notes into atomic claims")
    split_cmd.add_argument("--export", required=True, type=Path)
    split_cmd.add_argument("--out", required=True, type=Path)
    split_cmd.add_argument("--base-url", default="http://127.0.0.1:11434")
    split_cmd.add_argument("--model", default="qwen3:8b")

    verify_cmd = commands.add_parser("verify", help="keep only claims Dhruv's messages support")
    verify_cmd.add_argument("--claims", required=True, type=Path)
    verify_cmd.add_argument("--export", required=True, type=Path)
    verify_cmd.add_argument("--out", required=True, type=Path)
    verify_cmd.add_argument("--base-url", default="http://127.0.0.1:11434")
    verify_cmd.add_argument("--model", default="qwen3:8b")
    verify_cmd.add_argument("--limit", type=int, default=0)

    args = parser.parse_args(argv)
    if args.command == "split":
        return run_split(args)
    return run_verify(args)


def run_split(args: argparse.Namespace) -> int:
    text = memory_text(args.export)
    extractor = Extractor(base_url=args.base_url, model=args.model, timeout=900.0)
    claims: list[dict[str, str]] = []
    for heading, body in memory_sections(text):
        claims.extend({**claim, "section": heading} for claim in split_claims(extractor, body))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("".join(json.dumps(claim) + "\n" for claim in claims), encoding="utf-8")
    print(f"wrote {len(claims)} claims to {args.out}")
    return 0 if claims else 1


def run_verify(args: argparse.Namespace) -> int:
    claims = _load_rows(args.claims)
    if args.limit:
        claims = claims[: args.limit]
    messages = user_messages(load_conversations(args.export))
    index = Index(messages)
    extractor = Extractor(base_url=args.base_url, model=args.model, timeout=600.0, num_ctx=4_096)
    batch_id = _batch_id("\n".join(claim["text"] for claim in claims))
    done: set[str] = set()
    if args.out.is_file():
        done = {str(row.get("hint") or value_key(str(row.get("value") or ""))) for row in _load_rows(args.out)}
    kept = 0
    started = time.time()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("a", encoding="utf-8") as sink:
        for position, claim in enumerate(claims, 1):
            if claim["text"] in done:
                continue
            picked = index.top(claim["text"])
            if not picked:
                continue
            row = verify(extractor, claim, picked)
            if row is None:
                continue
            record = {**row, "batch_id": batch_id, "model": args.model}
            sink.write(json.dumps(record, ensure_ascii=False) + "\n")
            sink.flush()
            kept += 1
            print(f"[{position}/{len(claims)}] kept ({kept}): {row['value'][:90]}", file=sys.stderr)
    print(f"kept {kept} of {len(claims)} claims in {(time.time() - started) / 60:.1f} min")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
