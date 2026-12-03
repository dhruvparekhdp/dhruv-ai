# Cursor Sprint 48 — MCP Server Expansion, Telegram Approvals & Companion Backend

**Status:** Proposed, 2 Dec 2026  
**Depends on:** `dev/marathon` (Sprint 45 `app/vault/`, Sprint 20 security)  
**Estimate:** 5–7 engineering days  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md)  
**Source specs:** `docs/TODOS.md`, `docs/ROADMAP.md` (Phase 2.5), `docs/WATCH4-JARVIS-CAPABILITY-MAP.md` (server-side W4 only — do NOT edit `android/`)  
**Purpose:** Upgrade `mcp_server.py` so Claude/Cursor can query Jarvis's Second Brain, memory, and read-only trading status; add Telegram inline approval buttons for mobile HITL; and add server-side per-device revocation and compact watch response endpoints.

---

## Tickets

### CMP-01 — Expand `mcp_server.py` to Second Brain, Memory & Trading Reads
1. Extend `mcp_server.py` (currently todos-only) with thin HTTP-backed MCP tools:
   - `vault_search(query, project?, limit?)` -> `GET /api/v1/vault/search`
   - `project_context(project_id)` -> `GET /api/v1/projects/{project_id}/context`
   - `memory_search(query, scope?)` -> `GET /api/v1/memory/search`
   - `trading_summary(engine)` -> `GET /api/v1/trading/{engine}/summary` (read-only)
2. All tools fail honestly (`unavailable`) when Jarvis is unreachable or unconfigured; never fabricate data.

**Acceptance:** Offline unit tests against FastAPI `TestClient` / localhost mock verify all MCP tool schemas, auth headers, and unavailable fallbacks.

### CMP-02 — Telegram Inline Approval Buttons (HITL from Phone)
1. In `app/channels/telegram.py`, when an approval is created for a `DANGEROUS` tool or trade proposal, send a Telegram message with inline keyboard buttons (`Approve` / `Deny`, `callback_data="approval:<id>:approve|deny"`).
2. Handle `callback_query` updates in the Telegram poller (owner `chat_id` check required!), call `mission_store.decide_approval(...)` (or unified approval service), answer the callback query, and edit the message to show the final decision + timestamp.

**Acceptance:** Scripted Telegram update tests verify owner-only callback handling, idempotent double-tap protection, and non-owner rejection.

### CMP-03 — Server-Side Device Revocation & Compact Watch Endpoints
1. In `app/devices/store.py` and routes, add per-device token/session revocation (`POST /api/v1/devices/{device_id}/revoke`) and `last_seen_at` tracking without touching `android/`.
2. Add `compact=true` query/body option on `/api/v1/command` and `/api/v1/alerts` (or `/api/v1/watch/summary`) returning glanceable <= 280-char summaries for Wear OS / Apple Watch consumption.

**Acceptance:** Device revocation blocks subsequent check-ins/commands from that `device_id`; compact summary tests pass.

---

## Done when

- `make check` and Postgres 16 suite pass. `android/` is untouched.
- `docs/sprints/reports/SPRINT-48-REPORT.md` written.

## Kickoff prompt

```
Read CLAUDE.md, docs/TODOS.md, docs/ROADMAP.md, docs/sprints/CURSOR-SPRINT-RULES.md, and docs/sprints/CURSOR-SPRINT-48-MCP-TELEGRAM-AND-COMPANION-BACKEND.md in full.
Do NOT modify android/ (Wear OS is in separate active development).
Implement CMP-01 through CMP-03 with failing tests first, one commit per ticket. Run make check and write docs/sprints/reports/SPRINT-48-REPORT.md.
```
