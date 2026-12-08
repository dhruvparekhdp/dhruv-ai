"""Feed a Claude export into reviewable memory proposals, local model first.

The raw archive stays where it is. `extract` runs on the private Tailscale box
next to Ollama and writes a JSONL of proposals; only that file travels to the
Jarvis database. `import` is a dry run until `--apply`, and it writes
`memory_candidates` rows (status=proposed), never accepted memory. The owner
reviews the queue; nothing here accepts anything on its own (D-057).

    python scripts/feed_claude_memory.py survey  --export ~/dhruv-exports/claude2-12-26
    python scripts/feed_claude_memory.py extract --export ~/dhruv-exports/claude2-12-26 --out candidates.jsonl
    python scripts/feed_claude_memory.py import  --input candidates.jsonl
    python scripts/feed_claude_memory.py import  --input candidates.jsonl --apply
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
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
    ModelUnavailableError,
    batch_messages,
    load_conversations,
    user_messages,
    value_key,
)

_SLUG = re.compile(r"[a-z0-9]+")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    survey_cmd = commands.add_parser("survey", help="summarise an export without writing anything")
    survey_cmd.add_argument("--export", required=True, type=Path)

    extract_cmd = commands.add_parser("extract", help="run the local model over user messages")
    extract_cmd.add_argument("--export", required=True, type=Path)
    extract_cmd.add_argument("--out", required=True, type=Path)
    extract_cmd.add_argument("--base-url", default="http://127.0.0.1:11434")
    extract_cmd.add_argument("--model", default="qwen3:14b")
    extract_cmd.add_argument("--batch-size", type=int, default=10)
    extract_cmd.add_argument("--timeout", type=float, default=300.0)
    extract_cmd.add_argument("--limit-messages", type=int, default=0, help="smoke-test on the first N messages")
    extract_cmd.add_argument("--max-calls", type=int, default=0)
    extract_cmd.add_argument("--resume", action="store_true")
    extract_cmd.add_argument("--deep", action="store_true", help="mine a full profile, not just durable facts")

    review = commands.add_parser("review", help="re-run only the durability filter over a JSONL")
    review.add_argument("--input", required=True, type=Path)
    review.add_argument("--out", required=True, type=Path)
    review.add_argument("--base-url", default="http://127.0.0.1:11434")
    review.add_argument("--model", default="qwen3:14b")
    review.add_argument("--num-gpu", type=int, default=None, help="layers on GPU; 0 forces CPU")
    review.add_argument("--timeout", type=float, default=900.0)

    import_cmd = commands.add_parser("import", help="write proposals to memory_candidates")
    import_cmd.add_argument("--input", required=True, type=Path)
    import_cmd.add_argument("--apply", action="store_true", help="write; without this it is a dry run")
    import_cmd.add_argument("--limit", type=int, default=0)

    args = parser.parse_args(argv)
    if args.command == "survey":
        return survey(args.export)
    if args.command == "extract":
        return extract(args)
    if args.command == "review":
        return review_rows(args)
    return import_rows(args.input, apply=args.apply, limit=args.limit)


def survey(export: Path) -> int:
    conversations = load_conversations(export)
    messages = user_messages(conversations)
    dates = sorted(message.created_at[:10] for message in messages if message.created_at)
    characters = sum(len(message.text) for message in messages)
    assistant = sum(
        1 for conversation in conversations for message in conversation.messages if message.role == "assistant"
    )
    print(f"conversations: {len(conversations)}")
    print(f"user messages: {len(messages)} ({characters:,} chars); assistant messages: {assistant}")
    if dates:
        print(f"date range: {dates[0]} .. {dates[-1]}")
    print(f"assistant text is never extracted; the model sees {characters:,} user chars at most")
    return 0


def review_rows(args: argparse.Namespace) -> int:
    rows = _load_rows(args.input)
    extractor = Extractor(base_url=args.base_url, model=args.model, timeout=args.timeout, num_gpu=args.num_gpu)
    kept = extractor.review(rows)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in kept), encoding="utf-8")
    print(f"kept {len(kept)} of {len(rows)} proposals; {len(rows) - len(kept)} judged task-like")
    return 0


def extract(args: argparse.Namespace) -> int:
    export: Path = args.export
    out: Path = args.out
    if out.exists() and not args.resume:
        print(f"{out} already exists; pass --resume to continue it", file=sys.stderr)
        return 2
    conversations = load_conversations(export)
    batch_id = _batch_id(export, f"{args.model}:deep" if args.deep else args.model)
    done = _done_ids(out) if args.resume else set()
    extractor = Extractor(base_url=args.base_url, model=args.model, timeout=args.timeout)
    written = 0
    calls = 0
    sent = 0
    started = time.time()
    out.parent.mkdir(parents=True, exist_ok=True)
    marker = out.with_suffix(out.suffix + ".done")
    with out.open("a", encoding="utf-8") as sink, marker.open("a", encoding="utf-8") as mark:
        for index, conversation in enumerate(conversations, 1):
            if conversation.conversation_id in done:
                continue
            messages = [message for message in conversation.messages if message.role == "user"]
            if not messages:
                mark.write(f"{conversation.conversation_id}\n")
                mark.flush()
                continue
            for batch in batch_messages(messages, args.batch_size):
                if args.max_calls and calls >= args.max_calls:
                    break
                if args.limit_messages and sent >= args.limit_messages:
                    break
                calls += 1
                sent += len(batch)
                try:
                    rows = extractor.propose(batch, deep=args.deep)
                    reviewed = rows if args.deep else (extractor.review(rows) if rows else rows)
                except ModelUnavailableError as exc:
                    print(f"stopped: {exc}", file=sys.stderr)
                    return 1
                except BadReplyError as exc:
                    print(f"skipped a batch after an unusable reply: {exc}", file=sys.stderr)
                    continue
                for row in reviewed:
                    record = {**row, "batch_id": batch_id, "model": args.model}
                    sink.write(json.dumps(record, ensure_ascii=False) + "\n")
                    written += 1
                sink.flush()
                elapsed = time.time() - started
                if args.deep:
                    print(
                        f"[{index}/{len(conversations)}] call {calls}: {len(batch)} messages, "
                        f"+{len(reviewed)} facts, {written} total, {elapsed / 60:.1f} min",
                        file=sys.stderr,
                    )
                else:
                    print(
                        f"[{index}/{len(conversations)}] call {calls}: {len(batch)} messages, "
                        f"+{len(reviewed)} candidates ({len(rows) - len(reviewed)} task-like), {written} total, "
                        f"{elapsed / 60:.1f} min",
                        file=sys.stderr,
                    )
            mark.write(f"{conversation.conversation_id}\n")
            mark.flush()
    print(f"wrote {written} proposals to {out} from {sent} user messages in {calls} model calls")
    if not written:
        print("nothing durable was found; that is a valid result, not an error", file=sys.stderr)
    return 0


def import_rows(path: Path, *, apply: bool, limit: int = 0) -> int:
    rows = _load_rows(path)
    if limit:
        rows = rows[:limit]
    unique, duplicates = _dedupe(rows)
    summaries = Counter((row["candidate_type"], row["scope"]) for row in unique)
    print(f"rows: {len(rows)}; unique: {len(unique)}; duplicates in file: {duplicates}")
    for (kind, scope), count in sorted(summaries.items()):
        print(f"  {kind:10s} {scope:8s} {count}")
    for row in unique[:10]:
        print(f"  - [{row['candidate_type']}/{row['scope']} {row['confidence']}] {row['value'][:110]}")
    if not apply:
        print("dry run only; review the list, then add --apply")
        return 0

    from app.brain import candidates

    candidates.init_db()
    existing = _existing_keys()
    created = 0
    skipped = 0
    failed = 0
    for row in unique:
        key = value_key(row["value"])
        if key in existing:
            skipped += 1
            continue
        try:
            candidates.create(
                value=row["value"],
                candidate_type=row["candidate_type"],
                sensitivity="normal",
                rationale=_rationale(row),
                source_trajectory_id=str(row.get("conversation_id") or ""),
                confidence=float(row.get("confidence") or 0.5),
                scope=row["scope"],
                mem_key=_slug(row["value"]),
                dedupe_key=_rationale(row),
            )
        except ValueError as exc:  # the store refuses secrets and bad shapes by design
            print(f"refused one proposal: {type(exc).__name__}: {exc}", file=sys.stderr)
            failed += 1
            continue
        existing.add(key)
        created += 1
        if created % 25 == 0:
            print(f"  ...{created} stored", file=sys.stderr)
    print(f"stored {created} proposals; {skipped} already present; {failed} refused")
    print("review: GET /api/v1/memory/candidates, then POST /api/v1/memory/candidates/{id}/accept")
    return 0 if failed == 0 else 1


def _batch_id(export: Path, model: str) -> str:
    digest = hashlib.sha256(f"{export.resolve()}|{model}|{export.stat().st_mtime_ns}".encode()).hexdigest()
    return f"imp_{digest[:16]}"


def _done_ids(out: Path) -> set[str]:
    marker = out.with_suffix(out.suffix + ".done")
    if not marker.is_file():
        return set()
    return {line.strip() for line in marker.read_text(encoding="utf-8").splitlines() if line.strip()}


def _load_rows(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise SystemExit(f"{path}:{number}: {exc}") from exc
        if isinstance(row, dict) and isinstance(row.get("value"), str):
            rows.append(row)
    return rows


def _dedupe(rows: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], int]:
    unique: list[dict[str, Any]] = []
    seen: set[str] = set()
    for row in rows:
        key = value_key(row["value"])
        if key in seen:
            continue
        seen.add(key)
        unique.append(row)
    return unique, len(rows) - len(unique)


def _existing_keys() -> set[str]:
    from app.core.db import fetch_all, get_conn

    with get_conn() as conn:
        rows = fetch_all(conn, "SELECT value FROM memory_candidates")
    return {value_key(str(row["value"])) for row in rows}


def _rationale(row: dict[str, Any]) -> str:
    """Keep the source conversation and message on the row, not just the batch."""
    parts = ["claude-import", str(row.get("batch_id") or "imp_unknown"), str(row.get("conversation_id") or "unknown")]
    if row.get("message_id"):
        parts.append(str(row["message_id"]))
    parts.append(value_key(str(row["value"]))[:10])
    return ":".join(parts)


def _slug(value: str) -> str:
    words = _SLUG.findall(value.lower())
    return "_".join(words[:6])[:80] or "note"


if __name__ == "__main__":
    raise SystemExit(main())
