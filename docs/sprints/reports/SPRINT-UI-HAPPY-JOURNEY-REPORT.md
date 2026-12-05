# Sprint Report — UI Happy Journey, Missing Wiring & Backend Fixes

**Branch:** `sprint/ui-happy-journey-fixes`  
**Base:** `origin/main` `21d055c`  
**Date:** 5 Dec 2026  
**Sprint doc:** [`CURSOR-SPRINT-UI-HAPPY-JOURNEY-FIXES.md`](../CURSOR-SPRINT-UI-HAPPY-JOURNEY-FIXES.md)

## Tickets

### Part 3 — Backend (done)

| Ticket | Commit | Notes |
|---|---|---|
| BE-FIX-01 | `1e2a3e8` | PC agent: `shell=False` + `shlex.split`, non-empty `--allow`, relative paths jail to `roots[0]`, `asyncio.to_thread` for tools |
| BE-FIX-02 | `9b0622d` | Continuity tables renamed to avoid colliding with brain `episodes` / `memory_candidates`; D-058 |
| BE-FIX-03 | `2ff9bf0` | Coding / trading / OS intents treated as supported |
| BE-FIX-04 | `5668333` | Alert evaluation wired into schedule; watcher exceptions logged |
| BE-FIX-05 | `e5820bf` | Fleet kill switch enforced on gateway + `/api/v1/nodes/dispatch` |
| BE-FIX-06 | `f80051e` | `validate_plan()` before building tasks |
| BE-FIX-07 | `430de03` | Workspace route subprocess work offloaded with `to_thread` |
| BE-FIX-08 | `6c15ef6` | Schedule exception logging + tracker refresh |

### Part 1 — UI bugs (done)

| Ticket | Commit |
|---|---|
| UI-BUG-01 … UI-BUG-12 | `8198852` … `59261ab` (+ PT018 hygiene `fc6f6dc`) |

### Part 2 — Missing UI wiring (done)

| Ticket | Commit |
|---|---|
| UI-FEAT-01 … UI-FEAT-06 | `af5b7c2` … `b075ab3` (+ PT018 hygiene `afe076e`) |

## Tests

- New BE-FIX focused files: **26 passed**
- Related BE suite (nodes/router/missions/workspaces): **139 passed** (at Part 3 close)
- `tests/test_ui_bugs.py` + `tests/test_ui_feats.py`: **19+ passed**
- Full SQLite suite at Part 2 close: **751 passed** (then PT018 hygiene)
- BE-FIX-02 on Postgres 16 (when available): **3 passed**
- `python -m scripts.baseline check`: **ruff + mypy match**
- Playwright browser E2E: **pending** (Playwright not installed in venv)

## Decisions

- **D-058** — continuity table naming split from brain stack (see `docs/DECISIONS.md`)

## Owner steps outstanding

- Merge this PR after review (do not auto-deploy)
- Install Playwright and run desktop/mobile Happy Journey smoke if desired
- Local Postgres 16 full suite on this branch (CI `test-postgres` covers PRs)
- S8–S12 blocker PRs remain open and separate: #57–#61 (leave open)
- Hardware / EC2 SHA / manual acceptance blockers from S11–S12 stay open

## Risks

- Cursor injected `Co-authored-by: Cursor <cursoragent@cursor.com>` on several commits despite CLAUDE.md; strip on merge if required for public history
- Agency estimates/KPIs/deliverables have create-only APIs — UI shows honest empty/unavailable copy, not fabricated lists
- `GET /api/v1/project-workspaces` remains task-scoped (`task_id` required)

## Deploy notes

- No schema migrations requiring downtime beyond additive/rename continuity tables (see BE-FIX-02)
- Node agents: `--allow` must be non-empty after BE-FIX-01
- Rollback: revert this branch / redeploy previous `main` SHA; continuity table renames need a matching code revert
