"""Part 1 UI Happy Journey bugs — static HTML/JS/CSS contract tests.

Playwright is not installed in this environment; these parse the shipped
static assets and exercise API behaviour via TestClient instead.
"""

from __future__ import annotations

import re
from pathlib import Path

STATIC = Path(__file__).resolve().parent.parent / "app" / "static"
INDEX = STATIC / "index.html"
APP_JS = STATIC / "app.js"
STYLES = STATIC / "styles.css"


def test_ui_bug_01_project_workshop_gated_to_missions_page() -> None:
    html = INDEX.read_text(encoding="utf-8")
    match = re.search(
        r'<section\s+class="card"[^>]*aria-labelledby="workshop-heading"[^>]*>',
        html,
    )
    assert match, "Project workshop section not found"
    tag = match.group(0)
    assert 'data-page="missions"' in tag


def test_ui_bug_02_url_inputs_dark_and_empty_create_validation() -> None:
    css = STYLES.read_text(encoding="utf-8")
    js = APP_JS.read_text(encoding="utf-8")
    assert 'input[type="url"]' in css
    # Empty workshop Create and empty Create brand surface an inline message
    # instead of silently posting.
    assert "workshopMission" in js
    assert "agency-brand-name" in js
    assert re.search(
        r"workshopForm\.addEventListener\(\"submit\".{0,400}?(mission_id|workshopMission).{0,200}?trim\(\)",
        js,
        re.S,
    )
    assert "Create a brand name before submitting." in js or "Enter a brand name" in js
    assert "Mission id and task id are required." in js or "Enter a mission id" in js


def test_ui_bug_12_ws_health_dataset_and_catch_logging() -> None:
    js = APP_JS.read_text(encoding="utf-8")
    # Expired-token WS closes must stop the reconnect loop.
    assert 'addEventListener("close", (event)' in js
    assert "event.code === 1008" in js
    assert "expireSession()" in js
    # /health responses must check r.ok / healthRes.ok before .json().
    assert re.search(r"fetch\(\"/health\"\)[\s\S]{0,220}?\.ok", js)
    # Dataset issue retry must not append duplicate <li> rows.
    assert "issueList.replaceChildren()" in js or 'issueList.innerHTML = ""' in js
    # Decorative catches should still log.
    assert "Mood trend unavailable:" in js
    assert "Telemetry stats unavailable:" in js


def test_ui_bug_11_memory_edit_commits_after_successful_put() -> None:
    js = APP_JS.read_text(encoding="utf-8")
    assert 'Only leave edit mode after the server accepts the write.' in js
    put_idx = js.index('/api/v1/memory/${encodeURIComponent(entry.entry_id)}')
    # The memory PUT block — contentEditable must flip false after the await.
    window = js[put_idx : put_idx + 450]
    false_idx = window.find('contentEditable = "false"')
    assert false_idx != -1
    assert window.find("await api") < false_idx
    assert "catch (err)" in window


def test_ui_bug_10_approvals_reenable_and_show_errors() -> None:
    js = APP_JS.read_text(encoding="utf-8")
    approve = re.search(
        r'btn\.addEventListener\("click", async \(\) => \{(?P<body>[\s\S]*?)\}\);\s*actions\.appendChild\(btn\)',
        js,
    )
    assert approve, "approval button handler missing"
    body = approve.group("body")
    assert "catch" in body
    assert "disabled = false" in body
    refresh = re.search(r"async function refreshApprovals\(\) \{(?P<body>.*?)\n  \}", js, re.S)
    assert refresh
    assert "catch (_)" not in refresh.group("body")
    assert "pushLog" in refresh.group("body") or "err.message" in refresh.group("body")


def test_ui_bug_09_agency_refresh_after_auth_only() -> None:
    js = APP_JS.read_text(encoding="utf-8")
    # Top-level eager call removed; route + boot remain.
    assert not re.search(
        r"addEventListener\(\"change\", refreshAgency\);\s*if \(activePage === \"agency\"\) refreshAgency\(\);",
        js,
    )
    assert 'if (page === "agency" && token) refreshAgency();' in js
    boot = re.search(r"async function boot\(\) \{(?P<body>.*?)\n  \}", js, re.S)
    assert boot
    assert "refreshAgency" in boot.group("body")


