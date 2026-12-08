"""Memory v2: disputes and retrieval filters."""

from __future__ import annotations

from app.memory import search as memory_search
from app.memory import store


def test_dispute_keeps_both_rows_and_hides_old_from_search(agents) -> None:
    first = store.write("user", "city", "Pune")
    second = store.write("user", "city", "Bangalore", supersede=None)

    assert first["entry_id"] != second["entry_id"]
    assert second["supersedes"] is None
    assert store.get(first["entry_id"]) is not None
    assert store.get(first["entry_id"])["status"] == "disputed"
    assert store.get(second["entry_id"])["status"] == "active"

    current = store.read("user", "city")
    assert len(current) == 1
    assert current[0]["value"] == "Bangalore"

    pune_hits = memory_search.search("Pune")["results"]
    assert all(row["entry_id"] != first["entry_id"] for row in pune_hits)
    assert memory_search.search("Bangalore")["results"][0]["entry_id"] == second["entry_id"]


def test_explicit_supersede_still_links_versions(agents) -> None:
    first = store.write("user", "city", "Pune", source="user", source_ref="msg_1")
    second = store.write(
        "user",
        "city",
        "Bangalore",
        source="agent",
        source_ref="msn_1",
        supersede=first["entry_id"],
    )
    assert second["supersedes"] == first["entry_id"]
    assert store.get(first["entry_id"])["superseded_by"] == second["entry_id"]
    assert store.get(first["entry_id"])["status"] == "superseded"


def test_search_category_filter(agents) -> None:
    store.write("user", "food", "loves dosa", category="personal")
    store.write("user", "stack", "Python FastAPI", category="project")

    personal = memory_search.search("dosa", category="personal")["results"]
    assert personal and personal[0]["mem_key"] == "food"

    project = memory_search.search("FastAPI", category="project")["results"]
    assert project and project[0]["mem_key"] == "stack"
    assert all(row["mem_key"] != "food" for row in project)