# Cursor Sprint 44 — Full Project Coverage: Every Engine Capability in Jarvis

**Status:** Proposed, 1 Dec 2026 · **Track:** Projects  
**Depends on:** Sprints 34, 35, 40, 43 merged  
**Estimate:** 9–13 engineering days across Jarvis and both engines  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md) · **Plan:** [`../PROJECTS-INTEGRATION-PLAN.md`](../PROJECTS-INTEGRATION-PLAN.md)  
**Purpose:** Owner request: *"integrate each and every thing from those trading projects."* Inventory every capability the crypto and NSE engines have, and integrate each one into Jarvis under the Sprint 40 policy, through one of these paths:
- read (`trading-v1`);
- control (`control-v1`);
- a research job (`jobs-v1`);
- a link into the engine's own UI.

A coverage check proves nothing is left out, or says why.

## Starting point (verified 1 Dec 2026)

**Crypto engine** (survey of `scheduler/health.py` routes and others):
- **Read APIs**, mostly unauthenticated today (Sprint 33 closes them): `/api/status`, `/api/crypto/signals`, `/api/paper`, `/api/swing`, `/api/portal/*`, chart APIs, `/api/delta/live` (auth).
- **Admin:**
  - `POST /api/settings/toggle`, `/api/paper/config`, `/api/strategy/config`;
  - `GET/POST /api/app-settings`;
  - `/api/keys/*`;
  - simulator start and pause;
  - `POST /api/delta/shadow-now`.
- **Collectors:** Polymarket, Kalshi, Binance liquidations, DefiLlama, cross-asset prices, central-bank RSS, regional RSS, GDELT, FRED/Treasury, economic calendar.
- **Other:** Angular UI at `/app/`; Telegram notifier; an `india_equity_engine/` folder inside the repository (relationship to `~/personal/nse` unknown; RJ inventory must say).

**NSE engine:**
- **Read:** `/api/health`, `/api/today`, `/api/market`, `/api/paper`, `/api/swing`, `/api/portal/signals`, `/api/golive`, `/api/guard`.
- **Admin:** `POST /api/login`, `/api/kill`, `/api/settings` (whitelisted keys), `/api/keys/*`, `/api/quotes/refresh`, `/api/universe/exclude`.
- **Other:** news scoring (`scripts/refresh_news_scores.py`); data lake.

## Tickets

### COV-01 — Automated capability inventory [both engines]

A script in each engine, `scripts/jarvis_inventory.py`, emits `jarvis-inventory.json`:
- every HTTP route (method, path, auth requirement, handler module);
- every catalogued job (Sprint 43);
- every setting key (name, type, range, current-value source, **secret or not**);
- every collector and scheduler job;
- notification channels.

It runs in CI. A diff from the last release is attached to each release.

**Acceptance:** the inventory matches a hand-checked fixture for a few known routes; CI uploads it.

### COV-02 — Classification and mapping in Jarvis

Add `config/project-coverage.yaml`. Each inventory item gets exactly one disposition:

| Disposition | Meaning |
|---|---|
| `read` | Exposed through `trading-v1` or a new read resource |
| `control` | A `control-v1` action with a Sprint 40 policy row |
| `job` | A `jobs-v1` catalog entry (Sprint 43) |
| `ui_link` | Deep link into the engine's own UI; for rich engine pages not worth rebuilding |
| `excluded` | With a written reason (for example, "Angular dev mockup") |

A Jarvis CI check fails if any inventory item lacks a disposition.

**Acceptance:** the coverage check runs in CI against both inventories; the uncovered count is 0, or all exclusions are reasoned.

### COV-03 — Settings management through control-v1 [both engines]

1. **API.** `GET /integration/v1/control/settings` (non-secret settings with ranges) and `POST /integration/v1/control/settings` (one key per call). The engine validates the range.
2. **Policy.** Each key is classified in the engine's inventory as `reduce_risk`, `neutral` or `increase_risk`, and maps to Sprint 40 levels:
   - `neutral` (for example, a notification time): L1;
   - `reduce_risk` (for example, lower max positions): L2;
   - `increase_risk` (for example, raise risk per trade): L3 for paper, or L4 for live with the go-live rules.
3. **Never through this endpoint:** `mode` and `live_orders` (Sprint 38 ceremony only), and secrets (COV-05).

**Acceptance:**
- Engine tests per class.
- Jarvis policy mapping tests.
- `mode` and `live_orders` refused on this endpoint.

### COV-04 — Collectors, simulator and data operations

Control actions:
- collector enable/disable (L1);
- force-refresh a collector (L1, rate-limited);
- simulator start/pause (L1);
- NSE quotes refresh, universe exclude (L2) and include (L3);
- crypto shadow-now (L1, shadow only).

Each is idempotent and audited.

**Acceptance:** per-action tests on both sides.

### COV-05 — Keys and secrets (money-movement class)

Viewing which keys are **present** (never their values) is L0. Rotating or setting exchange or broker keys from Jarvis is an **L5 action, disabled by default** (owner decision on money movement). If Dhruv enables it on the Permission Control Center page:
- step-up;
- 24-hour cooldown;
- second confirmation;
- the key is sent once over loopback and never stored in Jarvis.

**Acceptance:** disabled-by-default test; when enabled, the cooldown and second confirmation are enforced; the value never appears in Jarvis logs, telemetry or the database (test).

### COV-06 — Read coverage for engine-only data

Every read API not yet in `trading-v1` that holds useful data gets a typed read resource, or a `ui_link` disposition. That covers swing book details, portal signals, chart data, the news scores, and prediction-market odds.

New resources include:
- `research/latest`;
- `signals/{id}/explain` (Sprint 26 TRD-03);
- `market/odds`;
- `news/scored`.

**Acceptance:** contract fixtures; Jarvis tools for each, with chat examples.

### COV-07 — Engine UIs inside Jarvis

`ui_link` items open the engine page in an authenticated panel. Same-origin through nginx (`/crypto/`, `/nse/`, Sprint 33 PRJ-01), linked from the Projects and Trading pages. No iframe of a public port.

**Acceptance:** links resolve; the auth handshake is documented and tested on staging [OWNER].

### COV-08 — `india_equity_engine` clarification

Inventory the `india_equity_engine/` folder inside the crypto repository. Is it a copy, a predecessor or a dependency of `~/personal/nse`? Record the answer; integrate or exclude with a reason.

**Acceptance:** a written finding in the coverage file.

### COV-09 — Coverage page

Under Projects: per engine, the coverage counts by disposition, uncovered items (should be 0), exclusions with reasons, and the inventory diff since the last release.

**Acceptance:** UI fixture tests.

## Out of scope

- Rebuilding engine dashboards that `ui_link` covers well.
- New engine features. This sprint exposes what exists.

## Done when

Every route, job, setting, collector and notification of both engines has a disposition. Everything actionable is reachable from Jarvis under the permission policy, and CI keeps it that way on every engine release.

## Kickoff prompt

> Implement `docs/sprints/CURSOR-SPRINT-44-FULL-PROJECT-COVERAGE.md` following `docs/sprints/CURSOR-SPRINT-RULES.md`. The inventory is generated by each engine and checked in CI; Jarvis fails CI on any item without a disposition. `mode`, `live_orders` and secrets never move through the settings endpoint; secrets are L5, disabled by default, and never stored in Jarvis.
