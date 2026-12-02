"""Import reviewed Dhruv AI context records into the persistent memory store.

Dry-run is the default. Only rows marked approved and normal sensitivity are
eligible; private and proposal rows stay local for human review.
"""

from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path
from typing import Any

from app.core.config import get_settings
from app.memory import store

DATA_DIR = Path(__file__).resolve().parents[1] / "data" / "dhruv-ai-conversation-lab"
FILES = ("memory-seed.jsonl", "project-knowledge-v1.jsonl")


def load_records() -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for filename in FILES:
        path = DATA_DIR / filename
        for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            row = json.loads(line)
            records.append({**row, "_source_file": filename, "_line": line_number})
    return records


def as_memory(row: dict[str, Any]) -> dict[str, Any]:
    value = row.get("value") or row.get("text") or ""
    expiry = row.get("expires")
    try:
        if expiry:
            date.fromisoformat(str(expiry))
    except ValueError:
        expiry = None
    return {
        "scope": row.get("scope", "project"),
        "key": row.get("key") or row.get("id"),
        "value": value,
        "source": "import",
        "source_ref": f"context_{row.get('id', 'unknown')}",
        "confidence": row.get("confidence", 0.8),
        "sensitivity": row.get("sensitivity") if row.get("sensitivity") in {"normal", "private"} else "private",
        "expires_at": f"{expiry}T00:00:00+00:00" if expiry else None,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="write reviewed records to MEMORY_DATABASE_URL")
    args = parser.parse_args()

    rows = load_records()
    eligible = [
        row for row in rows
        if row.get("status") == "approved" and row.get("sensitivity", "normal") == "normal"
    ]
    skipped = len(rows) - len(eligible)
    print(f"Context dataset: {len(rows)} rows; {len(eligible)} approved normal rows; {skipped} held for review.")
    for row in eligible:
        item = as_memory(row)
        print(f"  {item['scope']}/{item['key']} ({row['_source_file']}:{row['_line']})")

    if not args.apply:
        print("Dry run only. Add --apply after reviewing this exact list.")
        return 0

    settings = get_settings()
    if not settings.memory_database_url:
        raise SystemExit("MEMORY_DATABASE_URL is unset; refusing to write to the primary app database.")
    if not eligible:
        print("No approved normal rows to import.")
        return 0

    store.init_db()
    for row in eligible:
        store.write(**as_memory(row))
    print(f"Imported {len(eligible)} reviewed rows into the dedicated memory database.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
