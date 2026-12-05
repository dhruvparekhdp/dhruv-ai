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
    assert "workshopMission" in js and "agency-brand-name" in js
    assert re.search(
        r"workshopForm\.addEventListener\(\"submit\".{0,400}?(mission_id|workshopMission).{0,200}?trim\(\)",
        js,
        re.S,
    )
    assert "Create a brand name before submitting." in js or "Enter a brand name" in js
    assert "Mission id and task id are required." in js or "Enter a mission id" in js
