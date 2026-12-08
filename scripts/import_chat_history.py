"""Survey a Claude or ChatGPT export without sending it anywhere.

Dry-run is the default: counts only. Pass --dry-run explicitly or omit --apply
for the same behaviour. No model is called.

    python scripts/import_chat_history.py --provider claude --archive ~/jarvis-imports/claude.zip
    python scripts/import_chat_history.py --provider chatgpt --archive ~/jarvis-imports/chatgpt.zip --dry-run
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.imports import chatgpt_history, claude_history  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider", required=True, choices=("claude", "chatgpt"))
    parser.add_argument("--archive", required=True, type=Path, help="zip, json, or folder")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=True,
        help="print counts only (default; only mode implemented)",
    )
    args = parser.parse_args(argv)
    return survey(args.provider, args.archive)


def survey(provider: str, archive: Path) -> int:
    module: Any = claude_history if provider == "claude" else chatgpt_history
    conversations = module.load_conversations(archive)
    users = module.user_messages(conversations)
    roles = (
        chatgpt_history.count_roles(conversations)
        if provider == "chatgpt"
        else _claude_role_counts(conversations)
    )
    characters = sum(len(message.text) for message in users)
    quarantined = (
        len(chatgpt_history.quarantined_user_messages(conversations))
        if provider == "chatgpt"
        else 0
    )
    proposals = (
        chatgpt_history.scaffold_proposals(conversations) if provider == "chatgpt" else []
    )
    dates = sorted(message.created_at[:10] for message in users if message.created_at)

    print(f"provider: {provider}")
    print(f"archive: {archive}")
    print(f"conversations: {len(conversations)}")
    print(f"user messages: {len(users)} ({characters:,} chars)")
    print(f"assistant messages: {roles.get('assistant', 0)}")
    print(f"other messages: {roles.get('other', 0)}")
    if provider == "chatgpt":
        print(f"quarantined user messages: {quarantined}")
        print(f"heuristic proposals (user-authored only): {len(proposals)}")
    if dates:
        print(f"date range: {dates[0]} .. {dates[-1]}")
    print("assistant text is never proposed as memory facts")
    return 0


def _claude_role_counts(conversations: list[claude_history.Conversation]) -> dict[str, int]:
    tallies = {"user": 0, "assistant": 0, "other": 0}
    for conversation in conversations:
        for message in conversation.messages:
            tallies[message.role if message.role in tallies else "other"] += 1
    return tallies


if __name__ == "__main__":
    raise SystemExit(main())