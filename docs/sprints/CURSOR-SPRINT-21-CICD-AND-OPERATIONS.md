# Cursor Sprint 21 — CI/CD and Operations

**Status:** Proposed, 1 Dec 2026 · **Run order:** 3rd  
**Depends on:** Sprint 20 merged  
**Estimate:** 6–9 engineering days, plus owner time on AWS and GitHub  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md) · **Runbook:** [`docs/CI-CD-EC2.md`](../CI-CD-EC2.md)  
**Purpose:** Every push is checked on both databases. Merges deploy to staging automatically, and tagged releases deploy to production after approval, with automatic rollback. The service survives restarts without losing work, and problems are visible before Dhruv notices them.

## Starting point (verified 1 Dec 2026)

- **CI** (`.github/workflows/ci.yml`) runs lint, typecheck, SQLite tests and security. It has **no Postgres job** and **no deploy job**.
- **Production** runs on EC2 behind nginx 1.24 at `https://52.62.37.4/jarvis/`, on Neon Postgres. The crypto engine shares the instance on port 8080.
- **Tailnet.** The instance is on the tailnet as `jarvis-ec2` (100.95.0.104).
- **Crypto engine deploys** use SSH (`appleboy/ssh-action`).
- **Known gaps:**
  - the scheduler was disabled on the live host (28 Nov);
  - missions do not resume after restart;
  - node loss does not reschedule work;
  - no backup or restore drill has been recorded;
  - `app/main.py` is about 1,700 lines.

## Tickets

### OPS-01 — CI on both databases

Replace `ci.yml` with the version in `CI-CD-EC2.md` §2: add `test-postgres` (service container `postgres:16`), `ci-ok` and `workflow_call`.

**Acceptance:** a PR shows both test jobs with equal test counts.

### OPS-02 — Deploy workflow and script in the repository

- Add `.github/workflows/deploy.yml` (§6) and `deploy/ec2/deploy.sh` (§4a).
- Add `deploy/ec2/jarvis-staging.service.example` and `deploy/ec2/nginx-staging.conf.example`.
- Add `tests/test_deploy_script.py`: `bash -n`, `shellcheck` when available, the sha regex, the environment table, and `--rollback` argument handling.

The workflow stays inert until the GitHub variables exist.

### OPS-03 — [OWNER] Apply the runbook

Cursor prints the exact commands from `CI-CD-EC2.md` §1, §3, §4 and §5, with placeholders resolved from §1's discovery output once Dhruv pastes it. Dhruv runs them:
- instance profile;
- IMDSv2;
- OIDC role;
- release layout;
- staging service and nginx route;
- GitHub environments, variables and branch protection.

**Acceptance:** the §8 verification table is filled in with dates in the sprint report.

### OPS-04 — Postgres connection pool

Use `psycopg_pool.ConnectionPool` for Postgres URLs (min 1, max 5, idle timeout under Neon's suspend time), behind `get_conn()`. SQLite stays unchanged.

**Acceptance:**
- Both databases green.
- A latency test shows the second query does not reconnect.
- Pool exhaustion raises a clear error, not a hang.

### OPS-05 — Missions resume after restart

On boot, `MissionScheduler` resumes missions in `RUNNING` with an expired lease, and in `PARKED` whose approval has been decided. Side-effecting tasks use the existing idempotency keys, so a resumed task never repeats a completed action.

**Acceptance:**
- A test kills the scheduler mid-mission (simulated); restart completes it.
- An approval decided after a restart continues its mission.

### OPS-06 — Node loss

When a node disconnects with a task in flight:
- an idempotent task is re-queued for another capable node;
- otherwise the task fails with "node lost during execution".

Never silently run it locally (invariant 8).

**Acceptance:** gateway tests for both paths.

### OPS-07 — Self-monitoring

A scheduled job (every 10 minutes) records into the alert inbox:
- stale trading or world feeds;
- schedule jobs that missed their window;
- provider failure streaks;
- disk above 85%;
- backup age over 26 hours;
- restart loops (more than 3 starts in an hour).

Each alert is raised once per incident and cleared on recovery.

**Acceptance:** a unit test per condition; no duplicate alerts across ticks.

### OPS-08 — Backups and restore drill

- `deploy.sh` already backs up SQLite before each deploy.
- Add `scripts/backup_neon.sh`: `pg_dump` custom format into `/var/backups/jarvis`, keeping the last 7.
- A systemd timer example runs it nightly.
- Document the restore commands for SQLite and Neon in `docs/SETUP-EC2.md`.

**[OWNER]** Run one restore into staging and record it.

### OPS-09 — Split `app/main.py`

Move routes into `app/api/<tag>.py` routers, one commit per router. Paths, response shapes and tests stay unchanged. `app/main.py` keeps the app factory, lifespan and router includes.

**Acceptance:** the OpenAPI document is byte-identical before and after (compare `/openapi.json`); all tests unchanged.

### OPS-10 — Scheduler and Telegram verified live [OWNER]

Set `JARVIS_SCHEDULE=1` on production. Run a todo reminder round-trip on Telegram. Record it.

### OPS-11 — Bring `SETUP-EC2.md` up to date

Rewrite it to match reality:
- nginx at `/jarvis/`;
- Neon;
- the release layout from `CI-CD-EC2.md`;
- the tailnet name `jarvis-ec2`;
- the staging service;
- backups.

Keep the free-tier guidance.

## Out of scope

- Moving production to the home server (Sprint 23).
- The crypto engine's own pipeline (optional, `CI-CD-EC2.md` §10).

## Done when

- A docs-only PR merged to `main` deploys to staging automatically.
- A `v*` tag waits for approval, then deploys production.
- A broken commit on staging rolls back by itself.
- Missions survive a restart.
- The monitoring alerts appear in the app.

## Kickoff prompt

> Implement `docs/sprints/CURSOR-SPRINT-21-CICD-AND-OPERATIONS.md` following `docs/sprints/CURSOR-SPRINT-RULES.md` and `docs/CI-CD-EC2.md`. Do the in-repository tickets; for OPS-03, OPS-08's drill and OPS-10, produce exact owner commands and stop for Dhruv. Never run AWS, GitHub-settings or server commands yourself. The main.py split must leave `/openapi.json` identical.
