"""S4 security and functional hardening tests for personal-data import and memory."""

from __future__ import annotations

import io
import json
import stat
import zipfile
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.imports import claude_export, datasets, safe_zip
from app.memory import search as memory_search
from app.memory import store as memory_store


def _make_zip(members: dict[str, bytes | str]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in members.items():
            archive.writestr(name, data)
    return buf.getvalue()


# ---------------------------------------------------------------------------
# 1. Path traversal, absolute paths, symlinks, malformed encodings, secrets
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "bad_path",
    [
        "../etc/passwd",
        "nested/../../etc/passwd",
        "/etc/passwd",
        "subdir\\..\\secret.txt",
    ],
)
def test_archive_rejects_traversal_and_absolute_paths(tmp_path: Path, bad_path: str) -> None:
    payload = _make_zip({bad_path: "root:x:0:0"})
    archive_file = tmp_path / "bad.zip"
    archive_file.write_bytes(payload)

    with pytest.raises(safe_zip.ArchiveError):
        safe_zip.inspect_zip(archive_file)

    with pytest.raises(claude_export.ArchiveError):
        claude_export.inspect_archive(payload)


def test_dataset_zip_skips_traversal_absolute_and_symlink_members() -> None:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as archive:
        archive.writestr("../etc/passwd", "root:x:0:0")
        archive.writestr("/etc/passwd", "root:x:0:0")
        link = zipfile.ZipInfo("link.txt")
        link.create_system = 3  # Unix
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        archive.writestr(link, "/etc/passwd")
        archive.writestr("notes.txt", "Safe personal note about Cedar.")

    docs, issues = datasets._read_zip(buf.getvalue())
    assert docs == [("notes.txt", "Safe personal note about Cedar.")]
    reasons = dict(issues)
    assert reasons["../etc/passwd"] == "unsafe_archive_path"
    assert reasons["/etc/passwd"] == "unsafe_archive_path"
    assert reasons["link.txt"] == "unsafe_archive_path"


def test_malformed_utf8_encoding_is_rejected_cleanly(client: TestClient) -> None:
    bad_utf8 = b"\xff\xfe\x80\x81invalid-utf8"

    # Claude export returns ArchiveError (HTTP 400), never 500.
    bad_claude_zip = _make_zip({"conversations.json": bad_utf8})
    with pytest.raises(claude_export.ArchiveError, match="not valid JSON"):
        claude_export.load_preview(bad_claude_zip)

    resp = client.post(
        "/api/v1/imports/claude/preview",
        content=bad_claude_zip,
        headers={"content-type": "application/zip"},
    )
    assert resp.status_code == 400

    # Dataset import skips malformed file with explicit reason and completes batch.
    datasets.init_db()
    batch_id = datasets.create_batch("encoding-test", 2, len(bad_utf8) + 20)
    datasets.process_batch(
        batch_id,
        [
            ("corrupt.txt", bad_utf8),
            ("valid.txt", b"Valid UTF-8 note about Dhruv AI."),
        ],
    )
    batch = datasets.get_batch(batch_id)
    assert batch is not None
    assert batch["status"] == "ready"
    assert batch["records_total"] == 1
    assert batch["skipped_count"] == 1
    issues = datasets.list_issues(batch_id)
    assert any(
        i["source_path"] == "corrupt.txt" and i["reason"] == "invalid_text_or_json"
        for i in issues
    )


def test_secret_shaped_strings_are_quarantined_and_never_indexed(agents: Any) -> None:
    datasets.init_db()
    # Fixture strings shaped like credentials; not real secrets.
    bearer_sample = "Authorization: Bearer supersecret_tok_987654321"
    apikey_sample = "api_key=sk_live_not_a_real_key_123456"
    safe_note = "Dhruv prefers concise Python modules."

    batch_id = datasets.create_batch("secrets-test", 3, 200)
    datasets.process_batch(
        batch_id,
        [
            ("a.txt", bearer_sample.encode()),
            ("b.txt", apikey_sample.encode()),
            ("c.txt", safe_note.encode()),
        ],
    )
    batch = datasets.get_batch(batch_id)
    assert batch is not None
    assert batch["status"] == "ready"
    assert batch["records_total"] == 1
    assert batch["quarantined_count"] == 2

    issues = datasets.list_issues(batch_id)
    reasons = {i["reason"] for i in issues}
    assert "credential_pattern_authorization" in reasons
    assert "credential_pattern_api_key" in reasons

    # Secrets must never appear in dataset search results.
    assert datasets.search("supersecret_tok_987654321") == []
    assert datasets.search("sk_live_not_a_real_key_123456") == []
    assert len(datasets.search("concise Python")) == 1

    # Memory store also refuses secret-shaped values directly.
    with pytest.raises(memory_store.MemoryError_, match="refusing to store"):
        memory_store.write("user", "auth_header", bearer_sample)
    with pytest.raises(memory_store.MemoryError_, match="refusing to store"):
        memory_store.write("user", "api_key", "anything")


# ---------------------------------------------------------------------------
# 2. Duplicate content deduplication and count reconciliation
# ---------------------------------------------------------------------------


