# Dhruv-AI — System, Module, UI Wiring & Test Map

**Verified on:** `origin/main` (`fdd17bd`, 5 Dec 2026)  
**Test Suite:** 58 test modules, **599 `test_*` functions** (plus 3 test helpers)

---

## 1. Core & Feature Subsystems (Wired vs Partial vs Orphaned)

| Subsystem | Key Files | Status on `main` | Wired To | Test File(s) & Count |
|---|---|---|---|---|
| **Gateway & HTTP** | `app/main.py` (2,158L), `app/__main__.py` | **Wired** (monolithic; needs router split) | Entry point | `test_api.py` (24), `test_http_surface.py` (16), `test_s3_pages_controls.py` (9) |
| **Auth & Security** | `app/core/security.py`, `auth_store.py`, `netguard.py`, `redact.py`, `provider_secrets.py` | **Wired** (Sprint 20 hardening landed) | `main.py` middleware & routes | `test_auth.py` (17), `test_local_passcode.py` (1), `security/test_hardening.py` (9), `test_security_invariants.py` (4), `test_s1_security_ops.py` (6) |
| **Agent & Chat** | `app/agent/orchestrator.py`, `engines.py`, `router.py`, `prompts.py`, `persona.py`, `llm_budget.py` | **Partial** (`router.is_supported()` still `PERSONAL_CHAT` only; `context.py` & `verify.py` orphaned) | `POST /api/v1/command` | `test_chat_ladder.py` (7), `test_router.py` (4), `test_llm_budget.py` (1), `test_web_mission_engines.py` (6) |
| **Brain Core** | `app/brain/routes.py`, `context.py`, `direct.py`, `candidates.py`, `episodes.py`, `procedures.py`, `evaluate.py` | **Wired in Backend, Missing in UI** (`heldout.py` orphaned; `evaluate.py` runner test-only) | `orchestrator.py`, `schedule/jobs.py`, `/api/v1/brain/*` | `test_brain.py` (4), `test_s5_brain_search.py` (8), `test_local_first.py` (10), `test_conversation_context.py` (2) |
| **Memory** | `app/memory/store.py`, `search.py`, `embeddings.py`, `secrets.py` | **Wired** | `main.py`, `tools/cloud/memory.py` | `test_memory.py` (33), `test_s4_import_memory.py` (8) |
| **Missions & Agents** | `app/missions/{planner,scheduler,store,models}.py`, `app/agents/{registry,runner,analysts}.py` + 11 YAMLs | **Wired** (`roster.py` & `validate.py` orphaned) | `POST /api/v1/missions`, scheduler | `test_missions.py` (18), `test_agents.py` (16), `test_s7_missions_workshop.py` (13) |
| **Tools (32 total)** | `app/tools/{registry,executor,policy}.py`, `cloud/*` (10), `node/*` (3) | **Wired** (`search_plan.py` orphaned) | `AgentRunner`, `orchestrator.py` | `test_permissions.py` (13), `test_knowledge.py` (5), `test_ocr.py` (11) |
| **Nodes & Fleet** | `app/nodes/{gateway,store,models}.py`, `nodes/pc/agent.py` | **Wired with Security Gaps** (`shell=True` in `pc/agent.py`, `app/fleet/kill.py` unwired) | `/ws/node`, `/api/v1/nodes/*` | `test_nodes.py` (35) |
| **Todos & Tasks** | `app/todos/*`, `app/work_tasks/*`, `mcp_server.py` | **Wired in Backend, Partial UI** | `/api/v1/todos/*`, `/api/v1/tasks/*` | `test_todos.py` (26), `test_work_tasks.py` (9) |
| **Telemetry & Sessions** | `app/core/telemetry.py`, `usage.py`, `observability` | **Wired in Backend, S2 UI Missing** | `/api/v1/sessions`, `/api/v1/dataset/export` | `test_telemetry.py` (13), `test_s2_persistent_chats.py` (4), `test_observability.py` (10), `test_usage.py` (4) |
| **Alerts & Watchers** | `app/alerts/{briefing,store,rules}.py`, `app/watchers/*`, `app/schedule/*` | **Partially Unwired** (`rules.evaluate()` & `store.record_batch()` have 0 callers; `jobs.py` swallows exceptions) | `schedule/jobs.py`, `/api/v1/alerts` | `test_trading_alerts.py` (15), `test_briefing_delivery.py` (4), `test_watchers.py` (1), `test_schedule.py` (1) |
| **Imports & Datasets** | `app/imports/{routes,datasets,claude_export}.py` | **Wired in Backend, Claude UI Missing** (`safe_zip.py` orphaned) | `/api/v1/datasets/*`, `/api/v1/imports/claude/*` | `test_dataset_import.py` (3), `test_claude_import_api.py` (2), `test_context_dataset_import.py` (3) |
| **Workspaces (Workshop)** | `app/workspaces/*` (15 files) | **Wired with Async Bug & Partial UI** (`subprocess.run` blocks async routes) | `/api/v1/project-workspaces/*` | `test_project_workshop_flow.py` (7), `test_project_workspaces.py` (4) |
| **Channels & Devices** | `app/channels/telegram.py`, `app/devices/store.py` | **Wired** | Telegram poller, `/api/v1/devices/*` | `test_telegram.py` (24), `test_devices.py` (7), `test_ios_contract.py` (7) |
| **Trading Adapters** | `app/adapters/trading/{base,crypto,nse}.py`, `app/analytics/*` | **Wired (Read-Only)** | `trading.*` tools | `test_trading_adapters.py` (14), `test_trading_contract.py` (10), `test_trading_analysts.py` (13), `test_outcome_analytics.py` (14), `test_adapters.py` (16) |
| **Agency & Studio** | `agency/` (17 Python files, 5 migrations) | **Wired in Backend, Studio UI Missing** | `/api/agency/*` | `test_agency.py` (15), `test_agency_calendar.py` (5), `test_agency_isolation.py` (6), `test_agency_onboarding.py` (6), `test_agency_studio.py` (6), `test_agency_workflow.py` (5) |

---

## 2. Orphaned / Spec-Only Packages (Not Wired to Runtime)

These exist in `app/` and are covered by unit/contract tests (`test_sprint_foundations.py` 17, `test_sprint_wave.py` 25, `test_sprints_41_44.py` 7, `test_s6_domain_evals.py` 7), **but have zero callers in `main.py`, `orchestrator.py`, `tools/`, or `schedule/jobs.py`**:

- **Schema-colliding duplicates:** `app/continuity/{episodes,candidates,brief}.py` (collides with `app/brain/{episodes,candidates}.py`), `app/procedures/{registry,schema}.py` (collides with `app/brain/procedures.py`).
- **Unwired policy/security:** `app/fleet/kill.py`, `app/permissions/policy.py`, `app/privacy/{classify,erase,export,inventory,retention}.py`.
- **Unwired evals/knowledge:** `app/evals/{cases,scorecard}.py`, `app/knowledge/packs.py`, `app/datasets/registry.py`.
- **Unwired trading/research:** `app/trading/*` (10 files), `app/market/watch.py`, `app/research/{catalog,jobs,queue}.py`, `app/coverage/{check,inventory}.py`, `app/projects/registry.py`.
- **Stubs:** `app/agency_gaps.py`, `app/content/draft.py`, `app/documents/{draft,salary}.py`, `app/health/consent.py`, `app/home/status.py`, `app/mail/config.py`, `app/ui/markdown.py`, `app/voice/session.py`, `app/workshop/guard.py`.
- **Test coverage files (not in table above):** `test_dev_setup.py` (9).
