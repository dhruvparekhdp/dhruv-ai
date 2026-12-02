# Operating every project from Dhruv-AI

**Status:** Proposed, 1 Dec 2026. Owner direction: *"operate all projects from inside dhruv-ai, up to live trade changes, with detailed risk analysis and permission handling before action."*  
**Sprints:** 33–39 in [`sprints/README.md`](sprints/README.md) (track "Projects")  
**Related:** [`MASTER-PLAN.md`](MASTER-PLAN.md), [`CI-CD-EC2.md`](CI-CD-EC2.md), [`HOME-SERVER-STATUS.md`](HOME-SERVER-STATUS.md)

## The projects today (verified 1 Dec 2026)

| Project | Where | Stack and port | Trading | Risk controls in code | Jarvis link today |
|---|---|---|---|---|---|
| **Crypto engine** (`~/personal/Tennis-bet/crypto-signal-engine`) | EC2 (same instance as Jarvis), systemd `crypto-engine`, SSH auto-deploy | aiohttp, **:8080 public** | Paper, shadow, and **live on Delta Exchange India**, gated by `delta_india_mode=live` **and** `delta_india_live_orders` | Kill switch, daily loss %, minimum wallet, live coin allowlist, max intraday positions, drawdown alarms | Read adapters expect trading-v1; **engine has none** (404) |
| **NSE engine** (`~/personal/nse`) | EC2, systemd `nse-engine`, SSH auto-deploy (`docs/DEPLOY_PROPOSAL.md`: server may not be a git checkout) | aiohttp, **:8090 on 127.0.0.1** | Paper by default; **live via Angel One SmartAPI**, gated by `mode=live` **and** `live_orders` | `core/risk.py`: kill switch, 2% daily loss, max open positions, sector cap, spread, circuit and news gates. `/api/golive` and `/api/guard` exist | Same: no trading-v1 |
| **DocAI / OCR** (`~/personal/ocr`) | **Not deployed** | FastAPI; API plus worker or `EMBEDDED_WORKER=true`; RapidOCR on CPU (~1 s/page, ~10 s cold start); no Dockerfile | — | Tenant `X-API-Key` | Adapter mismatch; Sprint 17 |
| **Jarvis** (this repo) | EC2 behind nginx `/jarvis/`; tailnet `jarvis-ec2` | FastAPI | Read-only by design (D-036, D-037) | Approvals, budgets, permission matrix | — |

**Exposure found on 1 Dec.** These return HTTP 200 to anyone on the internet:
- `http://52.62.37.4:8080/api/paper`;
- `/api/status`;
- `/api/crypto/signals`;
- `/api/app-settings`.

The live wallet (`/api/delta/live`) correctly returns 401. Sprint 33 fixes this first.

## Target: one control plane, engines stay authoritative

```mermaid
flowchart LR
  D[Dhruv: web, iPhone, watch, Telegram] --> J[Jarvis]
  J -->|read: trading-v1| C[Crypto engine :8080]
  J -->|read: trading-v1| N[NSE engine :8090]
  J -->|control-v1: typed, audited, idempotent| C
  J -->|control-v1| N
  J -->|ops via EC2 ops node: status, logs, restart| H[(EC2 host services)]
  J -->|tailnet| O[DocAI on the Lenovo]
  C -->|orders| X[Delta Exchange India]
  N -->|orders| A[Angel One]
```

**Rules:**

1. **Engines own trading.** Every limit is enforced inside the engine. Jarvis can never exceed or bypass an engine limit; it can only ask. An engine rejecting a request is a normal, reported outcome.
2. **Jarvis talks to engines only through two versioned, authenticated APIs:**
   - `trading-v1`: GET only, already specified;
   - `control-v1`: new, typed actions only. Never shell, never raw SQL, never free-form settings.
3. **Same-host calls stay local.** Crypto and NSE are on Jarvis's EC2 instance, so Jarvis calls `127.0.0.1:8080` and `127.0.0.1:8090`, allowlisted in the network guard (Sprint 20). Ports are never opened publicly for this.
4. **Agents cannot place orders** (D-037 kept). They can only create **trade proposals**. An order is executed by a server-side executor **only when Dhruv approves that exact proposal**, and no agent tool can call that executor.
5. **Friction follows risk direction:**
   - actions that *reduce* risk are fast;
   - actions that *increase* it need a risk report, approval and step-up authentication;
   - going live needs a gate and a cooldown.

## Control levels

