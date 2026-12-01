# Cursor Sprint 43 — Research Jobs: Backtests, Studies and Combined Reports

**Status:** Proposed, 1 Dec 2026 · **Track:** Projects  
**Depends on:** Sprints 23 (Lenovo node), 33 (project registry), 40 (policy backend) merged  
**Estimate:** 10–14 engineering days across Jarvis and both engines  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md) · **Plan:** [`../PROJECTS-INTEGRATION-PLAN.md`](../PROJECTS-INTEGRATION-PLAN.md)  
**Purpose:** Owner request (1 Dec 2026): *"dhruv-ai can run backtests and other things from those projects and give me a report, and run multiple tests one after another to give me a combined report."*

Jarvis runs each engine's **own** research tools (backtests, replays, studies, trials, test suites) as jobs:
- on the Lenovo;
- one after another;
- normalising the results;
- writing one combined, reproducible report.

It never changes an engine's settings from a result; changes go through Sprint 41 proposals.

## Starting point (verified 1 Dec 2026)

**Crypto engine** (`~/personal/Tennis-bet/crypto-signal-engine`):
- **`scripts/`:**
  - `run_backtest.py` (`--symbols --days --interval --wallet --target --leverage --rr --stop --sweep`; writes JSON to `backtest_results/`);
  - `backtest_v2.py`;
  - `backtest_multi_year_pipeline.py` (`--symbols --windows --root data/lake --phase5-samples --dry-run`; **calls Hugging Face and Groq unless `--dry-run`**);
  - `sizing_backtest.py`, `wallet_plan_backtest.py`, `delta_trial_backtest.py`, `forecast7d_backtest.py`;
  - `swing_research.py`, `edge_research.py`, `edge_report.py`, `robust_report.py` (`--out data/lab/robust_results.json`);
  - `signal_replay.py`, `live_sim.py`, `run_market_simulator.py`.
- **Lab:** `analysis/lab/runner.py` and `metrics.py`.
- **Tests:** about 207 test files.

**NSE engine** (`~/personal/nse`):
- **`lab/`:** `backtest.py` (event-driven, shared exits, risk, costs), `evaluate.py`, `event_study.py`, `portfolio.py`, `trial_metrics.py`, `ledger.py`.
- **`scripts/`:**
  - `run_strategy_tests.py` (offline, no network; `--prereg --lake`);
  - `run_prereg_trials.py` (pre-registered trials T1–T6; `--lake --db --symbols --trials`);
  - `replay_book_a.py`, `research.py`, `opening_study.py`, `paper_dry_run.py`;
  - `backfill.py`, `build_lake.py`, `download_bhav.py`.
- **Tests:** 66 test files.

**Hardware:** EC2 is small and serves the live engines, so research does **not** run there. The Lenovo has 15 GiB RAM, 375 GB free, and is on the tailnet.

## Tickets

### RJ-01 — Job catalog in each engine [both engine repositories]

Each engine adds a `jarvis-jobs.yaml` declaring the jobs Jarvis may run. Jarvis never runs anything not declared.

```yaml
- id: crypto.backtest.basic
  command: ["python", "-m", "scripts.run_backtest"]
  params:
    symbols:  { type: csv, allowed: [BTCUSDT, ETHUSDT, SOLUSDT, BNBUSDT, XRPUSDT], default: "BTCUSDT,ETHUSDT" }
    days:     { type: int, min: 1, max: 1825, default: 30 }
    leverage: { type: number, min: 1, max: 20, default: 10 }
    rr:       { type: number, min: 0.5, max: 5, default: 2.0 }
    sweep:    { type: flag, default: false }
  outputs: ["backtest_results/*.json"]
  resources: { cpu: 2, memory_mb: 3000, timeout_min: 60 }
  network: [market_data]          # none | market_data | ai_providers
  cost: none                      # none | tokens
  data: []                        # required lake datasets
- id: crypto.pipeline.multi_year
  command: ["python", "-m", "scripts.backtest_multi_year_pipeline"]
  params: { windows: {...}, dry_run: { type: flag, default: true } }
  network: [market_data, ai_providers]
  cost: tokens
- id: nse.trials.prereg
  command: ["python", "-m", "scripts.run_prereg_trials"]
  params: { trials: { type: csv, allowed: [T1,T2,T3,T4,T5,T6] }, symbols: {...} }
  data: [nse_lake]
- id: nse.tests.strategy_smoke
  command: ["python", "-m", "scripts.run_strategy_tests"]
  network: []
- id: crypto.tests.suite
  command: ["python", "-m", "pytest", "-q"]
```

