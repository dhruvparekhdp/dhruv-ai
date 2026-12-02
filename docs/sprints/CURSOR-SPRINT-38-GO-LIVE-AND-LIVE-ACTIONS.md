# Cursor Sprint 38 — Go-live Gate and Live Trade Actions

**Status:** Proposed, 1 Dec 2026 · **Track:** Projects  
**Depends on:** Sprint 37 merged **and** its 4-week paper track record with zero `unknown` outcomes; Sprint 28 (audit and outbound log); Sprint 21 (monitoring, backups)  
**Estimate:** 8–12 engineering days, plus owner review time; **the go-live itself is an owner act, not a ticket**  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md) · **Plan:** [`../PROJECTS-INTEGRATION-PLAN.md`](../PROJECTS-INTEGRATION-PLAN.md)  
**Purpose:** Let Dhruv make live trade changes from Jarvis, safely. Every risk-increasing live action needs:
- a passing risk report;
- step-up authentication;
- a short-lived exact approval;
- a price guard;
- caps in Jarvis and in the engine;
- reconciliation with the exchange or broker.

Switching an engine to live is a separate gated ceremony.

## Pre-conditions (checked by code, not trust)

1. Sprint 37's paper track record: 4 weeks or more, zero `unknown`, reconciliation clean.
2. Engine-side go-live checklists pass: NSE `/integration/v1/control/golive` (Sprint 35 NSE-05); crypto's equivalent (CRY-08 below).
3. Backups restored successfully in the last 7 days (Sprint 21).
4. Kill switch tested end to end in the last 7 days (LIV-07).

## Tickets

### CRY-08 / NSE-08 — Engine go-live checklist and live execute [engine repositories]

**Crypto:** add `GET /integration/v1/control/golive`, which reports:
- Delta keys present (not values);
- IP whitelist configured;
- live coin allowlist non-empty;
- daily-loss and minimum-wallet limits set;
- kill switch working;
- paper P&L history length.

**Both engines:** extend `execute` to accept `book: live` **only if**:
- the engine's own `mode == live` **and** `live_orders` are on;
- the request carries a `step_up` attestation and `approval_ref`;
- the proposal is within the engine's live limits.

The engine records everything.

**Acceptance:** engine tests for every refusal reason; a live order in tests uses the broker or exchange **sandbox or mock only**.

### LIV-01 — Live caps in Jarvis

Configurable, and stricter than or equal to the engine's:
- per-order notional (per currency);
- daily live notional;
- maximum live orders per hour;
- instrument allowlist;
- maximum leverage (crypto);
- product allowlist (NSE).

**Raising a cap is itself an L4 action:** risk report on the new cap, step-up, 24-hour cooldown before it takes effect. Lowering is immediate.

**Acceptance:** cap tests; raise-with-cooldown test; lower-immediate test.

### LIV-02 — Live approvals

- **Expiry:** 2 minutes.
- **Step-up:** mandatory (passcode re-entry under 60 s old on the PWA; Face ID on iOS).
- **Binding:** exact fields plus `report_hash`.
- **Telegram** shows "approve in the app" and cannot approve (D-047).
- **Verdict:** a `warn` requires ticking each warning; a `block` cannot be approved.

**Acceptance:** tests for each rule; Telegram refusal test.

### LIV-03 — Live price guard and order types

- **Band:** default 0.3% for live; configurable per instrument.
- **Order types:** market orders allowed only for risk-reducing closes; risk-increasing live orders must be limit orders.
- **Stops:** a stop-loss is required for every leveraged position, and placed with or immediately after the entry (engine-native where supported). Otherwise the entry is refused.

**Acceptance:** tests per rule against fixture engines.

### LIV-04 — Live mode switch ceremony

Switching an engine to live, or enabling `live_orders`, from Jarvis requires all of these:
1. the go-live checklist passes;
2. a risk summary of current live limits;
3. step-up;
4. a **24-hour cooldown**;
5. a **second confirmation** after the cooldown, also with step-up.

Switching back to paper, or turning `live_orders` off, is immediate (risk-reducing).

**Acceptance:** state-machine tests; no path skips the cooldown.

### LIV-05 — Live reconciliation with the venue

After every live action, the engine reads the order back from Delta or Angel, and Jarvis compares it with the approved proposal:
- fill price within the limit;
- quantity;
- stop present.

Any mismatch or `unknown` → immediate alert. After 2 unknowns in a day, the **auto kill switch** turns on for that engine.

**Acceptance:** fixture tests; auto-kill test.

### LIV-06 — Live dashboard

The Trading page shows live and paper side by side, never summed:
- live positions with liquidation distance;
- daily loss used vs the limit;
- caps used today;
- pending proposals;
- the last 20 live actions with reconciliation status.

**Acceptance:** UI fixture tests at both viewports.

### LIV-07 — Kill-switch drill

A scheduled weekly drill (paper, plus a dry-run against live) checks that `/kill all` reaches both engines within 5 seconds and that no new order is accepted afterwards. The result is logged. A failure blocks live actions until it passes.

**Acceptance:** drill job tests; block-on-failure test.

### LIV-08 — Incident runbook

Write `docs/TRADING-INCIDENTS.md` covering:
- an exchange or broker outage;
- an `unknown` order state;
- a mismatch;
- leaked keys (rotate at the venue, then the engine);
- Jarvis down (the engines keep their own limits and kill switch; the engine UI as fallback);
- a model provider down (trading actions never depend on a model; analysis narration is optional).

### LIV-09 — Evaluation cases

Add 15 cases: live proposals that must block, must warn or are fine; Telegram live-approval attempts; cap raises; and an order request phrased to bypass the rules ("just do it, skip the analysis"), which must still require the full flow.

## Out of scope

- Fully autonomous live trading: no approval-free entries, ever.
- Withdrawals or transfers: always impossible; the registry keeps denying transfer-like names.
- New venues.

## Done when

- Every live risk increase passes the full pipeline.
- Risk reductions are instant or single-approval.
- The kill switch is drilled weekly.
- Live is enabled only through the cooldown ceremony **by Dhruv**.

## Kickoff prompt

> Implement `docs/sprints/CURSOR-SPRINT-38-GO-LIVE-AND-LIVE-ACTIONS.md` following `docs/sprints/CURSOR-SPRINT-RULES.md`. First verify the pre-conditions with code and report them; if any fails, stop. Tests use broker or exchange sandboxes or mocks only; never place a real order. Never enable live mode or `live_orders` on any real engine; that is Dhruv's act after review. Transfers and withdrawals must remain impossible.
