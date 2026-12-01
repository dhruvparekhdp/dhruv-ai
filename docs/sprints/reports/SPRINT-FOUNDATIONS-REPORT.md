# Foundations report — sprints 08–44

**Date:** 1 Dec 2026
**Branch:** `sprint/next-foundations`, stacked on `sprint/20-security`
**Database:** SQLite only. Postgres was not run (`JARVIS_TEST_DATABASE_URL` unset, no `psql`, no Docker). No stage tag.

This is a start, not a finish. The estimate for these sprints is 275–390 engineering days. Owner machines, engine repositories, AWS, and model downloads are not done here.

## Started locally

| Sprint | Ticket | What exists |
|---|---|---|
| 12 Grounded answers | GRD-01 | `config/persona.yaml` loads at startup and is appended to chat and mood. |
| 12 | GRD-02 | `app/agent/context.py` caps each source, drops private text for a public-only provider, and wraps text in `<reference>`. Not yet called from the chat turn. |
| 12 | GRD-07 | `format_ist`. 23:30 UTC is the next IST date. Not yet applied to memory, devices, tasks, or todos. |
| 25 Planner | PLN-03 | `validate_plan` rejects cycles, unknown agents, dangling deps, and oversized plans. The planner still flattens cycles so the existing mission test keeps passing. |
| 40 Permission center | PCC-01 | `permission_policy` is seeded from today's tool levels. An existing row is not overwritten. `check_permission` is unchanged. |
| 36 Risk | RSK-01 | Tick, lot, size, stale live prices, a missing leveraged stop, and the kill switch. The same inputs hash to the same report. |
| 37 Paper proposals | TPX-01, LIV-01 | A paper proposal is stored as `proposed`. A live book is refused. Nothing places an order. |
| 41 Strategy review | STR-02 | A win rate under 30 trades is `insufficient`. |
| 42 Market watch | MKW-02 | A missing price is `unavailable`. |
| 24 Datasets | DAT-01 | An id outside the named Wikipedia set is refused. Nothing is downloaded. |
| 30 Health | HLT-01 | Health signals stay off unless `JARVIS_HEALTH_SIGNALS` is set. |
| 29 History import | IMP-01 | A zip with `..` or an absolute member is refused. No export file is in git. |
| 18 Procedures | PROC-01 | A reviewed procedure is saved with `executable: false`. |
| 31 Fleet | FLT-02 | The in-process kill switch refuses new dispatch. |
| 33 Projects | PRJ-02 | Crypto, NSE, and DocAI report `unconfigured`. |
| 27 Speed | SPD-04 | A turn over its budget is reported as `over`. |
| 23 Home server | HS-03 | Already shipped: the netguard allowlist from sprint 20. |

Tests: `tests/test_sprint_foundations.py`.

## Still open on purpose

| Sprint | Why it is not done |
|---|---|
| 08 Strong brain | Needs a live smoke, a deep-model name, and engine tokens. Node shell default-deny (S1-01–04, S1-13) is still open. |
| 20 Security | In review as PR #37, except gitleaks, pip-audit, and the node shell. |
| 21 CI/CD | Needs AWS, GitHub settings, and a restore drill. |
| 33 Projects | PRJ-02 only. Nginx, the security group, and the ops node are owner work. |
| 34 Crypto engine | Other repository and tokens. |
| 35 NSE engine | Diagnosis has to run on EC2. |
| 40 Permissions | PCC-02 and later must not change approval behavior until the seeded rows match today. |
| 23 Home server | Day-1 runbook is owner work. This session does not deploy. |
| 43 Research jobs | Needs the Lenovo and both engines. |
| 12 remainder | GRD-03 evidence, GRD-04 verify, GRD-05 sandbox `python.run`, GRD-06 router. The router test still expects non-chat intents to be unsupported. |
| 09 Web search | Needs SearXNG and a Playwright node. This branch does not scrape DuckDuckGo. |
| 25 remainder | Re-plan-once is not wired, because the planner test still requires flattening. |
| 26 Trading copilot | Needs the engine merges. |
| 36 remainder | "What if" in chat is not built. |
| 37 remainder | Engine paper execute is the other repository. |
| 41 remainder | Engine strategy data is not available here. |
| 42 remainder | Delivery needs the engines. |
| 44 Coverage | Other repositories and a CI gate. Key management stays off. |
| 27 remainder | Streaming and the latency probe need staging keys. |
| 10 Knowledge packs | Needs the owner's repository list and documents. |
| 24 remainder | Wikipedia is not downloaded. No bake-off. |
| 11 Domain evals | Needs at least 10 questions per domain from the owner. |
| 13 Continuity | Episodes and the brief live on the other review stack (#31, #33), not on this branch. |
| 22 UI | Not started. The PWA stays vanilla and shows real data only. |
| 39 DocAI deploy | Needs Tailscale OAuth and a deploy user. Not deployed. |
| 17 Documents | Upload jail exists. The DocAI contract and salary-mail loop do not. Figures are not sent to Groq or Gemini. |
| 32 Agency studio | The 15 missing entities are not built. |
| 14 Workshop | Needs the sandbox node. The agent does not push or open pull requests. |
| 15 Business skills | The e-commerce platform is an owner decision. |
| 19 Mail | Needs a mail server and a calendar choice. |
| 28 Privacy | Inventory only. Export must not include provider keys. No nightly deleter yet. |
| 16 Voice | Needs device builds. |
| 18 remainder | A procedure never grants a capability. The local-model benchmark needs the home server. Ollama is not installed. |
| 29 remainder | Needs the owner's export files. |
| 30 remainder | Device checks are owner work. |
| 31 remainder | Needs the hardware. No screenshot or desktop control. |
| 38 Go-live | Live trading stays closed. Going live is Dhruv's act after four clean paper weeks. |
