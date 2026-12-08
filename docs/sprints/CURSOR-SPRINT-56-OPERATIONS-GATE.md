# Cursor Sprint 56 — Operations Gate: Prove the Host Before Scaling On It

**Status:** Proposed, 6 Dec 2026 · **Run order:** run in parallel with Sprint 50 (independent of it)  
**Depends on:** nothing new; closes the marathon's oldest open items  
**Estimate:** 6–9 engineering days + 1 owner half-day  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md)  
**Why now:** every sprint in the 50-series assumes a host that survives restarts, restores, and
concurrent jobs. None of that has been proven: the Postgres suite has never run (P0-3), the
restore drill has never run (O-2), and the live scheduler was last seen off (28 Nov). Building
agency automation on an unproven host is how "approved" and "done" quietly diverge.

## Starting point (verified 6 Dec 2026)

- `docs/sprints/MARATHON-LEDGER.md`: P0-3 `pending` (no Postgres on the Mac); O-1/O-2 owner steps open; `make check` last completed before P0-5.
- `docs/sprints/ALL-IN-ONE-LEDGER.md`: S3-01 (CI both DBs), S3-05 (pool), S3-06 (mission resume), S3-07 (monitoring) all `todo`.
- `app/core/db.py` opens a fresh connection per query — no pooling (kickstart guide finding #4).
- `app/schedule/runner.py` runs hourly jobs with per-job state; no cross-job locking test exists.

## Tickets

### OPS-G1 — Postgres 16 everywhere it matters
1. [OWNER half-day] `brew install postgresql@16`, `createuser -s jarvis && createdb -O jarvis jarvis_test` (command in the marathon ledger).
2. CI: extend `.github/workflows/ci.yml` with a Postgres 16 service job running the full suite (`S3-01`). The SQLite job stays.
3. Fix whatever falls out — the dual-dialect class of bug is exactly what this run exists to catch. Do not weaken a test to pass Postgres; fix the storage code (D-002).

**Acceptance:** full suite green on SQLite and Postgres 16 in CI, on this branch, and the ledger rows flip to `done`.

### OPS-G2 — Connection pooling for Postgres
1. `psycopg_pool.ConnectionPool` behind `get_conn()` for `DATABASE_URL` and `MEMORY_DATABASE_URL` (min 1, max 5); SQLite path unchanged (single writer is SQLite's best case, D-027).
2. Pool exhaustion must fail honestly (a clear error), not hang; the transaction-scoping of `get_conn()` is preserved exactly — every caller keeps `with get_conn() as conn` semantics.
3. Latency check: a chat turn's DB round-trips on a networked Postgres drop measurably (record before/after in the report).

**Acceptance:** both databases green; a pool-exhaustion test fails loudly; no caller signature changes.

### OPS-G3 — Backup and one recorded restore drill
1. `scripts/backup.sh`: SQLite file + agency DB + secrets key file → timestamped, encrypted (age or openssl), off-host copy command stubbed for the owner's target.
2. `scripts/restore.sh --into <dir>`: restores and verifies by row counts on the tables that matter (memory, missions, agency).
3. A **drill, not a script review**: the sprint report records an actual restore into a scratch directory with row-count evidence per table. [OWNER] schedules the recurring job on the host.

**Acceptance:** restore drill output pasted into `docs/sprints/reports/SPRINT-56-REPORT.md`; a tampered backup file fails verification.

### OPS-G4 — Mission resume after restart (S3-06)
1. A scripted test: create a mission, run one task, kill the process mid-second-task, restart the app, and verify boot reconciliation requeues the task (lease lapse) and the mission completes with the same idempotency keys.
2. Approvals decided *after* a restart still continue their missions (approval rows are in the mission DB — verify the resume path reads them).

**Acceptance:** the kill/restart test passes on both databases; a duplicate side effect (double send, double write) is asserted absent.

### OPS-G5 — Monitoring basics (S3-07)
1. `GET /api/v1/health/expanded` (or extend `/api/v1/system`): uptime, disk free, DB backend + pool stats, last successful run per schedule job, stale feeds, backup age, provider availability, agency halt state.
2. An alerts-inbox rule set for: schedule job missed twice, backup older than 48 h, disk under 15%, provider failure burst, social/mail account `expired`.
3. Optional push to Telegram for the alert classes the owner selects.

**Acceptance:** each condition fires a scripted alert exactly once per dedupe window; quiet hours respected (existing rules).

### OPS-G6 — Concurrent-job contention test
1. Test that runs reminders + watchers + consolidation + briefing jobs concurrently against one store and asserts no lost update, no duplicate write, and bounded lock wait (SQLite single-writer: assert serialization, Postgres: assert no deadlock).
2. Add per-job advisory locking on Postgres (`pg_advisory_lock`) and a no-op note for SQLite where the writer lock already serialises.

**Acceptance:** the contention test passes 10 consecutive runs on both databases.

### OPS-G7 — Deploy script with health gate and rollback (S3-02/S3-03)
1. `scripts/deploy.sh`: build → stop → migrate → start → poll `/health` (auth aware) → on failure, restore previous venv/tag and start again.
2. Deploy notes template added to the sprint-report template (env vars, migrations, rollback).

**Acceptance:** a scripted deploy with a deliberately broken migration rolls back and serves the previous version.

## Done when
- CI runs the suite on both databases; a backup has been restored in anger; a killed process resumes its mission; monitoring sees a missed job.
- Ledger rows P0-3, O-1..O-5, S3-01/05/06/07 flip to `done`; `docs/sprints/reports/SPRINT-56-REPORT.md` written.

## Kickoff prompt

```
Read CLAUDE.md, docs/DECISIONS.md, docs/sprints/CURSOR-SPRINT-RULES.md, docs/sprints/MARATHON-LEDGER.md, and docs/sprints/CURSOR-SPRINT-56-OPERATIONS-GATE.md in full.
First report: branch, HEAD, git status. Never edit the nested dhruv-ai/ clone.
If Postgres 16 is not installed, stop at OPS-G1 and list the exact owner command; do not fake the run.
Implement OPS-G1..OPS-G7, failing test first, one commit per ticket. Record the restore drill evidence in the report. Open an unmerged PR to main.
```