def test_dataset_deduplicates_identical_content_and_reconciles_counts(agents: Any) -> None:
    datasets.init_db()
    files = [
        ("note1.txt", b"Cedar Brain architecture uses SQLite."),
        ("note2.txt", b"Cedar Brain   architecture\nuses SQLite."),  # duplicate after normalize
        ("note3.txt", b"   "),  # empty
        ("note4.txt", b"password=should_be_quarantined"),  # secret
        ("note5.txt", b"Distinct note about Tailscale Funnel."),
    ]
    batch_id = datasets.create_batch("dedupe-test", len(files), sum(len(b) for _, b in files))
    datasets.process_batch(batch_id, files)

    batch = datasets.get_batch(batch_id)
    assert batch is not None
    assert batch["status"] == "ready"
    assert batch["files_total"] == batch["files_processed"] == 5
    assert batch["records_total"] == 2
    assert batch["skipped_count"] == 2  # 1 duplicate + 1 empty
    assert batch["quarantined_count"] == 1
    # Exact count reconciliation: records + skipped + quarantined == total input documents
    assert batch["records_total"] + batch["skipped_count"] + batch["quarantined_count"] == 5

    issues = datasets.list_issues(batch_id)
    assert any(
        i["source_path"] == "note2.txt" and i["reason"] == "duplicate_content"
        for i in issues
    )
    assert any(
        i["source_path"] == "note3.txt" and i["reason"] == "empty_text"
        for i in issues
    )
    # Only one chunk stored for the duplicated text.
    hits = datasets.search("Cedar Brain architecture")
    assert len(hits) == 1


# ---------------------------------------------------------------------------
# 3. Reversible import batch and idempotent undo with audit trail
# ---------------------------------------------------------------------------


def test_claude_import_undo_removes_derived_facts_audits_and_is_idempotent(agents: Any) -> None:
    payload = _make_zip({
        "conversations.json": json.dumps([
            {
                "uuid": "conv-undo-1",
                "chat_messages": [
                    {"sender": "human", "text": "remember that my editor is Neovim"},
                    {"sender": "human", "text": "remember that my password=topsecret"},
                ],
            }
        ])
    })

    from app.brain import candidates

    candidates.init_db()
    preview = claude_export.load_preview(payload)
    batch_id = preview["batch_id"]
    proposed = [p for p in preview["proposals"] if p["status"] == "proposed"]
    quarantined = [p for p in preview["proposals"] if p["status"] == "quarantined"]
    assert len(proposed) == 1
    assert len(quarantined) == 1

    # Accepting writes a derived memory entry.
    accepted = claude_export.accept_proposal(proposed[0]["candidate_id"])
    assert accepted["status"] == "accepted"
    assert any("Neovim" in row["value"] for row in memory_store.list_all("user"))

    # Deleting the batch removes the derived memory fact and logs a memory_audit entry.
    audit_before = len(memory_store.list_audit())
    removed_first = claude_export.delete_batch(batch_id)
    assert removed_first == 1
    assert not any("Neovim" in row["value"] for row in memory_store.list_all("user"))
    audit_after = memory_store.list_audit()
    assert len(audit_after) == audit_before + 1
    assert audit_after[0]["action"] == "delete"

    # Second undo is idempotent and leaves state clean.
    removed_second = claude_export.delete_batch(batch_id)
    assert removed_second == 0


def test_dataset_delete_batch_is_idempotent(agents: Any) -> None:
    datasets.init_db()
    batch_id = datasets.create_batch("undo-ds", 1, 32)
    datasets.process_batch(batch_id, [("doc.txt", b"UniqueUndoToken42 in dataset.")])
    assert len(datasets.search("UniqueUndoToken42")) == 1

    assert datasets.delete_batch(batch_id) is True
    assert datasets.search("UniqueUndoToken42") == []
    assert datasets.get_batch(batch_id) is None
    # Second delete returns False cleanly.
    assert datasets.delete_batch(batch_id) is False


# ---------------------------------------------------------------------------
# 4. Scope isolation (user vs project vs mission) and provenance citation
# ---------------------------------------------------------------------------


def test_scope_isolation_and_provenance_citation(agents: Any) -> None:
    user_entry = memory_store.write(
        "user",
        "timezone",
        "Asia/Kolkata IST",
        source="import",
        source_ref="imp_batch_1",
        confidence=0.85,
    )
    project_entry = memory_store.write(
        "project",
        "database",
        "Dual SQLite and Postgres 16",
        source="user",
        source_ref="msg_101",
        confidence=1.0,
    )
    msn_a = memory_store.write(
        "mission",
        "scratch",
        "Mission Alpha secret milestone",
        scope_key="msn_alpha",
        source="agent",
        source_ref="msn_alpha",
        confidence=0.75,
    )
    msn_b = memory_store.write(
        "mission",
        "scratch",
        "Mission Beta separate milestone",
        scope_key="msn_beta",
        source="agent",
        source_ref="msn_beta",
        confidence=0.75,
    )

    # Default search covers user + project, never mission scratch.
    default_hits = memory_search.search("milestone")["results"]
    default_ids = {r["entry_id"] for r in default_hits}
    assert msn_a["entry_id"] not in default_ids
    assert msn_b["entry_id"] not in default_ids

    # Mission-scoped search sees only its own mission plus user/project.
    alpha_hits = memory_search.search("milestone", mission_id="msn_alpha")["results"]
    alpha_ids = {r["entry_id"] for r in alpha_hits}
    assert msn_a["entry_id"] in alpha_ids
    assert msn_b["entry_id"] not in alpha_ids

    # Explicit scope filter isolates user vs project.
    user_only = memory_search.search("SQLite", scope="user")["results"]
    assert all(r["scope"] == "user" for r in user_only)
    assert project_entry["entry_id"] not in {r["entry_id"] for r in user_only}
    project_only = memory_search.search("SQLite", scope="project")["results"]
    assert [r["entry_id"] for r in project_only] == [project_entry["entry_id"]]

    # Provenance fields are preserved on retrieval for citation.
    cited = memory_search.search("Kolkata", scope="user")["results"]
    assert len(cited) == 1
    assert cited[0]["entry_id"] == user_entry["entry_id"]
    assert cited[0]["source"] == "import"
    assert cited[0]["source_ref"] == "imp_batch_1"
    assert cited[0]["confidence"] == pytest.approx(0.85)