The catalog must cover at least the scripts listed above. Each entry gets a test in its own repository, a smoke run with tiny parameters.

**Acceptance:**
- The catalog validates against a schema shipped by Jarvis (`docs/contracts/jobs-v1/`).
- Smoke tests pass in each engine's CI.

### RJ-02 — Research workspace on the Lenovo

The Lenovo node (Sprint 23 HS-06) gains capability `RESEARCH` and holds:
- **Checkouts.** Bare mirrors of both engine repositories. Each job gets a `git worktree` at the **requested commit** (default: the commit currently deployed, read from `/version`).
- **Environments.** One `uv` environment per engine and commit (cached by lock hash).
- **Data lakes** under `/srv/research/<engine>/lake`, kept fresh by catalog jobs (`nse.data.build_lake`, `crypto.data.download`) or synced from EC2 over the tailnet (`rsync`, read-only key) [OWNER choice].
- **Research environment files** `/etc/jarvis-research/<engine>.env`. These **never contain exchange or broker trading keys or live flags**: research cannot reach an order path. Groq and Hugging Face keys are present only if Dhruv allows `ai_providers` jobs.

**Acceptance:**
- A worktree at a given commit is created and removed.
- A test (run on the node) asserts the research env files contain none of the engines' trading-key variable names.

### RJ-03 — Job runner on the node

A node tool `research.run_job(job_id, params, commit)`:
1. **Validate** parameters against the catalog.
2. **Build argv** from the template: argv only, no shell.
3. **Run** in the worktree with `systemd-run --scope` limits: CPU, `MemoryMax`, `RuntimeMaxSec`.
4. **Network.** Jobs with `network: []` get none (`unshare -n` or a firewall rule); others get only the allowed host classes.
5. **Capture** stdout and stderr (capped), plus the declared output files, as artefacts.
6. **Return** exit status, duration, peak memory and the artefact list.

**Acceptance:**
- An undeclared job or argument is refused.
- Limits are enforced.
- A no-network job cannot reach the internet.
- Artefacts are collected.

### RJ-04 — Queue, sequential batches and restarts

**Tables:**
- `research_jobs`: id, batch_id, job_id, params, commit, status (`queued, running, succeeded, failed, cancelled, refused`), artefact references, metrics JSON, timing.
- `research_batches`: id, title, created_by, `stop_on_failure`, status, report_id.

**Execution:**
- **Sequential by default** (one job at a time on the node, as Dhruv asked); a configurable concurrency per node for small jobs.
- Leases survive Jarvis restarts (Sprint 21 OPS-05).
- Cancel stops the running job and skips the rest.

**Acceptance:** batch order preserved; restart mid-batch resumes at the next job; cancel tested.

### RJ-05 — Normalised results

A per-job adapter maps each job's JSON output to a common schema:
- trades, win rate, average R, expectancy;
- profit factor, max drawdown and duration;
- CAGR (where the period allows), exposure;
- fees and slippage;
- per-symbol and per-period breakdowns, plus anything job-specific (kept as `extras`).

Raw outputs are always kept. Metrics are computed by the engine where it provides them; otherwise by Jarvis from the trade list in Python, and labelled as such.

**Acceptance:** adapter golden tests on real sample outputs committed as fixtures from each script.

### RJ-06 — Combined report

