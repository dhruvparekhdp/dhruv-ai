# 6-Day Cursor Token-Burn Execution Plan (Dec 2 – Dec 8)

**Quota snapshot (2 Dec 2026):**
- **Resets:** Dec 8 (6 days left)
- **Cursor Models (Composer / Cursor Grok):** **46% remaining** -> **PRIMARY WORKHORSE** (run 6–10 parallel agents)
- **Other Models (Claude / GPT / Gemini):** **4% remaining** -> **RESERVE ONLY** for Phase 0 (`P0-1b`–`P0-6`) and emergency unblocking
- **On-Demand Spending:** Disabled (safe to max out included quota)

---

## Golden Rules to Maximize Speed & Token Efficiency

1. **Never use "Other Models" for feature coding.** Use **Composer** (under Cursor Models) for all parallel workstreams (`W1`–`W10` + Sprints `46`–`49`).
2. **One agent = one branch = one owned folder set.** This prevents merge conflicts when running 6–10 agents at once.
3. **Never touch `android/` (Wear OS) or `dhruv-ai/` (nested clone).** Never edit login/passcode/auth_store flows unless a ticket explicitly requires it.
4. **Always run `make check` before merging back to `dev/marathon`.**

---

## Day-by-Day Parallel Schedule

### Day 1 (Tonight, Dec 2) — Phase 0 (1 agent, use remaining "Other Models" or Composer)
Must finish before fanning out parallel agents:
- Commit pending `tests/test_http_surface.py` + new sprint docs (`45`–`49`, `CURSOR-MARATHON.md`, `CURSOR-6DAY-TOKEN-BURN.md`).
- **`P0-1b` (`SB-01`):** Fix `episodes` and `memory_candidates` schema collision (`app/brain/` vs `app/continuity/`).
- **`P0-2`, `P0-4`, `P0-5`, `P0-6`:** Renumber `docs/DECISIONS.md`, split `app/main.py` (2,077 lines) into `app/api/<tag>.py`, wire context/IST/re-plan-once, create `MARATHON-LEDGER.md`.
- **Owner 5-min step (`P0-3`):** Install local Postgres 16 (`brew install postgresql@16 && brew services start postgresql@16 && createuser -s jarvis && createdb -O jarvis jarvis_test`).

---

### Days 2–3 (Dec 3–4) — Wave 1: Core Security, Brain, Trading & Engines (5 Parallel Composer Agents)

Launch these **5 agents simultaneously** on separate branches from `dev/marathon`:

| Agent | Branch | Workstream / Sprints | Model |
|---|---|---|---|
| **Agent 1** | `dev/w1-trust` | **W1** (Sprints 08 `SKL-001`, 12 `GRD-05`, 14, 23 `HS-04`, 31, 40, 43) | **Composer** |
| **Agent 2** | `dev/w2-brain` | **W2** (Sprints 08, 12, 13, 25, 27 + **Sprint 45 `SB-02`–`SB-09`**) | **Composer** |
| **Agent 3** | `dev/w4-trading` | **W4** (Sprints 08, 26, 33–38, 41–44 inside Jarvis) | **Composer** |
| **Agent 4** | `marathon/jarvis` (in sibling repos) | **W5** (Crypto, NSE, DocAI sibling repos) | **Composer** |
| **Agent 5** | `dev/s46-secrets` | **Sprint 46** (Secrets Vault, Key Broker, Node Secret Injection) | **Composer** |

---

### Days 4–5 (Dec 5–6) — Wave 2: Knowledge, UI, Integrations, Data & Companion (6 Parallel Composer Agents)

Once Wave 1 merges into `dev/marathon`, launch these **6 agents simultaneously**:

| Agent | Branch | Workstream / Sprints | Model |
|---|---|---|---|
| **Agent 6** | `dev/w3-knowledge` | **W3** (Sprints 08 `SKL-012`, 10, 11, 24) | **Composer** |
| **Agent 7** | `dev/w6-ui` | **W6** (Sprint 22 UI Revamp + Trading/Vault/Permission pages + Playwright) | **Composer** |
| **Agent 8** | `dev/w7-agency` | **W7** (Sprints 15, 32 — 15 agency entities + marketing tools) | **Composer** |
| **Agent 9** | `dev/w8-personal` | **W8** (Sprints 16 voice notes, 17, 19 mail/cal, 28, 29, 30) | **Composer** |
| **Agent 10** | `dev/s47-archiver` | **Sprint 47** (365-Day JSONL Archiver, Disk Monitor, Backup Verify) | **Composer** |
| **Agent 11** | `dev/s48-companion` | **Sprint 48** (MCP Expansion, Telegram Inline Approvals, Watch4 Backend) | **Composer** |

