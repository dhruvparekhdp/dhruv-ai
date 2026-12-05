"""Part 2 UI Happy Journey features — static HTML/JS/CSS contract tests.

Playwright is optional/pending when not installed; these parse shipped
static assets and assert API wiring contracts.
"""

from __future__ import annotations

import re
from pathlib import Path

STATIC = Path(__file__).resolve().parent.parent / "app" / "static"
INDEX = STATIC / "index.html"
APP_JS = STATIC / "app.js"
STYLES = STATIC / "styles.css"


def test_ui_feat_01_persistent_chat_sessions() -> None:
    html = INDEX.read_text(encoding="utf-8")
    js = APP_JS.read_text(encoding="utf-8")
    css = STYLES.read_text(encoding="utf-8")

    assert 'id="new-chat"' in html
    assert 'id="session-list"' in html
    assert "/api/v1/sessions" in js
    assert re.search(r"/api/v1/session/\$\{encodeURIComponent\([^)]+\)\}/messages", js)
    assert 'method: "PATCH"' in js
    assert "group_name" in js
    assert "startNewChat" in js or "New Chat" in html
    assert "session-group" in js or "session-group" in css
    assert "Rename" in js
    assert 'if (page === "assistant") refreshSessions()' in js


def test_ui_feat_02_todos_tracks_delete_and_rich_add() -> None:
    html = INDEX.read_text(encoding="utf-8")
    js = APP_JS.read_text(encoding="utf-8")

    assert 'id="todo-tracks"' in html
    assert 'id="todo-filters"' in html
    assert 'id="todo-priority"' in html
    assert 'id="todo-due"' in html
    assert "/api/v1/todos/tracks/" in js
    assert 'method: "DELETE"' in js
    assert "priority" in js
    assert "due_at" in js
    assert "todoFilterTrack" in js
    assert "Delete" in js


def test_ui_feat_03_brain_memory_review_ui() -> None:
    html = INDEX.read_text(encoding="utf-8")
    js = APP_JS.read_text(encoding="utf-8")

    assert 'id="candidate-list"' in html
    assert 'id="episode-list"' in html
    assert 'id="briefing-status"' in html
    assert 'id="memory-clear"' in html
    assert 'id="memory-scope-select"' in html
    assert "/api/v1/memory/candidates" in js
    assert "/accept" in js
    assert "/reject" in js
    assert "/correct" in js
    assert "/api/v1/brain/episodes" in js
    assert "/api/v1/briefing" in js
    assert "memoryClear" in js or "memory-clear" in js
    assert "setMemoryScope" in js
