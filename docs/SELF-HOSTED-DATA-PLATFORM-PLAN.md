# Shared self-hosted data platform

**Status:** proposed target architecture; no production changes made  
**Updated:** 2026-11-27

## Objective

Consolidate project databases onto the home/system server as the primary environment, minimize recurring managed-service spend, retain 365 days of live data for Crypto and NSE, and preserve older history in compressed files that can be streamed back for analysis.

## Recommendation

Keep PostgreSQL as the shared database engine and move it from managed RDS to the home/system server. Run one local PostgreSQL service with a separate database and least-privilege role for each app. Bind it to loopback and the private Tailscale network only; never expose port 5432 to the public internet.

The home host already in the project notes has 16 GB RAM and 477 GB storage. The inspected crypto and NSE services already use PostgreSQL, so hosting the same engine locally avoids an engine rewrite and should handle their concurrent collectors and API processes more cleanly. The current RDS database is about 3.2 GiB; PostgreSQL itself is not the limiting factor here. The managed RDS service is the recurring charge.

Use Neon as an optional later destination for small or idle projects, not as the primary for this full dataset. Neon Free has a 1 GB per-project storage limit; the current Crypto database is already over 3 GiB. [Neon Free plan details](https://neon.com/blog/neon-free-plan-1-gb-per-project)

### Why not switch Crypto and NSE to SQLite now?

SQLite is a good fit for lightweight, single-host tools and the Crypto service has a SQLAlchemy path for SQLite. But the NSE service's main settings/audit store uses a PostgreSQL-specific `psycopg` adapter and PostgreSQL DDL. Moving both apps to SQLite would require code changes and migration validation, while one local PostgreSQL server already satisfies the consolidated-server goal. SQLite can remain a choice for future small standalone projects.

## Data retention and archive policy

- Keep **365 days** of working data for both Crypto and NSE in the live database, matching the requested operating window.
- Archive rows older than 365 days into **gzip-compressed JSON Lines** files, grouped by app, table, and month. Write and flush each archive before deleting its database rows; retain record IDs and checksums so archives can be validated and duplicate rows detected.
- Keep the archive directory outside the database's data directory and include it in encrypted, off-machine backups. Do not use plain `.txt` dumps for long-term sensitive data; compressed JSON Lines is readable, streamable, and smaller.
- For Crypto, the deployed source already has `db_retention_days = 365` and a `storage/cold_storage.py` gzip JSONL archiver. The separate `snapshot_retention_days = 120` setting moves crypto/commodity snapshots from live tables to archive tables; it is not the same as deleting history.
- The deployed generic archive table map does **not** include `news_odds_snapshots`. That table is about 2.85 GiB today, contains around 1.14 million snapshots from Oct 31–Nov 27, and lacks a discovered retention rule. Add `captured_at` to the archive mapping and verify archive/readback behavior before relying on the 365-day policy for it.
- The NSE RDS database is currently about 8 MiB. Its inspected storage adapter is PostgreSQL-specific; I did not find the same generic JSONL archive job in the NSE source. Add or verify a matching 365-day archive policy for any NSE time-series tables before cutover.
- The odds snapshot table alone grew about 2.85 GiB over 27 days. A simple straight-line estimate is roughly 38 GiB/year, but actual growth depends on collection volume and payload size. Measure disk usage monthly and alert before the server approaches capacity.

## Target layout

```text
Home/system server
├── crypto-engine ── local PostgreSQL: crypto database
├── nse-engine ───── local PostgreSQL: nse database
├── Jarvis/apps ──── own database per app as needed
└── data archives ── gzip JSONL, older than 365 days

EC2 fallback
└── encrypted database + archive backups; restore/run apps during a home outage
```

Start EC2 as a **backup and recovery host**, not a second writer. A live PostgreSQL standby can be considered later if automatic failover is required; it adds replication, split-brain, and ongoing compute/storage concerns. The first fallback milestone should be a documented restore and manual service start.

## Migration phases

### 1. Inventory and capacity

1. Enumerate every RDS instance, logical database, app service, local SQLite file, and data archive in every AWS region and project host.
2. Record each database's measured size, growth rate, extensions, schema version, and backup state. The currently verified instance has PostgreSQL 18.3 and only the built-in `plpgsql` extension.
3. Check free disk space on the home server, estimate at least 2× current database size for dump/restore/temporary files, and reserve room for about 40+ GiB/year of Crypto odds history at the present rate.
4. Confirm the 365-day rule for all active Crypto/NSE tables and identify data that should be archived rather than retained live.

### 2. Prepare the home server

1. Install a supported PostgreSQL major version compatible with the apps; use PostgreSQL 18 to match the source major.
2. Use separate databases/roles for Crypto, NSE, and each additional app. Rotate app credentials during cutover; do not reuse the RDS master user.
3. Bind PostgreSQL to loopback/private Tailscale interfaces only, use TLS for remote Tailscale clients, and allow only the app host(s) in the firewall.
4. Configure automated encrypted backups to a different disk or host. Keep at least one recent full backup and one tested restore path before the migration.
5. Configure monitored, scheduled archiving at 365 days, including `news_odds_snapshots` and NSE's time-series tables. Ensure the archive runs without blocking collectors.

### 3. Copy and verify

1. Take fresh full PostgreSQL dumps for `postgres` (Crypto) and `nse_engine` from a trusted client in the VPC. Keep passwords out of shell arguments, history, logs, and chat.
2. Restore into separate local PostgreSQL databases on the home server.
3. Compare schema objects, indexes, constraints, sequences, migration versions, table counts, time bounds, and database size. Validate representative app queries without displaying sensitive row contents.
4. Test the 365-day archive job on a disposable copy: archive a known old batch, verify JSONL checksums/counts, replay or query archived rows, and confirm only then that source rows are removed.

### 4. Cut over apps

1. Stop scheduled writers briefly or put them into maintenance mode for the final sync.
2. Update only the server-side database URLs for Crypto and NSE to their local PostgreSQL endpoints; keep credentials private and the database private.
3. Restart Crypto, verify health and the latest odds/candles/signals, then restart NSE and verify settings/audit/state. Confirm scheduled collectors resume.
4. Keep RDS unchanged as rollback until both apps pass the agreed observation window. If either app fails, restore its original RDS URL and restart that app.
5. After successful validation, request explicit confirmation before deleting the RDS instance or its snapshots/backups. Do not discard the encrypted archive or rollback backup as part of the cutover.

### 5. EC2 recovery

1. Send encrypted, checksummed PostgreSQL backups and gzip JSONL archives to the existing EC2 host on a schedule.
2. Document restore commands and run a recovery rehearsal on EC2.
3. During a home outage, restore the latest verified backup and start only the required apps. Define an acceptable recovery-point window before claiming this is high availability.

## Current verified state

- One RDS instance was inspected in `ap-southeast-2`; exhaustive cross-region/account inventory is still needed.
- `crypto-engine.service` connects to logical DB `postgres`; `nse-engine.service` connects to `nse_engine` on the same private RDS instance.
- The `postgres` database is 3,399,333,567 bytes (about 3.17 GiB); `nse_engine` is 8,345,279 bytes (about 8 MiB).
- `news_odds_snapshots` is the major growth source. Its latest batch has 100 rows; the inspected UI path reads the latest batch, but the history remains valuable unless the owner approves archiving it.
- No app database rows were changed, no app configuration was changed, and no AWS or DNS resources were modified during this assessment.

## Decisions still needed before execution

- Confirm whether the home/system host is the primary destination for **all** projects, with EC2 used for backup/recovery.
- Confirm the 365-day live retention window for the Crypto odds snapshot history and NSE tables; older rows will be archived as gzip JSON Lines.
- Set the backup schedule and recovery window for EC2 fallback.
- Review the cost estimate and confirm before the irreversible RDS retirement step.
