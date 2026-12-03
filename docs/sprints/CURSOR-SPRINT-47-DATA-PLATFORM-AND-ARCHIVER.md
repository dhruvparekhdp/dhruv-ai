# Cursor Sprint 47 — Self-Hosted Data Platform & 365-Day Archiver

**Status:** Proposed, 2 Dec 2026  
**Depends on:** `dev/marathon` (Sprint 21 `OPS-04`/`OPS-08`, Sprint 28 `app/privacy/`)  
**Estimate:** 6–8 engineering days  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md)  
**Source specs:** `docs/SELF-HOSTED-DATA-PLATFORM-PLAN.md`, `docs/ROADMAP.md` (Phase 3.5 Backups)  
**Purpose:** Build the 365-day gzip JSONL archival, checksum verification, replay/query engine, disk-growth monitor, and encrypted backup verification pipeline for Jarvis and sibling engines (Crypto/NSE).

---

## Tickets

### DATA-01 — Gzip JSONL Archiver with Checksums (`app/archive/archiver.py`)
1. Implement `archive_older_than(table, ts_col, cutoff_days=365, out_dir=...)`:
   - Groups rows by `(app, table, YYYY-MM)` into `<out_dir>/<app>/<table>/<YYYY-MM>.jsonl.gz`.
   - Writes a companion `.sha256` manifest with row count, min/max timestamp, and primary key set.
   - **Flush-before-delete invariant:** fsyncs `.jsonl.gz` and `.sha256`, verifies checksum + row count by reading back, and ONLY then deletes archived rows in bounded batches.
2. Add `replay_archive(archive_path)` to stream archived JSONL rows back for offline analysis or restore.

**Acceptance:** Round-trip archive -> verify -> delete -> replay tests pass on SQLite and Postgres 16; simulated write failure never deletes source rows.

### DATA-02 — Jarvis Retention Schedules & `news_odds_snapshots` Mapping
1. Wire `app/archive/archiver.py` into `app/schedule/jobs.py` for Jarvis telemetry/trajectories/old notifications (respecting `app/privacy/` retention rules).
2. Add an explicit retention/archive config schema (`config/archive_tables.yaml`) mapping `news_odds_snapshots` (`captured_at`, 365d), `crypto_snapshots` (120d), and NSE time-series tables so sibling engine `cold_storage.py` scripts share one verified manifest format.

**Acceptance:** Config validation test ensures every declared table has a valid timestamp column and retention window.

### DATA-03 — Disk-Growth & Backup Verification Monitor
1. Add `app/core/storage_monitor.py` checking DB size, archive directory size, and free disk space (`shutil.disk_usage`) with configurable warning thresholds (default 80% warn, 90% critical).
2. Expose metrics in `GET /api/v1/system/storage` and wire alerts into `app/alerts/store.py`.
3. Add `scripts/verify_backup_restore.py` that takes a backup/archive, restores it into a disposable SQLite or Postgres test DB, compares row counts and checksums, and emits a pass/fail JSON report.

**Acceptance:** Storage threshold alerts fire in tests; backup-restore verification script passes end-to-end on a seeded fixture DB.

---

## Done when

- `make check` and Postgres 16 suite pass.
- `docs/sprints/reports/SPRINT-47-REPORT.md` written.

## Kickoff prompt

```
Read CLAUDE.md, docs/DECISIONS.md, docs/SELF-HOSTED-DATA-PLATFORM-PLAN.md, docs/sprints/CURSOR-SPRINT-RULES.md, and docs/sprints/CURSOR-SPRINT-47-DATA-PLATFORM-AND-ARCHIVER.md in full.
Implement DATA-01 through DATA-03 with failing tests first, one commit per ticket, on SQLite and Postgres 16. Run make check and write docs/sprints/reports/SPRINT-47-REPORT.md.
```
