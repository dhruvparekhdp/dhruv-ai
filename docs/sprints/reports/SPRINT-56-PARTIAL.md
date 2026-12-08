# Sprint 56 — partial report (in progress)

**Branch:** `dev/marathon` · **Date:** 8 Dec 2026

## Done this slice

| Ticket | What shipped | Evidence |
|---|---|---|
| OPS-G3 (scripts) | `scripts/backup.sh`, `scripts/restore.sh`, `scripts/test_backup_restore.sh` | Local `./scripts/test_backup_restore.sh` round-trip + tamper check |
| OPS-G1 (CI scaffold) | Postgres 16 service job in `.github/workflows/ci.yml` | GitHub Actions runs `make test` with `JARVIS_TEST_DATABASE_URL` |

## Blocked — OPS-G1 local / full green

**Owner:** Postgres 16 is not installed on the dev Mac (`psql` missing on PATH).

```bash
brew install postgresql@16
brew services start postgresql@16
createuser -s jarvis || true
createdb -O jarvis jarvis_test
JARVIS_TEST_DATABASE_URL=postgresql://jarvis@localhost:5432/jarvis_test .venv/bin/python -m pytest -q
```

Do not claim the Postgres suite is green locally until the above passes on this machine.

The CI Postgres job may fail on first runs until dialect-specific test/storage fixes land (S3-01 intent).

## Not started (this wave)

OPS-G2 pooling · OPS-G4 mission resume · OPS-G5 monitoring · OPS-G6 contention · OPS-G7 deploy gate · full restore drill into host scratch dir with report paste (O-2).

## Next

1. Owner installs Postgres 16 and runs the local suite.
2. Fix any Postgres failures surfaced in CI or locally.
3. Run a real restore drill on the host; paste output into `SPRINT-56-REPORT.md` when the sprint closes.