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
