# Cursor Sprint 34 — Crypto Engine Integration (read and risk-reducing control)

**Status:** Proposed, 1 Dec 2026 · **Track:** Projects  
**Depends on:** Sprint 33 merged  
**Estimate:** 8–11 engineering days, mostly in the crypto engine repository  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md) · **Plan:** [`../PROJECTS-INTEGRATION-PLAN.md`](../PROJECTS-INTEGRATION-PLAN.md)  
**Purpose:** Jarvis reads everything from the crypto engine through `trading-v1` (L0), and can perform risk-reducing control (L2) through a new `control-v1`:
- kill switch;
- strategy pause;
- close a position;
- cancel an order.

**No risk-increasing action exists yet.** That is Sprints 37–38.

This sprint carries Sprint 08 SKL-003's crypto half. If SKL-003 is already done, verify it and skip TRD-routes work.

## Starting point (verified 1 Dec 2026)

- **Engine** (`~/personal/Tennis-bet/crypto-signal-engine`): aiohttp, routes registered in `scheduler/health.py` (about lines 7944–8084), about 207 test files.
- **Live trading:** Delta Exchange India, enabled only when `delta_india_mode == "live"` **and** `delta_india_live_orders` (`config/settings.py` about 330).
- **Engine risk:** `delta_india_kill_switch`, daily loss %, minimum wallet, `delta_live_coins` allowlist; `execution/delta_book.py` refuses on the kill switch.
- **No order API over HTTP:** `POST /api/delta/shadow-now` is shadow only; settings changes go through admin endpoints.
- **No trading-v1:** `/integration/v1/health` responds with a non-envelope body; everything else returns 404.

## Tickets — crypto engine repository (branch `sprint/34-jarvis`)

### CRY-01 — trading-v1 read routes

Implement `/integration/v1/{health, market/overview, signals, positions, trades, performance, risk, strategies}` exactly to `dhruv-ai/docs/contracts/trading-v1` (copy the schemas and fixtures into the engine's tests).

**Requirements:**
- every body is an envelope `{data, data_as_of, stale}`;
- money as decimal strings with currency;
- `mode` is `paper | shadow | research` per D-036; live positions appear under a separate `book: live` field added in Sprint 26 TRD-01's `account` resource;
- bearer `INTEGRATION_API_TOKEN` read scope;
- constant-time compare.

**Acceptance:** the engine's contract tests pass against the copied fixtures; Jarvis `tests/contracts` pass against live loopback in staging [OWNER].

### CRY-02 — `account` resource

Delta wallet, balances, marked equity, unrealised and realised P&L, margin used, leverage per position, liquidation price per position. Every value has `as_of`. No values are estimated; missing fields are explicitly `null` with a reason.

### CRY-03 — control-v1 (risk-reducing actions only)

`POST /integration/v1/control/{action}` with a **separate** `CONTROL_API_TOKEN` (control scope; never the read token). Actions:

| Action | Body | Engine behaviour |
|---|---|---|
| `kill_switch` | `{on: true\|false, reason}` | `on: true` → immediate; `on: false` requires `confirm_token` from a previous `kill_switch_status` call, to prevent replay |
| `strategy_pause` / `strategy_resume` | `{strategy_id, reason}` | Pause is immediate; resume only if the strategy passes its own checks |
| `close_position` | `{position_id, book, reason}` | Paper, or live when live is enabled; uses the engine's own close path and limits |
| `cancel_order` | `{order_id, book, reason}` | Engine's cancel path |
| `dry_run` | `{proposal}` | Engine evaluates a hypothetical order against all its limits and returns pass/fail with reasons. **Never executes** (used by Sprint 36) |

**Every action:**
- carries an `Idempotency-Key` header; repeats return the first result;
- is written to an engine-side `control_audit` table (append-only): caller, action, body hash, result, time;
- returns `{accepted, result, engine_reason}`.

**Acceptance:**
- Unit tests per action.
- Idempotency test.
- The read token is refused on control routes.
- No action can open a position or raise a limit (a test lists routes and asserts that).

### CRY-04 — `GET /integration/v1/control/state`

Returns kill-switch state, mode, `live_orders`, orders in flight, and last control actions. Used by `project.restart` refusal (Sprint 33) and by the UI.

## Tickets — Jarvis repository (branch `sprint/34-crypto`)

### CRY-05 — Tools

| Tool | Capability | Policy |
|---|---|---|
| `crypto.control.kill_switch_on` | WRITE | Special-cased **no approval** (D-046); available to Dhruv's direct actions and Telegram `/kill crypto` only, **not** to agents |
| `crypto.control.pause_strategy`, `crypto.control.close_position`, `crypto.control.cancel_order` | WRITE | DANGEROUS, single approval, 5-minute expiry. Agents may only *propose* them (Sprint 37); in this sprint they are reachable from the UI and API as Dhruv |
| `crypto.dry_run` | READ | Internal; used by Sprint 36 |

Each call sends an idempotency key derived from the approval ID.

### CRY-06 — UI

The Trading page (Command mode) shows crypto engine state:
- mode;
- kill switch, as a big switch with a confirmation;
- strategies with pause and resume;
- open positions with close;
- open orders with cancel;
- the control audit trail.

### CRY-07 — Telegram

`/kill crypto` and `/killstatus` work. Pause, close and cancel are offered as inline buttons with approval (L2 is allowed on Telegram per D-047).

**Acceptance:** end-to-end against a fixture engine:
- kill switch on with no approval;
- close position after approval;
- the second identical call is a no-op;
- the read token cannot control.

## Out of scope

- Opening positions or raising limits (Sprints 37–38).
- Changing Delta API keys from Jarvis.

## Done when

- Jarvis reads the crypto engine fully.
- Dhruv can stop trading, pause strategies, close positions and cancel orders from any client, with audit on both sides.
- Nothing in Jarvis can increase crypto risk.

## Kickoff prompt

> Implement `docs/sprints/CURSOR-SPRINT-34-CRYPTO-ENGINE-INTEGRATION.md` following `docs/sprints/CURSOR-SPRINT-RULES.md`. Engine work lives in `~/personal/Tennis-bet/crypto-signal-engine` with its own tests and its own PR; reuse the engine's existing kill-switch, close and cancel paths rather than writing new execution code. control-v1 in this sprint contains only risk-reducing actions plus `dry_run`; add a test that fails if a risk-increasing route appears. Separate read and control tokens.
