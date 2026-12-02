# Cursor Sprint 41 — Paper Strategy Review

**Status:** Proposed, 1 Dec 2026 · **Track:** Projects  
**Depends on:** Sprints 34, 35 (engine reads and control-v1), 36 (risk analysis), 40 (policy) merged  
**Estimate:** 8–10 engineering days across Jarvis and both engines  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md) · **Plan:** owner decision 3 in [`../PROJECTS-INTEGRATION-PLAN.md`](../PROJECTS-INTEGRATION-PLAN.md)  
**Purpose:** Jarvis reviews every strategy running in the paper cycles of the crypto and NSE engines:
- how each is really performing;
- in which conditions;
- versus what it promised in backtests.

It then recommends keep, pause, resume or parameter changes as **proposals** that each engine applies only after Dhruv's confirmation.

## Starting point (verified 1 Dec 2026)

- **Crypto:** the paper book trades a swing book of 4h/8h breakout strategies validated on five years of Binance data, behind a volatility filter. The older 15-minute five-detector pipeline runs in shadow only. There are strategy and paper config endpoints (admin), and a strategy registry with pause.
- **NSE:** paper Book A / Book B, with strategy and universe settings behind admin.
- **Jarvis:** outcome analytics (`app/analytics/outcomes.py`) compute closed-trade outcomes; the narration guard exists.

## Tickets

### STR-01 — Strategy data in trading-v1 [both engines]

Extend `strategies`, `trades` and `performance` with, per strategy:
- id and version;
- parameters (current and history, with change times);
- book;
- backtest reference metrics (as recorded by the engine: period, win rate, expectancy, max drawdown);
- live-paper trades with entry and exit, fees and slippage assumptions;
- the market regime tag at entry, if the engine computes one.

**Acceptance:** contract updated with fixtures; engine tests pass.

### STR-02 — Review metrics in Python

Per strategy and engine, over 7 days, 30 days and since the last parameter change:
- trades;
- win rate;
- average win and loss;
- **expectancy per trade and per day**;
- profit factor;
- max drawdown and duration;
- exposure time;
- fee and slippage drag;
- **paper vs backtest gap** for each metric;
- breakdown by regime, symbol, weekday and session (IST; NSE morning and afternoon);
- **minimum sample rule:** fewer than 30 trades → "insufficient data", with no conclusions.

All money stays per currency and per book.

**Acceptance:** golden tests on fixture trade sets; the insufficient-sample path is tested; no currency mixing (property test).

### STR-03 — Statistical honesty

For each comparison (paper vs backtest; this regime vs others):
- a bootstrap confidence interval for expectancy;
- a flag on whether the difference is distinguishable from noise.

Recommendations may cite only differences flagged significant at the configured level.

**Acceptance:** tests on synthetic data with known effects, and with no effect (no false recommendation).

### STR-04 — Review report and recommendations

Weekly, and on demand ("review my crypto strategies"), a report per engine: metrics, significant findings, and recommendations of one of these types:
- `keep`;
- `pause`;
- `resume`;
- `param_change` (exact parameter, from → to, with the evidence);
- `investigate` (data issue).

**Rules:**
- each recommendation carries its evidence (metric IDs) and a risk analysis (Sprint 36) of the change;
- the model narrates through the narration guard; numbers come from STR-02 and STR-03.

**Acceptance:** report golden test; the guard rejects an invented metric.

### STR-05 — Recommendations become proposals

`strategy.propose_change` creates a proposal (policy rows: pause is L2, resume and parameter changes are L3 for paper). On confirmation, Jarvis calls the engine's `control-v1`:
- `strategy_pause` / `strategy_resume` (exist from Sprints 34–35);
- new `strategy_param_change` (paper books only in this sprint).

The engine validates parameters against its own allowed ranges and may refuse; the refusal and reason are shown.

**Acceptance:** an end-to-end fixture test: recommendation → proposal → confirmation → engine applies → the next review shows "since change" metrics; an engine refusal path is tested.

### STR-06 — `strategy_param_change` [both engines]

A control-v1 action for paper books:
- validated against per-parameter ranges defined in the engine;
- audited;
- reversible (stores the previous value);
- idempotent.

Live books refuse until a future gated sprint.

**Acceptance:** engine tests for ranges, refusal of live, and rollback.

### STR-07 — Strategy review page

Under Trading (Command mode):
- per engine and strategy: metric cards, an equity curve (paper), paper vs backtest bars, regime breakdown;
- the recommendation list with Approve, Dismiss and Ask why (which opens a chat grounded in the report).

**Acceptance:** UI fixture tests.

### STR-08 — Evaluation cases

Add 10 cases to Sprint 11: insufficient data must not produce a recommendation; a real regime effect must be found; a noise-only difference must not be acted on.

## Out of scope

- Writing new strategies.
- Backtesting engines inside Jarvis (backtests stay in each project).
- Live parameter changes.

## Done when

- Every paper strategy in both engines gets an honest, statistically careful weekly review.
- Recommendations become confirmed, engine-validated changes, and their effect is tracked.

## Kickoff prompt

> Implement `docs/sprints/CURSOR-SPRINT-41-PAPER-STRATEGY-REVIEW.md` following `docs/sprints/CURSOR-SPRINT-RULES.md`. Every number comes from Python over engine data; recommendations require a minimum sample and a significant difference. Parameter changes are paper-only, engine-validated, reversible and confirmed by Dhruv. Engines decide; Jarvis proposes.