When a batch finishes, build one report:
- **Overview:** what was run (job, parameters, commit, data snapshot hash, duration) and failures, with reasons.
- **Comparison table** across jobs, sortable, by the normalised metrics.
- **Robustness:** consistency across periods, symbols and parameter neighbours (the profit ladder idea from `robust_report.py`); a fragile winner is flagged.
- **Overfitting caution:** the number of configurations tried. If 20 or more variants were compared, show a multiple-testing warning and a deflated view of the best result (bootstrap of the best-of-N).
- **Paper reality check:** for strategies also running in paper, the gap between backtest and paper (Sprint 41 metrics).
- **Charts:** equity curves and drawdown, rendered in Python on the node (PNG).
- **Narration** through the narration guard: numbers only from the tables.
- **Formats:** stored as HTML and Markdown with artefacts, and linked in chat. Exportable.

**Acceptance:**
- A golden test for a fixture batch of three backtests.
- The overfitting warning triggers at the threshold.
- The narration guard rejects an invented metric.

### RJ-07 — Permissions (Sprint 40 policy rows)

| Action | Default policy |
|---|---|
| `research.run_job` with `network: []`, `cost: none` | L1, no confirmation for single jobs Dhruv starts; agents need confirmation |
| Jobs with `market_data` | L1 with confirmation (external network) |
| Jobs with `ai_providers` / `cost: tokens` | Confirmation **with an estimated cost** shown; daily token cap |
| Batches over 5 jobs or over 2 estimated hours | Confirmation showing the full plan |
| Data lake rebuild or backfill | Confirmation (long, network-heavy) |

**Research results never change engine settings.** A finding becomes a Sprint 41 strategy proposal, confirmed separately.

**Acceptance:** policy tests per row; the cost estimate is shown before confirmation.

### RJ-08 — Chat and planning

"Backtest the swing strategy on BTC and ETH over 1 and 2 years with leverage 3 and 5, then run the NSE pre-registered trials T1–T3, and give me one report":
1. the planner builds a batch from the catalog;
2. it shows the plan (jobs, parameters, estimated time and cost) for confirmation;
3. it runs the jobs sequentially;
4. it posts progress and then the report link.

Parameters outside catalog ranges are refused with the allowed range.

**Acceptance:** a scripted end-to-end test with a fixture node and the planned batch.

### RJ-09 — Engine test suites as jobs

`crypto.tests.suite` and `nse.tests.suite` run at any commit (for example, a pending engine PR). A combined test report covers: pass, fail and skip counts, failing test names, and the delta versus `main`. Jarvis can review engine PRs this way before Dhruv merges them.

**Acceptance:** fixture run with one failing test reported precisely.

### RJ-10 — Research page

Command mode, under Trading:
- the queue with live progress;
- batch history;
- report viewer (tables, charts, narration);
- "re-run with the same inputs" (exact reproduction: commit, parameters, data hash);
- "re-run on the latest commit" (comparison).

**Acceptance:** UI fixture tests at both viewports.

### RJ-11 — Scheduled research

Optional weekly batches defined by Dhruv (for example, Sunday 02:00 IST: the robustness grid plus the prereg trials). The report arrives in the morning brief (Sprint 13).

**Acceptance:** schedule tests; brief section test.

## Out of scope

- Writing new strategies or new backtesting engines (each project owns its research code).
- Running research on EC2.
- Any change to live or paper settings from a result.

## Done when

- Dhruv can ask for any declared backtest, study, trial or test suite from either engine.
- Jarvis runs them one after another on the Lenovo and returns one reproducible combined report, with honest robustness and overfitting notes.

## Kickoff prompt

> Implement `docs/sprints/CURSOR-SPRINT-43-RESEARCH-JOBS-AND-COMBINED-REPORTS.md` following `docs/sprints/CURSOR-SPRINT-RULES.md`. Jarvis runs only jobs declared in each engine's `jarvis-jobs.yaml`, as argv with no shell, on the Lenovo research node, inside resource limits. Research environments never hold trading keys. Results are reproducible (commit, parameters, data hash). Engine-side catalogs and smoke tests go in each engine's own repository and PR.
