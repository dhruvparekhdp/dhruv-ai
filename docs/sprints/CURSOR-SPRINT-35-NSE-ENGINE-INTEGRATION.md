# Cursor Sprint 35 — NSE Engine Integration (deployment, read and risk-reducing control)

**Status:** Proposed, 1 Dec 2026 · **Track:** Projects  
**Depends on:** Sprint 33 merged (can run in parallel with Sprint 34)  
**Estimate:** 8–11 engineering days, mostly in the NSE repository  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md) · **Plan:** [`../PROJECTS-INTEGRATION-PLAN.md`](../PROJECTS-INTEGRATION-PLAN.md)  
**Purpose:** The same as Sprint 34 for the NSE engine, plus fixing its deployment so production is known to match `main`.

## Starting point (verified 1 Dec 2026)

- **Engine** (`~/personal/nse`): aiohttp, `python -m engine.runner`, `127.0.0.1:8090`, systemd `nse-engine`, SSH deploy workflow; 66 test files.
- **Deployment drift:** `docs/DEPLOY_PROPOSAL.md` notes the server **may not be a git checkout**, so production may differ from `main`.
- **Broker:** Angel One SmartAPI (`broker/angel.py`), live only when `mode == "live"` **and** `live_orders`. Paper broker in `broker/paper.py`; defaults are paper.
- **Risk** (`core/risk.py`): kill switch, 2% daily loss, max open intraday/swing, sector cap, spread, circuit and news gates. The portal whitelist excludes `mode` and `live_orders` from remote change.
- **Existing endpoints:** `GET /api/golive` and `/api/guard` (go-live readiness and guard state); admin `POST /api/kill`, `/api/settings` behind `require_admin` plus `require_secure_channel`.
- **Storage:** SQLite `data_dir/engine.db`; optional Postgres for secrets.
- **No trading-v1.**

## Tickets — NSE repository (branch `sprint/35-jarvis`)

### NSE-01 — Deployment brought under control [OWNER on the server]

1. **Diagnose.** Cursor writes a read-only diagnosis script (`deploy/diagnose.sh`): is `~/nse-engine` a git checkout? Which commit? Local modifications? Python version, unit file, data directory, database size.
2. **Run it.** [OWNER] runs it on EC2 and pastes the output.
3. **Fix it.** Cursor writes the fix: convert to a git checkout at the matching commit, preserving `data/` and `.env`, with a rollback.
4. **Version endpoint.** `/version` from Sprint 33 PRJ-05.

**Acceptance:** the running commit equals `main` after the next deploy, as shown by Jarvis's drift check.

### NSE-02 — trading-v1 read routes

As in Sprint 34 CRY-01, to the same contract: INR money as decimal strings, `book` and `mode` fields, and a read bearer token.

**Acceptance:** contract tests in the NSE repository; Jarvis contracts against loopback in staging [OWNER].

### NSE-03 — `account` resource

Angel funds (available cash, used margin), holdings, positions (intraday vs delivery product), realised and unrealised P&L, each with `as_of`. Paper and live books are separate.

### NSE-04 — control-v1 (risk-reducing only)

Same envelope, tokens, idempotency and audit as Sprint 34 CRY-03, mapped to the NSE engine's existing paths:
- `kill_switch` → `/api/kill` logic;
- `strategy_pause` / `strategy_resume` (Book A / Book B or the engine's strategy IDs);
- `close_position`;
- `cancel_order`;
- `dry_run` → `core/risk.py` evaluation **without** placing.

The NSE-specific `dry_run` output includes the circuit, spread, sector-cap and news-gate results.

**Acceptance:** per-action tests; a route-listing test proves no risk-increasing action exists.

### NSE-05 — Go-live readiness in the contract

Expose `/api/golive` and `/api/guard` as `GET /integration/v1/control/golive` in envelope form: checklist items, pass/fail and evidence. Sprint 38 uses it as the engine-side half of the go-live gate.

**Acceptance:** contract fixture; the existing endpoint stays unchanged for the engine UI.

## Tickets — Jarvis repository (branch `sprint/35-nse`)

### NSE-06 — Tools, UI and Telegram

Mirror Sprint 34 CRY-05 to CRY-07 for NSE:
- `nse.control.*`;
- the Trading page's NSE section;
- `/kill nse`;
- `/kill all` (both engines, in parallel; each result reported).

**Acceptance:** end-to-end against a fixture NSE engine. `/kill all` reports both results, even if one engine is down.

### NSE-07 — Market-hours awareness

Jarvis knows NSE trading hours, holidays (from the engine) and IST. Close and cancel actions outside market hours show "will apply at open" or are refused per the engine's response, never assumed.

## Out of scope

- Opening positions or raising limits (Sprints 37–38).
- Broker credential management from Jarvis.

## Done when

- NSE production matches `main`.
- Jarvis reads it fully.
- Dhruv can kill, pause, close and cancel on NSE from any client.
- `/kill all` stops both engines.

## Kickoff prompt

> Implement `docs/sprints/CURSOR-SPRINT-35-NSE-ENGINE-INTEGRATION.md` following `docs/sprints/CURSOR-SPRINT-RULES.md`. Start with NSE-01's read-only diagnosis; never modify the server yourself. Reuse `core/risk.py` and the existing kill path; control-v1 holds only risk-reducing actions plus `dry_run`. Keep `mode` and `live_orders` unchangeable remotely in this sprint.