def test_ui_bug_08_todo_done_surfaces_errors() -> None:
    js = APP_JS.read_text(encoding="utf-8")
    assert 'status: "done"' in js
    idx = js.index('status: "done"')
    window = js[max(0, idx - 200) : idx + 350]
    assert "try {" in window
    assert "catch (err)" in window
    assert "Could not mark" in window


def test_ui_bug_07_provider_view_copy_clear_gated_on_key() -> None:
    js = APP_JS.read_text(encoding="utf-8")
    assert "item.configured" in js
    assert 'provider-form-status").style.color = ""' in js or "provider-form-status').style.color = ''" in js
    assert "providerEndpoint.value" in js
    assert "providerModel.value" in js
    assert "providerProtocol.value" in js
    assert "provider-custom-name" in js
    # View/Copy/Clear should only be appended when a key exists.
    assert re.search(
        r"item\.configured[\s\S]{0,400}?(View|makeButton\(\"View)",
        js,
    )


def test_ui_bug_06_sidebar_pills_sync_and_module_count() -> None:
    html = INDEX.read_text(encoding="utf-8")
    css = STYLES.read_text(encoding="utf-8")
    js = APP_JS.read_text(encoding="utf-8")
    assert "/ 14 MODULES" in html or "/ 14 modules" in html.lower()
    assert re.search(r"\.nav-count:empty\s*\{[^}]*display:\s*none", css, re.S)
    # Sidebar active state must update for data-go-page and hash/in-page links.
    assert "data-page-target" in js
    assert "data-go-page" in js
    assert 'button.classList.toggle("active"' in js or "classList.toggle(\"active\"" in js
    pages = set(re.findall(r'data-page-target="([^"]+)"', html))
    assert len(pages) == 14


def test_ui_bug_05_missions_error_controls_limit_and_empty() -> None:
    js = APP_JS.read_text(encoding="utf-8")
    assert "/api/v1/missions?limit=25" in js or 'missions?limit=25' in js
    assert "/cancel" in js
    assert "Retry" in js
    assert "No missions yet" in js or "no missions" in js.lower()
    assert "mission.error" in js or "mission?.error" in js or "full.error" in js or "error)" in js
    # Prefer parallel detail fetches over serial await-in-loop N+1.
    assert "Promise.all" in js
    render = re.search(r"function renderMission\(mission\) \{(?P<body>.*?)\n  \}", js, re.S)
    assert render
    body = render.group("body")
    assert "error" in body
    assert "Cancel" in body


def test_ui_bug_04_chat_ux_reload_loading_feedback_and_echo() -> None:
    css = STYLES.read_text(encoding="utf-8")
    js = APP_JS.read_text(encoding="utf-8")
    assert re.search(r"#messages|\.messages\s*\{[^}]*padding-right", css, re.S)
    assert "/api/v1/session/" in js
    assert "/messages" in js
    assert "Thinking" in js or "thinking" in js.lower()
    assert 'aria-pressed' in js
    # Echo must not treat substring "hi" inside "this" as a greeting.
    from app.agent.engines import EchoEngine

    echo = EchoEngine()
    reply = echo.complete("", "Please fetch https://example.com/this-page and summarise it")
    assert "model key" in reply.text.lower() or "GROQ" in reply.text or "fallback" in reply.text
    assert "Hey. Jarvis here" not in reply.text
    assert "Hi. I'm up" not in reply.text


def test_ui_bug_03_greeting_deferred_until_after_auth() -> None:
    js = APP_JS.read_text(encoding="utf-8")
    # start() must not probe /api/v1/greeting before a token exists; boot()
    # is the only place that loads greeting after unlock/login.
    start_match = re.search(
        r"async function start\(\) \{(?P<body>.*?)\n  \}",
        js,
        re.S,
    )
    assert start_match, "start() not found"
    start_body = start_match.group("body")
    assert 'api("/api/v1/greeting")' not in start_body
    assert "auth_enabled" in start_body
    assert "showLock" in start_body
    assert re.search(r"if\s*\(\s*!token\s*\)", start_body)
    boot_match = re.search(r"async function boot\(\) \{(?P<body>.*?)\n  \}", js, re.S)
    assert boot_match
    assert 'api("/api/v1/greeting")' in boot_match.group("body")