| Level | What | Examples | Who can trigger | Permission |
|---|---|---|---|---|
| **L0 Observe** | Read everything | Health, logs, positions, signals, P&L, settings (secrets redacted) | Chat, agents | READ, no approval (trading reads: D-044) |
| **L1 Operate software** | Run the services | Deploy status, restart a service, view logs, re-run a collector | Dhruv; agents propose | Restart is approval-gated and refused while orders are in flight |
| **L2 Reduce risk** | Make things safer | **Kill switch on**, pause a strategy, close a position, cancel an open order, lower a limit | Dhruv (one tap); agents propose | Kill switch: **no approval, instant**. Others: single approval, 5-minute expiry |
| **L3 Paper actions** | Practise | Open, modify or close **paper** trades; change paper config; raise paper limits | Dhruv; agents propose | Approval with risk report |
| **L4 Increase live risk** | Real money | Open or increase a **live** position; raise a live limit; enable a strategy for live; switch an engine to live | **Dhruv only**, from a proposal | Risk report, **step-up auth** (fresh passcode or Face ID), 2-minute expiry, price-band guard, daily caps. Live switch: go-live gate plus 24 h cooldown plus second confirmation |

## Pre-trade risk analysis (every L3 and L4 proposal)

Python computes it from engine data, never the model. It is stored with the proposal, and its hash is part of the approval.

| Check | Crypto (Delta India futures) | NSE (Angel One equities) |
|---|---|---|
| Size vs per-trade cap and risk-per-trade % | ✓ | ✓ |
| Account exposure after the trade, by asset and currency | ✓ (USDT/INR kept separate) | ✓ (INR) |
| Daily loss used vs the daily limit | ✓ | ✓ |
| Leverage, margin used, **distance to liquidation** | ✓ | — |
| Funding rate, next funding time | ✓ | — |
| Product type, circuit limits, lot or tick size | — | ✓ |
| Spread and liquidity (order-book depth vs size) | ✓ | ✓ |
| Volatility: ATR-based stop distance; worst-case loss at stop and at 2× stop | ✓ | ✓ |
| Concentration and sector cap | ✓ | ✓ |
| Open world events touching the asset, its country or its sector (world feed, level ≥ 3) | ✓ | ✓ |
| Engine's own pre-check (dry-run endpoint) result | ✓ | ✓ |
| Data freshness: every input with `as_of`; anything stale blocks L4 | ✓ | ✓ |

**Verdict:** `ok`, `warn` (approvable, with the reasons shown) or `block` (not approvable). The model may only *narrate* the report through the existing narration guard (`app/analytics/narration.py`).

## Approval and execution rules

- An **approval binds to the proposal**: instrument, side, quantity, order type, limit price or band, the risk-report hash and the engine. Any change voids it. Single use. Expiry: 2 minutes (L4), 5 minutes (L2 and L3).
- **Step-up for L4:** the approval request must carry a fresh re-authentication, at most 60 seconds old. On the PWA, that is the passcode. On iOS, Face ID, which already exists. **Telegram cannot approve L4**; it can approve L2 and show L4 as "open the app to approve".
- **Price-band guard:** if the market moved more than the configured band (default 0.5%) since the report, execution stops and asks again.
- **Caps in Jarvis *and* in the engine:** per-order notional, daily live notional, orders per hour, and an instrument allowlist. Jarvis's caps are equal to or tighter than the engine's.
- **Reconciliation:** after execution, Jarvis reads the order and position back from the engine, which reads the exchange or broker. The proposal ends `filled`, `partially_filled`, `rejected` or `unknown`. `unknown` alerts at once.
- **Audit:** proposal, report, approval (who, when, step-up method), request, engine response and reconciliation are stored in Jarvis and in the engine. They are append-only and shown in a Trading Activity view.
- **Kill switch everywhere:** web, iPhone, watch, Telegram `/kill crypto|nse|all`. No approval needed, and it works even if the model providers are down.

## Owner decisions, 1 Dec 2026 (05:49 IST)

