"""A Claude export becomes proposals, and only proposals, from local text."""

from __future__ import annotations

import json
import zipfile
from pathlib import Path

import pytest

from app.brain import candidates
from app.imports import claude_history
from app.memory import store as memory_store
from scripts import feed_claude_memory


def _export(folder: Path, conversations: list[dict[str, object]]) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(folder / "conversations-000.zip", "w") as archive:
        archive.writestr("conversations.json", json.dumps(conversations))
    return folder


def _conversation(**overrides: object) -> dict[str, object]:
    row: dict[str, object] = {
        "uuid": "conv-1",
        "name": "Preferences",
        "created_at": "2026-05-06T10:00:00Z",
        "chat_messages": [
            {
                "uuid": "m1",
                "sender": "human",
                "text": "I prefer tabs over spaces in every repo.",
                "created_at": "2026-05-06T10:00:01Z",
            },
            {"uuid": "m2", "sender": "assistant", "text": "I prefer spaces.", "created_at": "2026-05-06T10:00:02Z"},
        ],
    }
    row.update(overrides)
    return row


def test_multipart_export_is_read_and_only_user_messages_extract(tmp_path: Path) -> None:
    export = _export(tmp_path / "export", [_conversation(), {"uuid": "conv-2", "name": "Empty"}])
    conversations = claude_history.load_conversations(export)
    assert [row.conversation_id for row in conversations] == ["conv-1"]
    messages = claude_history.user_messages(conversations)
    assert [message.text for message in messages] == ["I prefer tabs over spaces in every repo."]
    assert messages[0].role == "user"
    assert messages[0].conversation_name == "Preferences"


def test_evidence_must_be_copied_from_a_user_message() -> None:
    message = claude_history.Message("conv-1", "Preferences", "m1", "user", "I prefer tabs over spaces.", "2026-05-06")
    kept = claude_history.validate_candidates(
        [
            {
                "value": "Dhruv prefers tabs.",
                "type": "preference",
                "scope": "user",
                "confidence": 0.8,
                "evidence": "I prefer tabs over spaces",
            },
            {
                "value": "Dhruv prefers spaces.",
                "type": "preference",
                "scope": "user",
                "confidence": 0.9,
                "evidence": "I prefer spaces",
            },
            {
                "value": "Dhruv earns a salary at Reliance.",
                "type": "fact",
                "scope": "user",
                "confidence": 0.9,
                "evidence": "I prefer tabs over spaces",
            },
        ],
        [message],
    )
    assert [row["value"] for row in kept] == ["Dhruv prefers tabs."]
    assert kept[0]["message_id"] == "m1"


def test_unusable_reply_is_split_instead_of_discarded() -> None:
    class Flaky(claude_history.Extractor):
        def __init__(self) -> None:
            super().__init__()
            self.calls = 0

        def _chat(
            self, prompt: str, *, system: str = claude_history.SYSTEM_PROMPT, num_predict: int = 1_200
        ) -> str:
            self.calls += 1
            if self.calls == 1:
                return "not json"
            return json.dumps({"candidates": []})

    first = claude_history.Message("c", "n", "1", "user", "I use Python for everything.", "")
    second = claude_history.Message("c", "n", "2", "user", "I prefer pytest over unittest.", "")
    extractor = Flaky()
    assert extractor.propose([first, second]) == []
    assert extractor.calls == 3  # one split reply, then one clean reply per message


def test_local_proposals_import_as_pending_candidates(env: None, tmp_path: Path) -> None:
    candidates.init_db()
    memory_store.init_db()
    rows = tmp_path / "candidates.jsonl"
    record = {
        "value": "Dhruv prefers tabs over spaces in every repo.",
        "candidate_type": "preference",
        "scope": "user",
        "confidence": 0.8,
        "evidence": "I prefer tabs over spaces",
        "conversation_id": "conv-1",
        "conversation_name": "Preferences",
        "message_id": "m1",
        "created_at": "2026-05-06T10:00:01Z",
        "batch_id": "imp_testbatch",
        "model": "qwen3:14b",
    }
    rows.write_text(json.dumps(record) + "\n", encoding="utf-8")

    assert feed_claude_memory.import_rows(rows, apply=False) == 0
    assert candidates.list_open() == []

    assert feed_claude_memory.import_rows(rows, apply=True) == 0
    queue = candidates.list_open()
    assert len(queue) == 1
    assert queue[0]["status"] == "proposed"
    assert queue[0]["rationale"].startswith("claude-import:imp_testbatch:conv-1:")
    assert queue[0]["source_trajectory_id"] == "conv-1"
    # Importing a proposal must not create memory; only review accepts it.
    assert memory_store.list_all("user") == []


def test_import_skips_rows_already_present(env: None, tmp_path: Path) -> None:
    candidates.init_db()
    row = {
        "value": "Dhruv works from Pune.",
        "candidate_type": "fact",
        "scope": "user",
        "confidence": 0.7,
        "conversation_id": "conv-2",
        "batch_id": "imp_testbatch",
    }
    rows = tmp_path / "candidates.jsonl"
    rows.write_text(json.dumps(row) + "\n" + json.dumps(row) + "\n", encoding="utf-8")
    assert feed_claude_memory.import_rows(rows, apply=True) == 0
    assert feed_claude_memory.import_rows(rows, apply=True) == 0
    assert len(candidates.list_open()) == 1


def test_missing_export_is_a_clear_error(tmp_path: Path) -> None:
    with pytest.raises(claude_history.ExportError, match="not found"):
        claude_history.load_conversations(tmp_path / "missing")

def test_deep_mode_keeps_categories_and_derives_type() -> None:
    message = claude_history.Message(
        "conv-3",
        "Career",
        "m9",
        "user",
        "I am 29, based in Pune, and I work as a data analyst at a product company.",
        "",
    )

    class Deep(claude_history.Extractor):
        def _chat(
            self, prompt: str, *, system: str = claude_history.SYSTEM_PROMPT, num_predict: int = 1_200
        ) -> str:
            assert system == claude_history.DEEP_SYSTEM_PROMPT
            return json.dumps(
                {
                    "facts": [
                        {
                            "value": "Dhruv is 29 years old.",
                            "category": "identity",
                            "confidence": 0.9,
                            "evidence": "I am 29, based in Pune",
                        },
                        {
                            "value": "Dhruv prefers pastel palettes.",
                            "category": "preference",
                            "confidence": 0.8,
                            "evidence": "not in the message",
                        },
                        {
                            "value": "Dhruv uses SQL daily.",
                            "category": "tool",
                            "confidence": 0.7,
                            "evidence": "I work as a data analyst",
                        },
                    ]
                }
            )

    rows = Deep().propose([message], deep=True)
    assert [row["value"] for row in rows] == ["Dhruv is 29 years old.", "Dhruv uses SQL daily."]
    assert [row["candidate_type"] for row in rows] == ["fact", "preference"]
    assert [row["category"] for row in rows] == ["identity", "tool"]


def test_second_pass_drops_task_shaped_rows() -> None:
    class Reviewer(claude_history.Extractor):
        def _chat(
            self, prompt: str, *, system: str = claude_history.SYSTEM_PROMPT, num_predict: int = 1_200
        ) -> str:
            assert system == claude_history.REVIEW_PROMPT
            return json.dumps({"durable": [1], "task": [2]})

    rows = [
        {"value": "Dhruv prefers tabs.", "evidence": "I prefer tabs"},
        {"value": "Dhruv requests a new column.", "evidence": "can you add a column"},
    ]
    assert Reviewer().review(rows) == [rows[0]]

