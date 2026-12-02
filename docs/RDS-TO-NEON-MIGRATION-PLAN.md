# RDS to Neon migration plan

**Status:** earlier option; superseded as the primary target by [SELF-HOSTED-DATA-PLATFORM-PLAN.md](SELF-HOSTED-DATA-PLATFORM-PLAN.md) after the user clarified the goal is consolidating projects on the home/system server  
**Updated:** 2026-11-27

## Findings from the live AWS account

Read-only inspection was performed through the existing EC2 host. The supplied PEM matched the EC2 key-pair name. The private key itself and both app `.env` files were not printed. The database connection used verified TLS with AWS's published RDS CA bundle; the temporary CA file was removed after each check.

| Item | Finding |
|---|---|
| RDS instance | `crypto-postgres`, PostgreSQL 18.3, `db.t4g.micro`, region `ap-southeast-2` |
| RDS storage | 20 GiB provisioned gp2; autoscaling enabled, maximum 1,000 GiB; single-AZ |
| Network | RDS endpoint is private; the existing EC2 host can reach it inside the VPC |
| Crypto app | `crypto-engine.service` reads a private `DATABASE_URL` that selects database `postgres` |
| NSE app | `nse-engine.service` reads a private `DATABASE_URL` that selects database `nse_engine` |
| PostgreSQL databases | `postgres` is 3,399,333,567 bytes (about 3.17 GiB); `nse_engine` is 8,345,279 bytes (about 8 MiB); `rdsadmin` is AWS-internal and is not an application migration target |
| User tables | `postgres`: 41; `nse_engine`: 4 |
| Extensions | `plpgsql` only in both application databases |
| Replication | The `postgres` connection reports it is not a read replica |

### Why Neon Free cannot take a full copy as-is

The `public.news_odds_snapshots` table in `postgres` is about 2,920 MiB including its TOAST data and indexes, with an estimated 1,135,802 rows from Oct 31 through Nov 27. It dominates the database size. The newest snapshot batch contains 100 rows. The app code inserts snapshots and the current news page reads the latest batch; no retention policy or other historical query path was found in the deployed source during this inspection.

The next largest tables are approximately `crypto_snapshots` at 203 MiB and `market_candles` at 73 MiB. The crypto app has a 120-day retention setting for crypto price snapshots; old rows are moved to archive tables rather than deleted. That retained archive must also be included in the storage check before choosing a Neon Free layout.

Neon's current Free plan provides 1 GB per project, 100 CU-hours per project per month, and up to 20 GB of total storage across projects. This RDS database is over 3 GB, so copying every row into one Free project will not fit. Splitting the snapshot table across projects would require a code and data-model change; it is not a drop-in migration. [Neon Free plan details](https://neon.com/blog/neon-free-plan-1-gb-per-project)

## Recommended path if the goal is $0 monthly database hosting

Use two Neon projects, one for each app database, provided the compacted `postgres` database remains safely below 1 GB and each app stays within its per-project compute/egress quotas:

1. Preserve a complete encrypted archive of both RDS databases before any transformation. Keep it outside Neon Free (for example, on a separately backed-up local/home disk). Verify the archive by restoring it to a disposable local PostgreSQL instance.
2. For the live crypto database, preserve all business/application tables and current operational state. Archive the older `news_odds_snapshots` history separately, then retain the latest batch in the Neon copy. The current app's observed read path uses the latest batch only, but confirm that losing in-database historical query access is acceptable before doing this.
3. Review `crypto_snapshots_archive` and other archive/log tables. Preserve them in the encrypted full archive; include them in Neon only if the final measured database remains comfortably below 1 GB.
4. Migrate `nse_engine` intact into its own Neon Free project; it is currently only about 8 MiB.
5. Add/verify retention or compaction for `news_odds_snapshots` before switching production traffic, so new snapshot rows do not refill the 1 GB allowance.
6. Change only the two server-side `DATABASE_URL` values to their respective Neon pooled endpoints. Keep the direct endpoint for bulk migration only. Do not put these credentials in the client, repository, chat, or logs.
7. Restart one service at a time, verify health and representative read-only screens, and monitor Neon storage, compute, and egress. Keep RDS running as rollback until both services pass acceptance checks.
8. Only after the user approves the final retirement, delete the RDS instance and then review/delete any retained automated backups and manual snapshots that are no longer needed. Removing RDS is irreversible for the live instance; snapshots can continue to cost money.

If all 3.2+ GiB must remain queryable in the live database, use a paid Neon plan or another host. Do not upgrade a Neon plan or incur charges without an explicit budget. A full all-data copy to Neon Free is not currently feasible.

## Migration workflow once Neon is signed in

### Preflight

- Create one project for crypto and one for NSE; select PostgreSQL 18 (Neon also supports newer majors, but matching the source major minimizes migration variables).
- Confirm the Free plan and quotas in the account UI.
- Save the two destination connection strings in a protected secret store. Use pooled endpoints for the apps and a direct endpoint for `pg_dump`/`pg_restore` if required.
- Measure exact database and archive-table sizes again immediately before migration. The catalog row counts above are estimates; the database sizes are measured.
- Record schema counts, indexes, constraints, functions, sequences, and migration-version tables. Verify that the tables are created through application migrations and not a provider-specific mechanism.

### Backup and transfer

- Produce full PostgreSQL 18 custom-format dumps for both databases from a trusted client in the VPC. Keep database passwords out of shell arguments, command history, process listings, and logs.
- Produce a separate full dump of `news_odds_snapshots` for the offline history archive.
- Restore the compact live crypto dump and the NSE dump to their matching Neon projects. If using the Neon Free archive plan, exclude old odds-snapshot rows from the live copy and load only the agreed current data.
- Migrate grants/ownership deliberately. The source application currently uses a privileged PostgreSQL account; create least-privilege Neon app roles rather than copying AWS master-user assumptions.
- Compare schema objects and counts, database sizes, latest timestamps, key application records, and application migration versions. Do not compare or print sensitive row contents.

### Cutover and rollback

- Update `DATABASE_URL` for `crypto-engine.service`, restart it, and verify before changing `nse-engine.service`.
- Update `DATABASE_URL` for `nse-engine.service`, restart it, and verify independently.
- Test writes only after restore verification and only in the intended production database. Confirm that both apps use their own databases/projects and that scheduled collectors resume normally.
- During the validation window, keep RDS as the unchanged rollback source. If an app fails, restore its original RDS URL and restart only that service.
- Once both services and backups are confirmed, ask for explicit approval before deleting RDS. Do not delete the archive or RDS snapshots as part of the cutover.

## Open decision

The data that blocks a complete Neon Free migration is the odds history. Pick one before I prepare the exact restore set:

- **Free:** keep all history in the encrypted archive, with the current odds batch and live app data in Neon Free; or
- **Preserve all queryable history:** use a paid Neon plan or another database host, after reviewing an estimate.

## Progress and safety

- Confirmed direct TLS connectivity from EC2 to private RDS.
- Ran only read-only metadata and aggregate queries; no application row contents, passwords, API keys, or admin credentials were retrieved, and no database state was changed.
- No Neon project was created, no RDS data was exported, no app configuration was changed, and no AWS resources or security-group rules were changed.
- Waiting for the user to sign in to Neon and confirm the history-retention choice.
