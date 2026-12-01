# Sprint index: what Cursor runs, in order

**Updated:** 1 Dec 2026 · **Plan:** [`../MASTER-PLAN.md`](../MASTER-PLAN.md) · **Rules for every sprint:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md)

Give Cursor one sprint at a time: the kickoff prompt at the bottom of each document. Start the next one only after the previous PR is merged. The "Needs from Dhruv" column lists what Cursor will stop and ask for.

## Now: the development marathon

**[`CURSOR-MARATHON.md`](CURSOR-MARATHON.md)** (1 Dec 2026). The first pass built one starter ticket per sprint. The marathon:
1. consolidates both PR stacks;
2. gets Postgres running;
3. builds every ticket that can be fully developed and tested locally, in Jarvis and in the crypto, NSE and DocAI repositories, across 10 parallel workstreams.

Live steps are left as `done-local` items for integration with Dhruv afterwards.

## Two ways to run the same work

- **One by one (recommended):** the 25 sprints below, each its own branch and PR.
- **All in one:** [`CURSOR-SPRINT-ALL-IN-ONE.md`](CURSOR-SPRINT-ALL-IN-ONE.md), already started on branch `build/all-in-one` (S0 done, S1-06 done as of 1 Dec).

The stage column maps each sprint to its all-in-one stage, so finished work counts in both. **Do not run both paths on the same tickets at once:** finish or pause the all-in-one branch at a stage tag before starting the matching sprint. Where a sprint document and an all-in-one stage differ, **the sprint document is the detailed, newer spec**.

## Run order

