"""P0-2: decision ids are unique, and every citation points at one of them."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "docs" / "DECISIONS.md"
_ID = re.compile(r"D-0\d{2}")
_HEADING = re.compile(r"^## (D-0\d{2}) ·", re.MULTILINE)
_RESERVED = re.compile(r"D-044 through D-050")
_SKIP = {".venv", ".git", "dhruv-ai", "node_modules", "__pycache__"}


def _headings() -> list[str]:
    return _HEADING.findall(LOG.read_text(encoding="utf-8"))


def _reserved(text: str) -> set[str]:
    if _RESERVED.search(text) is None:
        return set()
    return {f"D-{number:03d}" for number in range(44, 51)}


def _former_ids(text: str) -> set[str]:
    """Ids in the renumber map's first column. They are history, not headings."""
    former: set[str] = set()
    for line in text.splitlines():
        if not line.startswith("| D-"):
            continue
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if cells:
            match = _ID.search(cells[0])
            if match:
                former.add(match.group(0))
    return former


def test_decision_headings_are_unique_and_cover_every_citation() -> None:
    text = LOG.read_text(encoding="utf-8")
    headings = _headings()
    assert headings
    assert len(headings) == len(set(headings))
    known = set(headings) | _reserved(text) | _former_ids(text)
    highest = max(int(item[2:]) for item in headings)
    expected = {f"D-{number:03d}" for number in range(1, highest + 1)}
    assert expected <= known

    missing: list[str] = []
    for path in ROOT.rglob("*"):
        if not path.is_file() or _SKIP.intersection(path.parts):
            continue
        if path.suffix not in {".py", ".md", ".yaml", ".yml"}:
            continue
        try:
            body = path.read_text(encoding="utf-8")
        except UnicodeError:
            continue
        missing.extend(
            f"{path.relative_to(ROOT)}:{found}" for found in _ID.findall(body) if found not in known
        )
    assert missing == []