1. **All types of access, each with permission and confirmation.** Jarvis may reach every capability across its own tools and the projects, including placing trades. **Nothing consequential happens without the permission rule for that action and Dhruv's confirmation.** Policy lives in one place and is visible and editable on the Permission Control Center page (Sprint 40).
2. **Jarvis can place trades** (paper, then live through Sprint 38's gate), always as a proposal Dhruv confirms.
3. **Jarvis reviews the strategies in the paper cycles** of both engines and recommends changes. Changes are proposals the engine accepts only after confirmation (Sprint 41).
4. **Background market watch.** Jarvis continuously analyses news and price data against open trades. When it detects a likely major move first, it sends an **advisory** to the affected project. **Each project decides independently** with its own rules whether to act, and reports its decision back (Sprint 42).

**Money movement** (withdrawals, transfers, API-key changes) falls under decision 1, so it is *possible* but **disabled by default**. Enabling it is an explicit Permission Control Center action with step-up, a 24-hour cooldown, a second confirmation and a destination allowlist. Recommendation: leave it off.

## Decisions to record (Sprint 33 records them in `docs/DECISIONS.md` before code)

- **D-049 · Full access, always gated.** Every capability exists behind a policy row (level, approval, step-up, cooldown, channels allowed). No capability bypasses the policy table; tightening is immediate, loosening is itself an L4 change with a cooldown. Supersedes the "impossible by design" wording of D-037 for owner-approved actions; **agent-initiated execution without confirmation stays impossible.**
- **D-050 · Advisories, not commands.** Jarvis's market-watch output reaches engines only as advisories through `control-v1` `POST /advisories`. The engine's own logic decides; Jarvis never turns an advisory into an order. A proposal to Dhruv is a separate, confirmed path.


- **D-045 · Jarvis may request trading actions; engines decide.** This supersedes D-036's "not an order API" for a new `control-v1` contract only; `trading-v1` stays read-only. D-037 is kept: no agent tool can place or change an order; agents create proposals; a server-side executor acts only on an owner-approved proposal. The registry's order-like denial stays for every agent-facing tool.
- **D-046 · Friction by risk direction.** The kill switch is instant and unapproved; risk-reducing actions need a single approval; risk-increasing actions need a risk report, approval and step-up; live enablement needs a gate, a cooldown and a second confirmation.
- **D-047 · Telegram cannot approve live risk increases.**
- **D-048 · Same-host engine calls use loopback with an owner allowlist; no public port carries control traffic.**

## Sprint sequence (Projects track)

| Sprint | Delivers | Runs after |
|---|---|---|
| [33 Project control plane](sprints/CURSOR-SPRINT-33-PROJECT-CONTROL-PLANE.md) | Lock down public exposure, a project registry, ops node on EC2, health, logs and deploys of all projects in Jarvis | 08 SKL-001, 20, 21 |
| [34 Crypto engine integration](sprints/CURSOR-SPRINT-34-CRYPTO-ENGINE-INTEGRATION.md) | trading-v1 + control-v1 in the crypto engine; L0–L2 in Jarvis | 33 |
| [35 NSE engine integration](sprints/CURSOR-SPRINT-35-NSE-ENGINE-INTEGRATION.md) | Deployment fixed; trading-v1 + control-v1; L0–L2 in Jarvis | 33 |
| [36 Pre-trade risk analysis](sprints/CURSOR-SPRINT-36-PRE-TRADE-RISK-ANALYSIS.md) | Deterministic risk reports, verdicts, narration | 34, 35, 26 |
| [37 Trade proposals and paper execution](sprints/CURSOR-SPRINT-37-TRADE-PROPOSALS-PAPER.md) | Proposals, approvals, step-up, executor, reconciliation, audit (paper only) | 36 |
| [38 Go-live gate and live actions](sprints/CURSOR-SPRINT-38-GO-LIVE-AND-LIVE-ACTIONS.md) | Go-live checklist, live switch with cooldown, live orders with all guards | 37 plus 4 weeks of clean paper use |
| [39 DocAI deployment](sprints/CURSOR-SPRINT-39-DOCAI-DEPLOYMENT.md) | DocAI running on the Lenovo, tailnet-only, managed from Jarvis | 23, 33 |
| [40 Permission Control Center](sprints/CURSOR-SPRINT-40-PERMISSION-CONTROL-CENTER.md) | One policy table for every action, and a detailed page to see, simulate, tighten or loosen it, with the full audit | 33, 22 |
| [41 Paper strategy review](sprints/CURSOR-SPRINT-41-PAPER-STRATEGY-REVIEW.md) | Evidence-based review of every paper strategy in both engines; change proposals the engines accept on confirmation | 34, 35, 36 |
| [42 Market watch and advisories](sprints/CURSOR-SPRINT-42-MARKET-WATCH-ADVISORIES.md) | Background news and price analysis against open trades; advisories to projects that decide independently | 41, 08 world feed |
| [43 Research jobs and combined reports](sprints/CURSOR-SPRINT-43-RESEARCH-JOBS-AND-COMBINED-REPORTS.md) | Each engine's backtests, replays, trials and test suites run on the Lenovo, one after another, with one reproducible combined report | 23, 33, 40 |
| [44 Full project coverage](sprints/CURSOR-SPRINT-44-FULL-PROJECT-COVERAGE.md) | Every engine capability inventoried and integrated under policy; CI fails on anything uncovered | 34, 35, 40, 43 |
