# Wave 01 execution — Sprints 50 · 51 · 56

**Started:** 8 Dec 2026 · **Branch:** `dev/marathon` (wave work continues here; split PRs later)  
**Owner:** importing ChatGPT/Claude history in parallel (see § Owner import)

## Parallel tracks

| Sprint | Focus this wave | First tickets |
|---|---|---|
| **50** Brain core | One assembler, verify, sources, memory v2, deep, math, episodes | BRN-A1…A10 |
| **51** Vault + history | Import path ready for owner exports; vault scaffold | SBV history + STY examples |
| **56** Ops gate | Backup/restore scripts; CI Postgres job; pool when PG present | OPS-G1 owner-blocked until brew PG; G3 scripts first |

## Status board

| Ticket | Status |
|---|---|
| D-061 / D-062 / D-063 recorded | **done** |
| BRN-A1 one assembler | **done** — orchestrator helpers removed; fence inside `brain/context.py` |
| BRN-A4 stale router refusals | **done** — `is_supported` allows all intents as hints |
| BRN-A2…A3, A5–A10 | **next** (verify, sources, memory v2, deep, math, episodes, datasets, eval) |
| 51 import owner runbook + chatgpt path | **done** — [`OWNER-HISTORY-IMPORT.md`](OWNER-HISTORY-IMPORT.md), `chatgpt_history`, `import_chat_history.py` |
| 51 vault store / graph | **not started** (after import reviews flowing) |
| OPS-G3 backup/restore scripts | **done** — `scripts/backup.sh`, `restore.sh`, `test_backup_restore.sh` |
| OPS-G1 Postgres 16 CI job | **scaffolded** — `test-postgres` in CI; local run **blocked [OWNER]** (`psql` missing) |
| OPS-G1 local suite green | **blocked [OWNER]** — see `reports/SPRINT-56-PARTIAL.md` |

## Tests green this wave (subset)

`pytest` on assembler / router / fence / chatgpt import / backup restore — **30 passed** (plus backup shell drill).

## Owner import (you)

1. Export **ChatGPT** (Settings → Data controls → Export) and **Claude** (Settings → Export).
2. Copy zips to the host only (never commit): `~/jarvis-imports/` — steps in [`OWNER-HISTORY-IMPORT.md`](OWNER-HISTORY-IMPORT.md).
3. Survey: `python scripts/import_chat_history.py --provider chatgpt|claude --archive PATH --dry-run`; **review every candidate** before accept.
4. Meanwhile: install Postgres 16 for Sprint 56:
   ```bash
   brew install postgresql@16
   brew services start postgresql@16
   createuser -s jarvis || true
   createdb -O jarvis jarvis_test
   ```

## Next wave slice (still 50/51/56 until Done)

1. BRN-A2 verify + BRN-A3 sources  
2. BRN-A5 memory v2 columns  
3. Vault scaffold (51) once first dry-run import succeeds  
4. Owner: Postgres install → local `JARVIS_TEST_DATABASE_URL=… pytest -q`

## Rule

Three sprints in flight; merge still one PR-reviewable slice at a time when ready. No nested `dhruv-ai/` edits. No Co-Authored-By.
