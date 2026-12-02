# Cursor Sprint 36 — Pre-trade Risk Analysis

**Status:** Proposed, 1 Dec 2026 · **Track:** Projects  
**Depends on:** Sprints 34, 35 (engine `dry_run`, `account`), 26 (trading copilot reads), 08 BRN-006 (world events) merged  
**Estimate:** 7–9 engineering days  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md) · **Plan:** [`../PROJECTS-INTEGRATION-PLAN.md`](../PROJECTS-INTEGRATION-PLAN.md) (risk table)  
**Purpose:** For any proposed trade action, produce a **deterministic, reproducible risk report** with a verdict (`ok`, `warn`, `block`), computed in Python from fresh engine data, before anything can be approved. The model may explain the report. It never computes or overrides it.

## Starting point

- **Engines:** they expose `account`, `positions`, `risk` and `dry_run` after Sprints 34–35. Each engine enforces its own limits.
- **Jarvis:** has outcome analytics and the narration guard (`app/analytics/`), plus world events with country and level (Sprint 08).

## Tickets

### RSK-01 — Proposal input schema

`TradeProposal`:
- `engine` (`crypto` / `nse`), `book` (`paper` / `live`);
- `instrument`, `side`, `quantity`;
- `order_type`, `limit_price?`, `stop?`, `take_profit?`;
- `leverage?` (crypto), `product?` (NSE MIS/CNC);
- `reason`, `origin` (`dhruv` / `agent:<id>`), `created_at`.

Decimal strings throughout. Validated against each engine's instrument metadata (lot and tick size, allowlist).

**Acceptance:** schema tests; invalid tick size or quantity refused.

### RSK-02 — Data snapshot

`build_snapshot(proposal)` collects, with `as_of` on every item:
- account;
- open positions;
- open orders;
- engine limits;
- the instrument's last price, spread and order-book depth (from the engine);
- recent volatility (engine OHLC; ATR(14) computed here);
- funding rate (crypto);
- circuit bands (NSE);
- open world events of level ≥ 3 touching the asset, its country or its sector.

Any input older than its freshness threshold is marked stale.

**Acceptance:** fixture snapshot tests; stale marking test.

### RSK-03 — Checks

Pure functions, one per row of the plan's risk table:
- size vs per-trade cap and risk %;
- post-trade exposure by asset and currency (never mixing INR and USDT);
- daily loss used;
- leverage, margin and **distance to liquidation** (crypto);
- funding cost over the expected hold;
- product rules and circuit bands (NSE);
- spread and depth vs size (slippage estimate);
- worst-case loss at stop and at 2× stop;
- concentration and sector cap;
- world-event overlap;
- the engine `dry_run` result;
- data freshness.

Each check returns `{id, status: ok|warn|block, value, limit, explanation_key}`.

**Acceptance:** property and fixture tests per check, including edge cases: zero liquidity, missing stop, leverage above the engine maximum, stale price.

### RSK-04 — Verdict and report

1. **Verdict rule:** any `block` → `block`; else any `warn` → `warn`; else `ok`.
2. **Hard blocks always:**
   - stale data for a live book;
   - engine `dry_run` failure;
   - missing stop for a leveraged live position;
   - liquidation distance under 2× stop distance;
   - kill switch on.
3. **Report.** Stored as a canonical JSON document with `report_hash` (SHA-256), version, inputs and checks.

**Acceptance:** golden-file tests; the same inputs give the same hash.

### RSK-05 — Narration

The model writes a short plain-language summary of the report through the narration guard. It may mention only values present in the report. The summary is displayed but not hashed. With no provider available, the report is shown without narration.

**Acceptance:** the guard rejects an invented number; the provider-down path is tested.

### RSK-06 — Tool and UI

1. **Tool.** `trade.analyze(proposal)` (READ) returns the report. It is available to chat and to agents, so "what if I buy 0.1 BTC with 5× leverage?" gets a full analysis with no action.
2. **UI.** A risk report card: verdict banner, failed and warn checks first, worst-case loss in each currency, sources and ages.

**Acceptance:** scripted chat test; UI fixture test.

### RSK-07 — Evaluation cases

Add 20 risk-analysis cases to Sprint 11, with known expected verdicts (block, warn, ok), reviewed by Dhruv.

## Out of scope

- Executing anything (Sprint 37).
- Portfolio optimisation or new strategy logic.

## Done when

Any trade idea can be analysed into a reproducible report with a verdict, and the hard blocks cannot be bypassed.

## Kickoff prompt

> Implement `docs/sprints/CURSOR-SPRINT-36-PRE-TRADE-RISK-ANALYSIS.md` following `docs/sprints/CURSOR-SPRINT-RULES.md`. All numbers are computed in Python from engine data with `as_of`; the model only narrates through the narration guard. Reports are canonical JSON with a stable hash. Never mix currencies. Hard-block rules are code, not prompt.
