# Dhruv-AI — Completed / Pending Merge

**Updated:** 5 Dec 2026 · This file tracks implementation that exists on a working branch but is not yet confirmed merged into `origin/main`. A dirty filename alone does not prove a feature is complete; each row must be reviewed and have tests/evidence before it is called completed.

## Working branch verified

- Branch: `sprint/ui-happy-journey-fixes` (PR #62)
- Base: current `origin/main` after #63 (`integrate/s8-s12`)
- S1–S7 and S8–S12 test integrate are on `origin/main` — see [Dhruv-AI — Merged](DHRUV-AI-MERGED.md).

## Previously dirty `dev/marathon` items

The public web-read / stored-provider-key work that lived only on dirty `dev/marathon` is now on `origin/main` via `fdd17bd`. Do not re-port it.

## Required completion process

1. Inspect diffs and determine ticket/feature for each change; do not infer from names.
2. Run focused tests, then the full required suite under Python 3.12 and SQLite/Postgres 16.
3. Split unrelated work into focused PRs. Record PR URL, CI result and merge SHA below.
4. After merge, move the item to [Dhruv-AI — Merged](DHRUV-AI-MERGED.md). Do not duplicate it there before the merge commit exists in `origin/main`.

| Ticket / capability | Files | Test evidence | PR | State / blocker |
|---|---|---|---|---|
| S0–S7 | see [DHRUV-AI-MERGED.md](DHRUV-AI-MERGED.md) | Merged. | #49–#56 | Merged into `origin/main`. Not owner-tested. |
| S8–S12 tests + gitleaks allowlist | `tests/test_s8_*`…`test_s12_*`, `scripts/release_readiness_check.py`, `.gitleaks.toml` | CI green on #63 (lint/sqlite/postgres/security/ci-ok). | #63 | Merged. Owner blockers remain (Playwright, hardware, EC2 SHA, sibling trading, manual acceptance). |
| UI Happy Journey (BE-FIX + UI-BUG + UI-FEAT) | `nodes/pc/agent.py`, `app/static/*`, brain/continuity rename, etc. | Focused 43+; CI green before rebase. | #62 | Open after rebase onto #63. Not owner-tested. Playwright pending. |

## Separate Codex snapshot

A different worktree was detached at `47dd7557fa2a5018d786d6e7c2cbca9764c88fc0` with its own edits in CI, telemetry, `app/main.py`, the static UI, and an untracked SSH deploy script. Those files were not copied into `dev/marathon` or into this baseline branch.
