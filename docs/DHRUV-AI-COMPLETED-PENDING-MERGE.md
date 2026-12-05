# Dhruv-AI — Completed / Pending Merge

**Updated:** 5 Dec 2026 · This file tracks implementation that exists on a working branch but is not yet confirmed merged into `origin/main`.

## Working branch verified

- `origin/main` = `454066753ea5dfd0c8c0ee5b1982d3ab79181659` (includes #62 UI Happy Journey and #63 S8–S12 integrate).

## Required completion process

1. Inspect diffs and determine ticket/feature for each change; do not infer from names.
2. Run focused tests, then the full required suite under Python 3.12 and SQLite/Postgres 16.
3. Split unrelated work into focused PRs. Record PR URL, CI result and merge SHA below.
4. After merge, move the item to [Dhruv-AI — Merged](DHRUV-AI-MERGED.md).

| Ticket / capability | Files | Test evidence | PR | State / blocker |
|---|---|---|---|---|
| Public web reads / dirty `dev/marathon` leftovers | parent checkout only | Not part of origin/main unless already landed via `fdd17bd` | — | Preserve on `dev/marathon`; do not overwrite |
| Owner acceptance / EC2 served SHA / Playwright / hardware / sibling trading | — | Not recorded | — | Still open blockers in [DHRUV-AI-TESTED-BY-DHRUV.md](DHRUV-AI-TESTED-BY-DHRUV.md) |