| # | Sprint | Delivers | All-in-one stage | Needs from Dhruv | Est. days |
|---|---|---|---|---|---|
| 1 | [08 Strong brain, world news, skill fixes](CURSOR-SPRINT-08-STRONG-BRAIN-AND-WORLD-NEWS.md) | Stronger escalation, world feed in chat, all skill-audit fixes, free providers with privacy classes | S0, S1-01–04, S2, S4, S5 | Live smoke, deep model and cap, engine tokens, crypto/NSE merges | 15–22 |
| 2 | [20 Security hardening](CURSOR-SPRINT-20-SECURITY-HARDENING.md) | External-review findings closed, one network guard, memory isolation, log redaction | S1-05–11 | — | 5–7 |
| 3 | [21 CI/CD and operations](CURSOR-SPRINT-21-CICD-AND-OPERATIONS.md) | CI on both databases, staging and production deploys, mission resume, monitoring, backups | S3 | AWS, GitHub settings, restore drill | 6–9 |
| 3a | [33 Project control plane](CURSOR-SPRINT-33-PROJECT-CONTROL-PLANE.md) | Close crypto engine's public data; all projects' health, versions, deploys, logs and safe restarts in Jarvis | — | Choose PRJ-01 (a) or (b); nginx and security group; ops node on EC2 | 7–9 |
| 3b | [34 Crypto engine integration](CURSOR-SPRINT-34-CRYPTO-ENGINE-INTEGRATION.md) | trading-v1 and risk-reducing control-v1 (kill, pause, close, cancel) for the crypto engine. **Carries Sprint 08 SKL-003's crypto half** | — | Tokens, engine PR merge | 8–11 |
| 3c | [35 NSE engine integration](CURSOR-SPRINT-35-NSE-ENGINE-INTEGRATION.md) | NSE deployment fixed; trading-v1 and risk-reducing control-v1; `/kill all`. **Carries SKL-003's NSE half** | — | Run the diagnosis script on EC2; engine PR merge | 8–11 |
| 3d | [40 Permission Control Center](CURSOR-SPRINT-40-PERMISSION-CONTROL-CENTER.md) | One policy table for every action (L0–L5), step-up, cooldowns, simulator, unified audit; **the detail page lands after row 14** | — | Review default policy | 9–12 |
| 4 | [23 Home server (Part A)](CURSOR-SPRINT-23-HOME-SERVER.md) | Lenovo: local models with tools, SearXNG, Postgres, backups, safe node | — | [Day-1 runbook](../LENOVO-DAY1-RUNBOOK.md) first | 5–7 |
| 4a | [43 Research jobs and combined reports](CURSOR-SPRINT-43-RESEARCH-JOBS-AND-COMBINED-REPORTS.md) | Run either engine's backtests, replays, trials and test suites on the Lenovo, one after another, with one reproducible combined report | — | Data-lake sync choice, AI-cost caps | 10–14 |
| 5 | [12 Grounded answers and character](CURSOR-SPRINT-12-GROUNDED-ANSWERS.md) | Persona file, context assembler, sources, verify step, `python.run`, IST | S6-01–06 | Sandbox node for `python.run` | 7–10 |
| 6 | [09 Web search and browser](CURSOR-SPRINT-09-WEB-SEARCH-AND-BROWSER.md) | SearXNG search, hardened fetch, Playwright browser on the sandbox | S7 | SearXNG (day 1), Playwright node | 8–12 |
| 7 | [25 Planner and departments](CURSOR-SPRINT-25-PLANNER-AND-DEPARTMENTS.md) | Validated, typed, capability-aware plans; measured planner | — | Review the planner question set | 5–8 |
| 8 | [26 Trading copilot](CURSOR-SPRINT-26-TRADING-COPILOT.md) | Balance and equity contract, portfolio answers, signal reasons, alerts wired | — | Engine merges | 6–9 |
| 8a | [36 Pre-trade risk analysis](CURSOR-SPRINT-36-PRE-TRADE-RISK-ANALYSIS.md) | Deterministic risk reports with verdicts and hard blocks; "what if" analysis in chat | — | Review risk cases | 7–9 |
| 8b | [37 Trade proposals and paper execution](CURSOR-SPRINT-37-TRADE-PROPOSALS-PAPER.md) | Proposals → approval → engine executes **paper** → reconciliation → audit; agents can only propose | — | Engine PR merges | 8–11 |
| 8c | [41 Paper strategy review](CURSOR-SPRINT-41-PAPER-STRATEGY-REVIEW.md) | Statistically careful weekly review of every paper strategy in both engines; engine-validated change proposals | — | Confirm proposals | 8–10 |
| 8d | [42 Market watch and advisories](CURSOR-SPRINT-42-MARKET-WATCH-ADVISORIES.md) | Background news and price watch on open trades; advisories that each engine decides on independently; calibration | — | Thresholds, notification levels | 9–12 |
| 8e | [44 Full project coverage](CURSOR-SPRINT-44-FULL-PROJECT-COVERAGE.md) | Every engine route, job, setting and collector inventoried and integrated (read, control, job or UI link); CI coverage gate | — | Enable or keep off key management | 9–13 |
| 9 | [27 Speed, streaming and cost](CURSOR-SPRINT-27-SPEED-STREAMING-AND-COST.md) | Streaming replies, latency budgets, cost and quota visibility | — | Staging keys for the latency probe | 5–8 |
| 10 | [10 Knowledge packs](CURSOR-SPRINT-10-KNOWLEDGE-PACKS.md) | Cited packs for code, trading, agency, content, e-commerce | S8 | Repository list, business documents | 8–12 |
| 11 | [24 Trusted datasets](CURSOR-SPRINT-24-TRUSTED-DATASETS.md) | Wikipedia in en/hi/gu/mr (+ja), pinned benchmarks, model bake-off | — | Datasets downloaded (day 1), bake-off budget | 5–7 |
| 12 | [11 Domain evaluations](CURSOR-SPRINT-11-DOMAIN-EVALS-AND-SCORECARD.md) | Question sets, frontier baseline, scorecard, fine-tune gate | S6-07, S17 | 10+ questions per domain, budget | 6–9 |
| 13 | [13 Continuity and initiative](CURSOR-SPRINT-13-CONTINUITY-AND-INITIATIVE.md) | Episodes, memory candidates, morning brief, one thread everywhere | S9 | — | 7–10 |
| 14 | [22 UI revamp](CURSOR-SPRINT-22-UI-REVAMP.md) | Ambient and Command modes, inspector, Agents & Skills Centre, safe Markdown, UI tests | S10 | Screenshot review | 10–14 |
| 14a | [39 DocAI deployment](CURSOR-SPRINT-39-DOCAI-DEPLOYMENT.md) | DocAI (not deployed today) running on the Lenovo, tailnet-only, backed up, visible in Jarvis | — | Tailscale OAuth client, deploy user | 5–7 |
| 15 | [17 Documents to action](CURSOR-SPRINT-17-DOCUMENTS-TO-ACTION.md) | Salary slips → exact figures → mail draft; DocAI dataset loop | S13 | DocAI P2, consent | 8–12 |
| 16 | [32 Agency studio completion](CURSOR-SPRINT-32-AGENCY-STUDIO-COMPLETION.md) | The 15 missing agency entities (store, API, tests) | — | — | 7–10 |
| 17 | [14 Code workshop](CURSOR-SPRINT-14-CODE-WORKSHOP.md) | Repository inspect, test and patch in the sandbox; never pushes | S11 | Sandbox node, read-only GitHub token | 8–11 |
| 18 | [15 Business skills](CURSOR-SPRINT-15-BUSINESS-SKILLS.md) | Agency tools, marketing agent, on-brand drafts, e-commerce answers | S12 | E-commerce platform choice | 6–9 |
| 19 | [19 Mail and calendar](CURSOR-SPRINT-19-MAIL-AND-CALENDAR.md) | Mail search, approved send, calendar, brief | S14 | Mail server, calendar choice | 7–10 |
| 20 | [28 Privacy and data control](CURSOR-SPRINT-28-PRIVACY-AND-DATA-CONTROL.md) | Inventory, retention, delete everywhere, export, outbound log | — | — | 5–7 |
| 21 | [16 Voice and presence](CURSOR-SPRINT-16-VOICE-AND-PRESENCE.md) | Voice on iPhone, watch and Android; Telegram voice notes | S15 | Device builds and checklists | 10–15 |
| 22 | [18 Procedures and growth](CURSOR-SPRINT-18-PROCEDURES-AND-GROWTH.md) | Reviewed procedures, independent verification, local model by evidence | S16 | Review procedures | 7–10 |
| 23 | [29 Personal history import](CURSOR-SPRINT-29-PERSONAL-HISTORY-IMPORT.md) | ChatGPT and Claude exports → reviewed memory and episodes | — | The export files, review time | 6–8 |
| 24 | [30 Health and attunement](CURSOR-SPRINT-30-HEALTH-AND-ATTUNEMENT.md) | Opt-in watch and iPhone health signals shaping tone and brief | — | Device checks, wording review | 6–9 |
| 25 | [31 Fleet, desktop and vision](CURSOR-SPRINT-31-FLEET-DESKTOP-AND-VISION.md) | Workers enrolled, kill switch, wake-on-LAN, desktop act→verify on the sandbox | — | Hardware time | 9–13 |
| 26 | [38 Go-live gate and live actions](CURSOR-SPRINT-38-GO-LIVE-AND-LIVE-ACTIONS.md) | Live trade changes with risk report, step-up, 2-minute exact approval, price guard, caps, venue reconciliation, weekly kill drill; live switch only by cooldown ceremony | — | 4 weeks clean paper record from Sprint 37; **going live is Dhruv's act** | 8–12 |
| — | [23 Home server (Part B)](CURSOR-SPRINT-23-HOME-SERVER.md) | Production move design and one-week rehearsal | — | Go/no-go decision | 3–5 |

**Projects track** (rows 3a–3d, 4a, 8a–8e, 14a, 26): operating the crypto engine, NSE engine and DocAI from Jarvis:
- all access under one permission policy with confirmation;
- research jobs and combined reports;
- strategy review;
- market-watch advisories;
- trades, up to live.

The design, control levels, risk checks, owner decisions and decisions D-045 to D-050 are in [`../PROJECTS-INTEGRATION-PLAN.md`](../PROJECTS-INTEGRATION-PLAN.md). Sprint 26 (trading copilot) reads through the routes built in 34–35.

**Total:** about 275–390 engineering days including the Projects track. At about 4 days of output a week, that is roughly 17–24 months. Run the Projects track rows in the order shown; rows 3a–3d come first because everything trading-related depends on them. The master plan's earlier timeline (October 2027) covered the first 19 sprints; Sprints 20–32 add security, operations, the UI and new scope. Revise the timeline in `MASTER-PLAN.md` after each milestone.

## Superseded sprint documents

Sprints 01–07 and `SPRINT-PROJECT-WORKSHOP.md` carry banners saying where their content went. Do not implement from them directly.
