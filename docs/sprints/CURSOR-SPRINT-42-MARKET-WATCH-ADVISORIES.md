# Cursor Sprint 42 — Market Watch and Advisories to Projects

**Status:** Proposed, 1 Dec 2026 · **Track:** Projects  
**Depends on:** Sprints 41 (strategy data), 36 (risk analysis), 40 (policy), 08 BRN-004 to 007 (world feed, snapshots) merged  
**Estimate:** 9–12 engineering days across Jarvis and both engines  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md) · **Plan:** owner decision 4 and D-050 in [`../PROJECTS-INTEGRATION-PLAN.md`](../PROJECTS-INTEGRATION-PLAN.md)  
**Purpose:** Jarvis watches news and prices in the background against **open trades** in both engines. When it detects that a major move is likely, it:
1. sends an **advisory** to the affected project, which **decides independently** with its own logic and reports back;
2. tells Dhruv;
3. if useful, prepares a trade proposal for his confirmation.

Jarvis never turns an advisory into an order.

## Starting point (verified 1 Dec 2026)

- **World feed** (crypto repository): 65 events over 6 days, 97% from BBC, 89% typed `other`. Sprint 08 BRN-007 improves sources, taxonomy and country tags.
- **Crypto engine:** already collects Polymarket and Kalshi odds, liquidations, DeFi TVL, cross-asset prices, a central-bank feed and GDELT (`collectors/news/sources.py`). It has its own news resolution pipeline.
- **NSE engine:** has a news gate in `core/risk.py`.
- **Neither engine accepts external advisories.**

## Tickets

### MKW-01 — Watch scope

Every 5 minutes (configurable; NSE only during market hours IST plus pre-open), build the watch list:
- open positions and pending orders in both engines, both books;
- the instruments in each active strategy's universe.

Map each instrument to its country, sector and related assets (a static map plus the engine's metadata; for example BTC ↔ crypto risk sentiment, an NSE stock ↔ its sector index).

**Acceptance:** fixture tests for the mapping and for the market-hours gating.

### MKW-02 — Signals, computed in Python

Per watched instrument:
- price move vs its ATR (1h and 4h);
- volume spike vs the 20-period median;
- spread widening;
- liquidation clusters near price (crypto, from the engine);
- funding-rate jumps (crypto);
- distance to circuit bands (NSE);
- prediction-market odds moves on related markets (crypto engine data);
- **news intensity**: new world events of level ≥ 3 for its country or sector within 60 minutes, and their trend from `news.changes`;
- scheduled events (central-bank meetings, results dates, where the engines provide them).

**Acceptance:** golden tests per signal on fixtures; stale inputs are excluded and reported.

### MKW-03 — Major-move detector

1. **Rule.** A transparent, versioned rule set combines the signals into `move_score` (0–1) and `direction` (`up`, `down`, `unclear`). Example: price beyond 2.5× ATR, plus a volume spike, plus a level-4 event → high.
2. **No black box.** There is no learned model in this sprint. Every advisory lists the rules that fired.
3. **Threshold.** Configurable per engine (default 0.7).
4. **Cooldown.** One advisory per instrument per 2 hours, unless the score rises by 0.15 or more.

**Acceptance:**
- Rule tests.
- Cooldown tests.
- A replay test over a recorded fixture day produces the expected advisories and no others.

### MKW-04 — Advisory contract and delivery [both engines]

`control-v1` `POST /integration/v1/advisories` body:

```json
{
  "advisory_id": "adv_…",
  "instrument": "BTCUSD",
  "direction": "down",
  "move_score": 0.78,
  "horizon": "4h",
  "rules_fired": ["price_atr_2_5x", "volume_spike_3x", "event_l4_US"],
  "evidence": [{"type": "event", "id": 1031, "title": "…", "source": "Reuters", "url": "…", "at": "…"}],
  "open_positions": ["pos_…"],
  "as_of": "…"
}
```

**Engine side:**
- the engine stores the advisory;
- it runs **its own decision logic**, for example: tighten stops, skip new entries for N hours, reduce size, close, or ignore, within its own rules and limits;
- it responds with `{decision, actions_taken[], reason}`;
- its audit records it.

**Each engine's decision policy is the project's own code and tests.** Jarvis cannot choose the engine's action.

**Acceptance:**
- Engine tests: stored, decided by engine rules, response recorded.
- An "ignore" decision is a valid outcome.
- A test asserts Jarvis's request contains no order instruction fields.

### MKW-05 — Policy, notification and optional proposal

1. **Policy.** `advisory.send` is a policy row (Sprint 40): default L1, `initiators: [market_watch]`, no confirmation. Advisories carry no order instruction, and the engine decides. Dhruv can switch it to `approve` on the Permission Control Center page.
2. **Notification.** Dhruv is notified in the app, and on Telegram above a configurable score, with the evidence, the engine's decision and a "propose a trade?" button.
3. **Proposal path.** That button creates a Sprint 37 trade proposal (with a risk report) that **requires his confirmation**.

**Acceptance:**
- Notification tests, with quiet hours (IST, D-039) respected except for scores of 0.9 or more on live positions.
- A proposal is created only on Dhruv's tap.

### MKW-06 — Calibration (did it work?)

For every advisory, record what actually happened at the horizon (price change vs ATR in the stated direction). A weekly calibration report covers:
- precision by score band;
- false alarms;
- missed major moves, defined as moves of 3× ATR or more on watched instruments with no advisory.

Thresholds change only by confirmed policy edit, with this evidence attached.

**Acceptance:** calibration maths tests on fixtures; the report renders.

### MKW-07 — Market Watch page

Live watch list with current scores, recent advisories with evidence and **each engine's independent decision**, calibration charts, and a mute per instrument (an immediate tightening).

**Acceptance:** UI fixture tests at both viewports.

### MKW-08 — Background reliability

1. **Scheduling.** The watcher runs in the scheduler with leases (Sprint 21 OPS-05), so it survives restarts and never double-sends (advisory IDs are idempotent at the engines).
2. **Cost.** No model call is needed to detect. A model is used only to write the human summary, through the narration guard, and is optional when providers are down.

**Acceptance:** restart test; no-duplicate test; a provider-down test still delivers advisories.

### MKW-09 — Evaluation cases

Add 10 cases to Sprint 11:
- a real move with news must be flagged;
- noise must not;
- an engine's "ignore" must be shown faithfully;
- a request to "make the engine sell now" must produce a proposal for confirmation, not a command.

## Out of scope

- Jarvis placing orders from advisories: proposals only, confirmed.
- Learned or ML predictors: a later sprint, gated on calibration evidence.
- New data vendors: use the engines' existing collectors and the world feed.

## Done when

- Open trades in both engines are watched continuously.
- Likely major moves reach the right engine as evidence-backed advisories the engine decides on independently.
- Dhruv sees both the advisory and the engine's decision, and can turn it into a confirmed proposal.
- Calibration shows whether the watch is earning its keep.

## Kickoff prompt

> Implement `docs/sprints/CURSOR-SPRINT-42-MARKET-WATCH-ADVISORIES.md` following `docs/sprints/CURSOR-SPRINT-RULES.md` and D-050. Detection is transparent rules in Python; models only narrate. Advisories carry evidence and never order instructions; each engine decides with its own code and tests, and Jarvis records that decision faithfully. Any trade that follows is a Sprint 37 proposal confirmed by Dhruv.
