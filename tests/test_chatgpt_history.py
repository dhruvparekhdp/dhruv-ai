"""ChatGPT export parsing stays local and user-only for proposals."""

from __future__ import annotations

import json
import zipfile
from pathlib import Path

import pytest

from app.imports import chatgpt_history

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "imports"


def test_empty_archive_raises() -> None:
    with pytest.raises(chatgpt_history.ExportError, match="no conversations"):
        chatgpt_history.load_conversations(FIXTURES / "chatgpt-empty.zip")


def test_fixture_extracts_user_messages_only() -> None:
    conversations = chatgpt_history.load_conversations(FIXTURES / "chatgpt-mini.zip")
    assert len(conversations) == 1
    assert conversations[0].name == "Preferences"
    users = chatgpt_history.user_messages(conversations)
    assert [message.text for message in users] == ["I prefer tabs over spaces in every repo."]
    assert users[0].role == "user"


def test_assistant_text_is_not_proposed_as_facts() -> None:
    conversations = chatgpt_history.load_conversations(FIXTURES / "chatgpt-mini.zip")
    proposals = chatgpt_history.scaffold_proposals(conversations)
    assert len(proposals) == 1
    assert "tabs" in proposals[0]["value"]
    assert "spaces for readability" not in proposals[0]["value"]
    assert proposals[0]["candidate_type"] == "preference"
    assert proposals[0]["evidence"].startswith("I prefer tabs")


def test_obvious_secret_key_in_json_is_refused(tmp_path: Path) -> None:
    poisoned = [
        {
            "title": "Leak",
            "create_time": 1.0,
            "mapping": {},
            "api_key": "sk-live-not-a-real-key",
        }
    ]
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(poisoned), encoding="utf-8")
    with pytest.raises(chatgpt_history.ExportError, match="obvious secret"):
        chatgpt_history.load_conversations(path)


def test_import_cli_survey_counts(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    from scripts import import_chat_history

    assert import_chat_history.survey("chatgpt", FIXTURES / "chatgpt-mini.zip") == 0
    out = capsys.readouterr().out
    assert "user messages: 1" in out
    assert "assistant messages: 1" in out
    assert "heuristic proposals" in out