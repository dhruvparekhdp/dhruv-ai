# Dhruv-AI — Completed / Pending Merge

**Updated:** 4 Dec 2026 · This file tracks implementation that exists on a working branch but is not yet confirmed merged into `origin/main`. A dirty filename alone does not prove a feature is complete; each row must be reviewed and have tests/evidence before it is called completed.

## Working branch verified

Checked again after the S0 worktree was created. The list is unchanged.

- Branch: `dev/marathon`
- HEAD: `c7bf804c1f752f5a67ce595c0b208492564ac980`
- `origin/main`: `492f8b7b558531575aa6f67270e0fd11935bc959`
- Local `main`: `8ba215ed2449012f9f1173ae75ba4ece7efee913` (older; do not use as the base)

## User changes to preserve

These files were dirty or untracked and were not edited, staged, or committed by the baseline. Status is **implementation present / not confirmed complete**.

### Modified

- `.gitignore` — adds `.migration-backups/` to the ignore list.
- `app/agent/engines.py` — if the env key is empty, the router reads a key saved in the provider store. A missing table returns an empty key.
- `app/agents/definitions/research.yaml` — research prompt says public `web.fetch` / `web.search` run without an approval card.
- `app/agents/runner.py` — the default runner uses the orchestrator’s current router; an echo completion that was offered tools is not stored as a successful tool task.
- `app/tools/cloud/escalation.py` — chat’s extra tool list includes `web.fetch` and `web.search`.
- `app/tools/cloud/web.py` — those two tools are policy `READ` instead of `EXTERNAL`.
- `docs/architecture/permission-matrix.md` — matrix text follows that policy change.
- `tests/test_chat_ladder.py`, `tests/test_knowledge.py`, `tests/test_local_first.py`, `tests/test_observability.py`, `tests/test_permissions.py` — expectations updated for the policy change. Not run as a dedicated suite in this baseline.
- Diff size at verification: 12 files, 98 insertions, 33 deletions.

### Untracked

- `:-` — not inspected as a product change; left in place.
- `dhruv-ai/` — nested repository. Not edited and not committed from the parent repo.
- `if-jarvis-were-my-ai.md` — left in place.
- `tests/test_web_mission_engines.py` — new tests for stored provider keys, public web reads, and echo tool missions. Not run in this baseline.

## Required completion process

1. Inspect diffs and determine ticket/feature for each change; do not infer from names.
2. Run focused tests, then the full required suite under Python 3.12 and SQLite/Postgres 16.
3. Split unrelated work into focused PRs. Record PR URL, CI result and merge SHA below.
4. After merge, move the item to [Dhruv-AI — Merged](DHRUV-AI-MERGED.md). Do not duplicate it there before the merge commit exists in `origin/main`.

| Ticket / capability | Files | Test evidence | PR | State / blocker |
|---|---|---|---|---|
| Public web reads and stored provider keys | The 12 modified paths plus `tests/test_web_mission_engines.py` | Diff reviewed. Focused tests not run. Do not call this complete. | — | Present only in the dirty `dev/marathon` checkout |
| S0 baseline trackers | `docs/DHRUV-AI-PLANNED.md`, `docs/DHRUV-AI-MERGED.md`, `docs/DHRUV-AI-COMPLETED-PENDING-MERGE.md`, `docs/DHRUV-AI-TESTED-BY-DHRUV.md` | SQLite `pytest -q` on `492f8b7`: 563 passed. Ruff and mypy baselines match. Postgres 16 absent. | https://github.com/dhruvparekhdp/dhruv-ai/pull/49 | Merged (`c3fdec0`). |
| S1 — Health/version SHA, backup/restore drill, and security/ops regression suite | `app/main.py`, `scripts/backup_restore_drill.py`, `tests/test_s1_security_ops.py` | SQLite focused suite (`test_s1_security_ops.py`, `test_auth.py`, `test_http_surface.py`): 44 passed. Ruff and mypy baselines match. Postgres 16 runs in CI (`test-postgres`). | `sprint/s1-auth-ops` | Integrated into `integrate/s1-s7`. Not deployed. |
| S2 persistent chats and groups | `app/core/telemetry.py`, `app/main.py`, `tests/test_s2_persistent_chats.py` | SQLite `pytest -q tests/test_s2_persistent_chats.py`: 4 passed. Ruff and mypy baselines match. Postgres 16 runs in CI (`test-postgres`). | `sprint/s2-persistent-chats` | Integrated into `integrate/s1-s7`. Not deployed. |
| S3 all pages and primary controls | `tests/test_s3_pages_controls.py` | SQLite `pytest -q tests/test_s3_pages_controls.py`: 66 passed. Ruff and mypy baselines match. Playwright browser run pending. | `sprint/s3-pages-controls` | Opened. Not merged. Not deployed. Not owner-tested. |
| S4 import memory hardening | `app/imports/claude_export.py`, `app/imports/datasets.py`, `tests/test_s4_import_memory.py` | SQLite `pytest -q tests/test_s4_import_memory.py`: 11 passed. Ruff and mypy baselines match. Postgres 16 runs in CI (`test-postgres`). | `sprint/s4-import-memory` | Opened. Not merged. Not deployed. Not owner-tested. |
| S5 brain search and local-first memory lookup | `app/brain/direct.py`, `tests/test_s5_brain_search.py` | SQLite `pytest -q tests/test_s5_brain_search.py`: 20 passed. Ruff and mypy baselines match. Postgres 16 runs in CI (`test-postgres`). | `sprint/s5-brain-search` | Opened. Not merged. Not deployed. Not owner-tested. |
| S6 domain evals and scorecard | `app/evals/scorecard.py`, `tests/test_s6_domain_evals.py` | SQLite `pytest -q tests/test_s6_domain_evals.py`: 7 passed. Ruff and mypy baselines match. | `sprint/s6-domain-evals` | Opened. Not merged. Not deployed. Not owner-tested. |
| S7 missions, approvals, workshop guard | `app/missions/scheduler.py`, `tests/test_s7_missions_workshop.py` | SQLite `pytest -q tests/test_s7_missions_workshop.py tests/test_missions.py`: 38 passed. Ruff and mypy baselines match. | `sprint/s7-missions-workshop` | Opened. Not merged. Not deployed. Not owner-tested. |

## Separate Codex snapshot

A different worktree was detached at `47dd7557fa2a5018d786d6e7c2cbca9764c88fc0` with its own edits in CI, telemetry, `app/main.py`, the static UI, and an untracked SSH deploy script. Those files were not copied into `dev/marathon` or into this baseline branch.
