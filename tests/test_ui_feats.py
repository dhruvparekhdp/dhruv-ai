"""Part 2 UI Happy Journey features — static HTML/JS/CSS contract tests.

Playwright is optional/pending when not installed; these parse shipped
static assets and assert API wiring contracts.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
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
    assert "startNewChat" in js
    assert "New Chat" in html
    assert "session-group" in js
    assert "session-group" in css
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
    assert "memoryClear" in js
    assert "setMemoryScope" in js


def test_ui_feat_04_safe_markdown_contract() -> None:
    js = APP_JS.read_text(encoding="utf-8")
    css = STYLES.read_text(encoding="utf-8")
    assert "function renderMarkdown" in js
    assert "function safeHref" in js
    assert "escapeHtml" in js
    assert 'rel="noopener noreferrer"' in js
    assert "md-copy" in js
    assert "bindMarkdownCopies" in js
    # Jarvis replies use innerHTML only after renderMarkdown; user stays textContent.
    assert 'node.classList.add("md")' in js
    assert "renderMarkdown(text)" in js
    assert re.search(r'role === "jarvis"[\s\S]{0,200}?innerHTML = renderMarkdown', js)
    assert ".md-code" in css


def test_ui_feat_06_agency_studio_and_claude_import() -> None:
    html = INDEX.read_text(encoding="utf-8")
    js = APP_JS.read_text(encoding="utf-8")

    for element_id in (
        "agency-project-list",
        "agency-lead-list",
        "agency-campaign-list",
        "agency-competitor-list",
        "agency-contact-list",
        "agency-calendar-list",
        "agency-onboarding",
        "agency-studio-limits",
        "claude-import-form",
        "insights-claude-form",
    ):
        assert f'id="{element_id}"' in html

    assert "/api/agency/projects" in js
    assert "/api/agency/leads" in js
    assert "/api/agency/campaigns" in js
    assert "/api/agency/competitors" in js
    assert "/api/agency/contacts" in js
    assert "/api/agency/calendar/slots" in js
    assert "/api/agency/onboarding" in js
    assert "/api/v1/imports/claude/preview" in js
    assert "/api/v1/imports/claude/" in js
    assert "binaryApi" in js
    assert "List endpoints for estimates, KPIs, and deliverables are not exposed yet" in js
    assert 'grant.revoked !== "yes"' in js


def test_ui_feat_05_workshop_fleet_and_skill_requests() -> None:
    html = INDEX.read_text(encoding="utf-8")
    js = APP_JS.read_text(encoding="utf-8")

    assert 'id="workshop-list"' in html
    assert 'id="workshop-refresh"' in html
    assert 'id="skill-request-list"' in html
    assert "/api/v1/project-workspaces?task_id=" in js
    assert "/intake" in js
    assert "/patch" in js
    assert "/repair" in js
    assert "/pause" in js
    assert "/resume" in js
    assert "/cleanup" in js
    assert "/grants/" in js
    assert "revoke" in js
    assert "/api/v1/nodes/" in js
    assert "/trust" in js
    assert re.search(
        r'/api/v1/nodes/\$\{encodeURIComponent\([^)]+\)\}[`\'"],\s*\{\s*method:\s*"DELETE"',
        js,
    )
    assert "/api/v1/skill-requests" in js
    assert "refreshSkillRequests" in js


def test_ui_feat_04_markdown_escapes_xss_fixture() -> None:
    """Execute the shipped renderer in Node to prove XSS fixtures stay inert."""
    node = shutil.which("node")
    if not node:
        return
    js = APP_JS.read_text(encoding="utf-8")
    start = js.index("const escapeHtml = ")
    end = js.index("function bindMarkdownCopies")
    helpers = js[start:end]
    # Truncate before bindMarkdownCopies; renderMarkdown ends just above it.
    script = f"""
{helpers}
const fixtures = [
  '<img onerror=alert(1) src=x>',
  '[click](javascript:alert(1))',
  '**bold** and `code`',
  '# Heading\\n- item\\n\\n```js\\nconst x = 1;\\n```',
];
const out = fixtures.map((f) => renderMarkdown(f));
process.stdout.write(JSON.stringify(out));
"""
    result = subprocess.run(  # noqa: S603 — absolute node path from shutil.which
        [node, "-e", script],
        check=True,
        capture_output=True,
        text=True,
    )
    rendered = json.loads(result.stdout)
    assert "&lt;img" in rendered[0]
    assert "onerror" in rendered[0]
    assert "<img" not in rendered[0]
    assert "javascript:" not in rendered[1]
    assert "<strong>bold</strong>" in rendered[2]
    assert '<code class="md-inline">code</code>' in rendered[2]
    assert "<h1" in rendered[3]
    assert "<ul" in rendered[3]
    assert "md-copy" in rendered[3]
    assert "const x = 1;" in rendered[3]
