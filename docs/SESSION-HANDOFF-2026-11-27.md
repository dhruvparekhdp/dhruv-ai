# Session handoff — 2026-11-27

This file preserves the working context for resuming later today. It summarizes decisions and pending work from this Codex thread; it contains no passwords, API keys, PEM contents, or live database connection strings.

## Current direction

- User wants a low-cost setup where project services and databases can consolidate onto a home/system server.
- Target: one private local PostgreSQL service with a separate database and role per app; home host primary, existing EC2 host as backup/recovery to start.
- Keep 365 days of working data for Crypto and NSE. Archive older history to compressed JSON Lines files, preserve it, and keep archives in encrypted off-machine backups.
- Neon Free is no longer the proposed primary target for the full data set. Its current 1 GB per-project limit does not fit the Crypto database as-is.
- Do not expose PostgreSQL publicly. No production database configuration, RDS, DNS, or AWS resources have been changed.

## Verified database/host findings

- Home host notes in the project identify Debian 13, Intel i5-1235U, 16 GB RAM, and 477 GB storage. The exact Lenovo model/machine type is not present.
- The supplied `crypto-key.pem` matched the EC2 key-pair name. Its contents were not displayed. Read-only SSH inspection succeeded.
- The EC2 host runs the Crypto and NSE services. Their private `.env` files were parsed without printing values.
- Both services use the same private RDS PostgreSQL 18.3 instance in `ap-southeast-2`: Crypto connects to logical database `postgres`; NSE connects to `nse_engine`.
- Measured database sizes: `postgres` about 3.17 GiB; `nse_engine` about 8 MiB. RDS has only the built-in `plpgsql` extension in those two databases.
- `public.news_odds_snapshots` is about 2.85 GiB, approximately 1.14 million estimated rows from Oct 31 to Nov 27, 2026. The latest batch has 100 rows. The deployed news page reads the latest batch; no retention rule for older odds rows was found.
- Crypto code has a general 365-day database retention setting and a gzip JSONL cold-storage archiver. Its separate crypto/commodity snapshot rule moves live rows after 120 days. The generic archive table map omits `news_odds_snapshots`.
- The inspected NSE database is small and uses a PostgreSQL-specific adapter. A matching generic JSONL archive job was not found in that source tree; verify the user's stated 365-day setting against every NSE time-series table before cutover.
- At the observed odds-snapshot growth rate, a straight-line year is roughly 38 GiB; this is an estimate, not a forecast. Home disk capacity appears ample, but monitor it.

## Lenovo RAM question pending

The current notes only provide i5-1235U and 16 GB; RAM layout varies by exact Lenovo model. Ask Dhruv to run this on the Debian laptop and send the two lines:

```bash
cat /sys/class/dmi/id/product_name /sys/class/dmi/id/product_version
```

Then check Lenovo's official machine-specific specification for soldered memory, SO-DIMM slots, maximum capacity, and compatible memory. Do not recommend opening it or buying RAM before identifying the model.

## Local plans

- [SELF-HOSTED-DATA-PLATFORM-PLAN.md](SELF-HOSTED-DATA-PLATFORM-PLAN.md) — recommended shared local PostgreSQL architecture and staged migration.
- [RDS-TO-NEON-MIGRATION-PLAN.md](RDS-TO-NEON-MIGRATION-PLAN.md) — earlier Neon Free option, now marked as superseded for the primary target.
- [MAIL-SERVER-PLAN.md](MAIL-SERVER-PLAN.md) — self-hosted mail outline for `dhruvparekh.in`; no public mail ports or DNS records were changed.

## Next steps when resuming

1. Identify the Lenovo model from the command output, then verify the official RAM configuration.
2. Confirm the home host is primary and EC2 is backup/recovery.
3. Reconcile the 365-day retention setting with all Crypto/NSE tables, especially `news_odds_snapshots`, before writing or running archive jobs.
4. Inventory every project database and any SQLite files before the server consolidation.
5. Prepare backups and a tested restore before changing app database URLs. Keep RDS as rollback until both apps are verified; request action-time confirmation before deleting RDS or snapshots.

## Git/worktree note

The checkout has pre-existing unrelated modifications and untracked files. This handoff and the architecture plans were saved locally; no commit or Git push was made. Confirm the intended remote and scope before pushing these notes.
