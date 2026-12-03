"""P0-5: times a person reads are India time, on the routes that return them."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from app.core.timefmt import show_ist
from app.memory import store as memory_store


def test_memory_api_renders_created_at_in_ist(client: Any) -> None:
    memory_store.write("user", "city", "Pune", source="user")
    listed = client.get("/api/v1/memory")
    assert listed.status_code == 200
    created = listed.json()["entries"][0]["created_at"]
    assert created.endswith(" IST")
    assert created[:10] == show_ist(datetime.now(UTC))[:10]
