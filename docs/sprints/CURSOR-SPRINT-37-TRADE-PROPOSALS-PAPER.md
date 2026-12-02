# Cursor Sprint 37 — Trade Proposals, Approvals and Paper Execution

**Status:** Proposed, 1 Dec 2026 · **Track:** Projects  
**Depends on:** Sprint 36 merged  
**Estimate:** 8–11 engineering days across Jarvis and both engines  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md) · **Plan:** [`../PROJECTS-INTEGRATION-PLAN.md`](../PROJECTS-INTEGRATION-PLAN.md) (D-045 to D-047)  
**Purpose:** The full action pipeline, **paper books only**:

proposal → risk report → approval (with step-up where required) → engine executes → reconciliation → audit.

Live is impossible in this sprint by construction; Sprint 38 opens it behind a gate.

## Design (from D-045)

- **Agents never execute.** An agent may call `trade.propose` (WRITE, SAFE): it creates a `pending` proposal and nothing else.
- **No agent can call the executor.** The executor is a server-side service that runs only on an owner approval event for that exact proposal. It is not registered as a tool, and a test asserts that no agent definition or tool name reaches it.
- **Engines re-check everything.** An engine rejection is a normal outcome.

## Tickets

### TPX-01 — Proposals store

**Table** `trade_proposals`:
- `id`, `proposal_json`, `report_json`, `report_hash`;
- `verdict`, `origin`;
- `status` (`pending, approved, executing, filled, partially_filled, rejected, expired, cancelled, unknown`);
- `approval_id`, `engine_order_ids[]`;
- timestamps.

Append-only event log `trade_proposal_events`. Must pass on both databases.

**Acceptance:** state-machine tests: illegal transitions refused.

### TPX-02 — `trade.propose`

1. **Tool.** For agents and chat. It builds the proposal, runs `trade.analyze`, and stores both.
2. **Verdicts.** `block` proposals are stored but cannot be approved. The reply links the proposal card.
3. **Limits.** At most 5 pending proposals; older ones expire.

**Acceptance:** scripted chat "buy 10 shares of X in paper" → proposal plus report; nothing executes.

### TPX-03 — Approval binding and step-up

1. **Binding.** The approval binds `{proposal_id, report_hash, engine, book, instrument, side, quantity, order_type, price fields}`.
2. **Expiry.** 5 minutes for paper.
3. **Step-up.**
   - Paper requires a normal session.
   - The API supports `step_up: {method, at}`, enforced for books configured to require it.
   - Sprint 38 makes it mandatory for live.
   - The PWA uses passcode re-entry; iOS uses Face ID (existing).
4. **Telegram** may approve paper (D-047 allows non-live).

**Acceptance:**
- A changed quantity voids the approval.
- An expired approval is refused.
- A re-used approval is refused.

### TPX-04 — Engine execution route [both engine repositories]

Add `control-v1` `POST /integration/v1/control/execute`:
- for `book: paper` **only** in this sprint (a live request returns `refused: live_not_enabled_for_control`);
- the body is the approved proposal plus `approval_ref` and `Idempotency-Key`;
- the engine re-runs its own risk checks, then places the order through its existing paper path;
- the engine records it in `control_audit`.

**Acceptance:** engine tests (paper order placed; live refused; idempotent repeat). The Sprint 34–35 route-listing test is updated to allow exactly this route with the paper-only guard.

### TPX-05 — Executor and price-band guard

On approval:
1. re-fetch the instrument price;
2. if it moved more than the band (default 0.5%, per engine) since the report, set status `expired` with the reason "price moved", and notify;
3. otherwise call `execute`;
4. record the engine response.

Each step is retried only when it is idempotent.

**Acceptance:** fixture tests for the band breach, engine reject, engine timeout (→ `unknown` plus alert) and success.

### TPX-06 — Reconciliation

After execution, poll the engine's order and position (up to 60 s; backoff) until a terminal state. Mismatches (quantity, price outside the limit) alert. A daily reconciliation job compares Jarvis-executed proposals with the engine's `control_audit`.

**Acceptance:** fill, partial fill, reject, timeout → `unknown` alert; the daily job finds an injected mismatch.

### TPX-07 — Trading Activity view and chat

- **UI.** A timeline of proposals with report, approval (who, when, method), engine result and reconciliation, filterable by engine, book and status.
- **Chat.** "What did I trade today?" answers from this store.

**Acceptance:** UI and chat fixture tests.

### TPX-08 — Agent proposals

The trading analysts (D-037) gain `trade.propose` and `trade.analyze` only. They still cannot execute or call control routes. The risk analyst is asked to include a risk summary in its proposal reason.

**Acceptance:** a permission test shows analysts cannot reach control or execute; a proposal from an analyst appears with `origin: agent:risk_analyst`.

### TPX-09 — Four-week paper track record

A report job summarises Jarvis-originated paper trades: count, verdict distribution, rejections by engine, reconciliation issues, P&L by book and currency. **Sprint 38's gate requires 4 weeks of this with zero `unknown` outcomes.**

## Out of scope

- Live books.
- Changing engine limits.
- Autonomous trading: there is no execution without an approval.

## Done when

- Dhruv (or an analyst's proposal he approves) can place paper trades on both engines from any client, with a risk report, binding approval, price guard, reconciliation and full audit.
- No agent can execute.

## Kickoff prompt

> Implement `docs/sprints/CURSOR-SPRINT-37-TRADE-PROPOSALS-PAPER.md` following `docs/sprints/CURSOR-SPRINT-RULES.md` and D-045 to D-047. The executor is not a tool and is unreachable from agents; prove it with a test. Paper only: the engine `execute` route refuses live, and Jarvis has no code path that sends `book: live`. Engines re-validate everything.
