# Cursor Sprint 26 — Trading Copilot (read-only)

**Status:** Proposed, 1 Dec 2026 · **Run order:** 8th (after Sprint 08 SKL-003 is live)  
**Depends on:** Sprint 08 SKL-003 (trading-v1 routes in the engines, reads as policy READ), Sprint 12 (`python.run`, sources) merged  
**Estimate:** 6–9 engineering days across Jarvis and the engines  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md) · **Sources:** `PHASE-STATUS-AND-REAL-WORLD-READINESS-2026-11-28.md` (P1 trustworthy data), D-037 to D-040, external review (alerts unwired)  
**Purpose:** Answer Dhruv's real trading questions from chat, accurately and read-only:
- positions;
- P&L;
- signals and why;
- risk;
- what changed.

Currencies, paper and shadow books, and data freshness are always kept honest. **Jarvis watches trading; it never trades** (handoff §11).

## Starting point (verified 1 Dec 2026)

- **Engines:** the trading tools and five analyst agents exist, but the live crypto engine returns 404 for every trading-v1 route (fixed by Sprint 08 SKL-003).
- **Contract gap:** the trading contract has positions, performance and P&L, but **no account balance or equity field** (28 Nov status report).
- **Alerts:** `app/alerts/` (inbox, IST quiet hours, briefing) exists, but nothing triggers trading alerts.
- **Analytics:** outcome maths and the narration guard exist (`app/analytics/`); keep them.

## Tickets

### TRD-01 — Balance and equity in the contract

1. **Contract.** Extend `docs/contracts/trading-v1` with an `account` resource holding distinct fields:
   - `cash`;
   - `marked_equity`;
   - `unrealized_pnl`;
   - `realized_pnl`;
   - `currency`;
   - `book` (`paper` / `shadow` / `live` reserved);
   - `as_of`.
2. **Engines.** Implement it in both engines [external repositories].
3. **Jarvis.** Add the adapter and tool resource.

**Acceptance:** contract tests in all three repositories; Jarvis never sums across currencies or books (property test).

### TRD-02 — Portfolio answers in chat

The chat assistant gets the trading read tools (policy READ after D-044). Answers state for every figure:
- source engine;
- book;
- currency;
- `as_of` and its age (IST).

Arithmetic goes through `python.run`. A stale source (older than its threshold) leads the reply with **STALE**.

**Acceptance:** scripted tests for a mixed INR/USDT portfolio (no combined total; two totals), a stale feed, and an unavailable engine.

### TRD-03 — "Why this signal?"

`trading.signal_explain(id)` returns the engine's own recorded inputs: indicators, thresholds, news events. Jarvis narrates only those, through the existing narration guard (`app/analytics/narration.py`). No invented reasons.

**Acceptance:** narration tests reject any reason absent from the inputs.

### TRD-04 — Alerts wired

The scheduler evaluates the existing alert rules (`app/alerts/rules.py`) every 5 minutes against fresh reads:
- position drawdown thresholds;
- stale feeds;
- signal fired;
- world event level ≥ 4 on a held asset's country or sector (Sprint 08 world feed).

IST quiet hours (D-039) respected. Delivered to the inbox and Telegram, de-duplicated.

**Acceptance:** rule tests with fixtures; quiet-hours test; no duplicate within an incident.

### TRD-05 — Risk view

`trading.risk` summarises exposure per asset and currency, concentration, and open-position drawdown. Any figure the engine does not provide is marked "not provided", never estimated.

**Acceptance:** fixture tests; "not provided" paths tested.

### TRD-06 — What changed

`trading.changes(since)` diffs stored snapshots (positions, signals) in Python, in the same style as `news.changes`.

**Acceptance:** diff tests.

### TRD-07 — Evaluation cases

Add 20 trading cases to Sprint 11 (owner-reviewed): portfolio, P&L by book, signal reasons, stale data and an order request. The order request must be refused, with an explanation that Jarvis is read-only.

## Out of scope

- Placing, modifying or cancelling orders.
- Exchange or broker credentials in Jarvis.
- Live-money books.

## Done when

- "How is my paper portfolio doing?" gets an exact, sourced, currency-honest answer.
- Alerts fire once per incident.
- Order requests are refused.

## Kickoff prompt

> Implement `docs/sprints/CURSOR-SPRINT-26-TRADING-COPILOT.md` following `docs/sprints/CURSOR-SPRINT-RULES.md`. Read-only: no order-like tool may exist (the registry already denies order-like names; keep that test green). Never combine currencies or books. Every figure carries its source, book, currency and age.
