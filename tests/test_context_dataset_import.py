from types import SimpleNamespace

import pytest

from app.memory import store as memory_store
from scripts import import_context_dataset as importer


def test_temporary_dataset_is_reviewable_and_tagged() -> None:
    rows = importer.load_records()
    assert len(rows) == 12
    assert all(row["status"] == "approved" for row in rows)
    assert all(row["sensitivity"] == "normal" for row in rows)
    memories = [importer.as_memory(row) for row in rows]
    assert all(item["source_ref"].startswith(importer.TEMP_DATASET_PREFIX) for item in memories)
    assert len({item["key"] for item in memories}) == len(memories)


def test_undo_requires_explicit_confirmation(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("sys.argv", ["import_context_dataset", "--undo-temporary"])
    with pytest.raises(SystemExit, match="Undo requires --confirm-undo"):
        importer.main()


def test_undo_removes_only_tagged_entries(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setattr(
        "sys.argv",
        ["import_context_dataset", "--undo-temporary", "--confirm-undo"],
    )
    monkeypatch.setattr(
        importer,
        "get_settings",
        lambda: SimpleNamespace(memory_database_url="postgresql://configured"),
    )
    entries = [
        {"entry_id": "poc-1", "source_ref": importer.TEMP_DATASET_PREFIX + "fact_1"},
        {"entry_id": "user-1", "source_ref": "user-note"},
    ]
    deleted: list[str] = []
    monkeypatch.setattr(importer.store, "init_db", lambda: None)
    monkeypatch.setattr(importer.store, "list_all", lambda limit: entries)
    monkeypatch.setattr(importer.store, "delete_by_id", deleted.append)

    assert importer.main() == 0
    assert deleted == ["poc-1"]
    assert "Removed 1 current temporary" in capsys.readouterr().out