---

### Day 6 (Dec 7) — Wave 3: Ops, Desktop/JarvisOS & Final Close-out (3 -> 1 Agents)

1. **Morning (3 parallel Composer agents):**
   - **Agent 12 (`dev/w9-ops`):** **W9** (CI Postgres, pool, mission resume, monitoring, backups).
   - **Agent 13 (`dev/w10-quality`):** **W10** (Security regression, test-quality pass, `SKILLS-CATALOG.md`).
   - **Agent 14 (`dev/s49-desktop`):** **Sprint 49** (`fs.move`, vision act->verify loop, JarvisOS packaging).
2. **Evening (1 agent — Phase 2 Close-out):**
   - Merge all branches into `dev/marathon`, run full gate (SQLite + Postgres 16 + UI + security + sibling suites), write `docs/sprints/reports/MARATHON-REPORT.md`, and open unmerged PRs to `main`.

---

## Copy-Paste Kickoff Prompts for Sprints 46–49

### Agent 5 — Sprint 46 (Secrets Vault & Node Broker)
> Switch to `Cursor Models -> Composer`. Read `CLAUDE.md`, `docs/DECISIONS.md`, `docs/sprints/CURSOR-SPRINT-RULES.md`, and `docs/sprints/CURSOR-SPRINT-46-SECRETS-VAULT-AND-BROKER.md` in full. Branch `dev/s46-secrets` from `dev/marathon`. Implement `SEC-V01` through `SEC-V04` with failing tests first, one commit per ticket, passing on SQLite and Postgres 16. Run `make check`, update `docs/sprints/MARATHON-LEDGER.md`, and write `docs/sprints/reports/SPRINT-46-REPORT.md`.

### Agent 10 — Sprint 47 (365-Day Data Archiver)
> Switch to `Cursor Models -> Composer`. Read `CLAUDE.md`, `docs/SELF-HOSTED-DATA-PLATFORM-PLAN.md`, `docs/sprints/CURSOR-SPRINT-RULES.md`, and `docs/sprints/CURSOR-SPRINT-47-DATA-PLATFORM-AND-ARCHIVER.md` in full. Branch `dev/s47-archiver` from `dev/marathon`. Implement `DATA-01` through `DATA-03` with failing tests first, one commit per ticket. Run `make check`, update `docs/sprints/MARATHON-LEDGER.md`, and write `docs/sprints/reports/SPRINT-47-REPORT.md`.

### Agent 11 — Sprint 48 (MCP, Telegram Approvals & Companion Backend)
> Switch to `Cursor Models -> Composer`. Read `CLAUDE.md`, `docs/TODOS.md`, `docs/ROADMAP.md`, `docs/sprints/CURSOR-SPRINT-RULES.md`, and `docs/sprints/CURSOR-SPRINT-48-MCP-TELEGRAM-AND-COMPANION-BACKEND.md` in full. Branch `dev/s48-companion` from `dev/marathon`. Do NOT modify `android/`. Implement `CMP-01` through `CMP-03` with failing tests first, one commit per ticket. Run `make check`, update `docs/sprints/MARATHON-LEDGER.md`, and write `docs/sprints/reports/SPRINT-48-REPORT.md`.

### Agent 14 — Sprint 49 (Fleet Desktop, Vision Loop & JarvisOS)
> Switch to `Cursor Models -> Composer`. Read `CLAUDE.md`, `docs/ROADMAP.md`, `docs/sprints/CURSOR-SPRINT-RULES.md`, and `docs/sprints/CURSOR-SPRINT-49-DESKTOP-VISION-AND-JARVISOS.md` in full. Branch `dev/s49-desktop` from `dev/marathon`. Implement `OS-01` through `OS-03` with failing tests first, one commit per ticket. Run `make check`, update `docs/sprints/MARATHON-LEDGER.md`, and write `docs/sprints/reports/SPRINT-49-REPORT.md`.
