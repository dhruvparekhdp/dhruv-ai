# Cursor Sprint 33 — Project Control Plane

**Status:** Proposed, 1 Dec 2026 · **Track:** Projects (see [`../PROJECTS-INTEGRATION-PLAN.md`](../PROJECTS-INTEGRATION-PLAN.md))  
**Depends on:** Sprint 08 SKL-001 (safe node shell), Sprint 20 (network guard), Sprint 21 (CI/CD, monitoring) merged  
**Estimate:** 7–9 engineering days across three repositories, plus owner server steps  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md)  
**Purpose:** Every project (crypto engine, NSE engine, DocAI, Jarvis itself) visible and operable at levels L0 and L1 from inside Jarvis:
- health;
- logs;
- deploy status;
- safe restarts.

The crypto engine's public data exposure is closed first.

## Starting point (verified 1 Dec 2026)

- **Same instance:** crypto (aiohttp, `:8080`, **public**) and NSE (aiohttp, `127.0.0.1:8090`) run on the EC2 instance with Jarvis. Each auto-deploys over SSH from its own GitHub workflow.
- **Public reads:** `GET :8080/api/paper`, `/api/status`, `/api/crypto/signals` and `/api/app-settings` return **200 to anyone**. `/api/delta/live` returns 401.
- **Admin auth differs per engine:** crypto uses an admin cookie or `API_AUTH_TOKEN` bearer; NSE uses `require_admin` cookie plus `require_secure_channel`.
- **Jarvis** has no notion of "projects". Fleet nodes exist; EC2 itself is not a node.

## Tickets

### PRJ-01 — Close the crypto engine's public data [both repositories, OWNER for nginx and security group]

Owner decision before code: choose one.
- **(a)** Bind the crypto engine to `127.0.0.1:8080` and serve its UI through nginx at `/crypto/` behind authentication. This matches how NSE is bound.
- **(b)** Keep the public port, but require auth on every `/api/*` read except `/health`.

**Recommendation: (a), plus close port 8080 in the security group.** The engine-side changes are in the crypto repository on branch `sprint/33-jarvis`:
- an auth decorator on read routes;
- the bind address from settings.

**Acceptance:**
- From outside: `curl http://52.62.37.4:8080/api/paper` fails or returns 401.
- Jarvis on the instance still reads through loopback.
- The engine's own UI still works for Dhruv.

### PRJ-02 — Project registry in Jarvis

`config/projects.yaml`, versioned, no secrets:

```yaml
- id: crypto
  name: Crypto signal engine
  repo: dhruvparekhdp/<crypto repo>
  host: jarvis-ec2
  service: crypto-engine
  base_url: http://127.0.0.1:8080
  health: /health
  contracts: [trading-v1, control-v1]
  token_env: CRYPTO_INTEGRATION_API_TOKEN
- id: nse
  service: nse-engine
  base_url: http://127.0.0.1:8090
  health: /api/health
  ...
- id: docai
  host: dhruv-ai
  base_url: http://dhruv-ai:8000
  ...
- id: jarvis
  service: jarvis
  ...
```

A loader validates it at boot. Base URLs are added to the network-guard allowlist automatically, and only these.

**Acceptance:** schema tests; a non-listed loopback URL is still refused by the guard.

### PRJ-03 — EC2 as an ops node

1. **Enrol.** Enrol `jarvis-ec2` as a Jarvis node with a new capability `OPS` and an exact allowlist, using SKL-001's argv runner with no shell:
   - `systemctl status|is-active <service>`;
   - `journalctl -u <service> -n <N> --no-pager`;
   - `systemctl restart <service>`;

   for the services in the registry only.
2. **Tools:**
   - `project.status(id)`: READ;
   - `project.logs(id, lines≤500)`: READ, secrets redacted (Sprint 20 filter);
   - `project.restart(id)`: DANGEROUS.

**Restart refusal.** `project.restart` is refused if the engine reports orders in flight (via `control-v1` `GET /state`) or a deploy is running.

**Acceptance:**
- Allowlist tests: any other unit or argument is refused.
- Restart refused while orders are in flight (fixture).
- Logs are redacted.

### PRJ-04 — Deploy status for every project

`project.deploys(id)` reads the project's GitHub Actions runs (read-only token, per repository) and the commit actually running (`git rev-parse` through the ops node, or a `/version` endpoint each project adds). The two are compared. A mismatch alerts: "NSE server runs `abc123`, `main` is `def456`" (the known NSE drift risk).

**Acceptance:** fixture GitHub API tests; mismatch alert test.

### PRJ-05 — `/version` endpoints [each repository]

Add `GET /version` (`{commit, built_at, started_at}`) to the crypto engine, NSE and DocAI, set at deploy time. Each repository's own tests cover it.

**Acceptance:** PRs open in each repository; the Jarvis fixtures match.

### PRJ-06 — Projects page and chat

- **UI.** A Command-mode page (Sprint 22 components), one card per project: health, version against `main`, last deploy, error-log count in the last hour, restart (with confirmation), open logs.
- **Chat.** The assistant gets `project.status` and `project.logs` (READ). "Is the NSE engine healthy?" works.

**Acceptance:** UI test with fixtures; chat scripted test.

### PRJ-07 — Unified alerts

Engine-side Telegram alerts keep working. Jarvis's monitoring job (Sprint 21 OPS-07) adds:
- per-project health down;
- version drift;
- error spikes;
- a failed deploy.

Delivered to the Jarvis inbox, de-duplicated against the engine's own Telegram messages by incident ID.

**Acceptance:** monitoring tests per condition.

### PRJ-08 — Record decisions

Add D-045 to D-048 to `docs/DECISIONS.md` (text in `PROJECTS-INTEGRATION-PLAN.md`) before PRJ-03.

## Out of scope

- Trading control: kill switch and strategies (Sprints 34 and 35).
- Changing how the engines deploy (their workflows stay; Jarvis observes them).

## Done when

- The crypto engine no longer leaks data publicly.
- Every project's health, version, deploys and logs are visible in Jarvis.
- Services restart safely from Jarvis with approval.

## Kickoff prompt

> Implement `docs/sprints/CURSOR-SPRINT-33-PROJECT-CONTROL-PLANE.md` following `docs/sprints/CURSOR-SPRINT-RULES.md` and `docs/PROJECTS-INTEGRATION-PLAN.md`. Ask Dhruv to choose PRJ-01 (a) or (b) first. Engine changes go to each engine's own repository and tests. The ops node runs only the exact allowlisted systemctl/journalctl commands for registered services, through the argv runner with no shell. Record D-045 to D-048 before PRJ-03.
