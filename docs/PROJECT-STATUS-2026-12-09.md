# Dhruv-AI — Project Status & Next Sprints (9 Dec 2026)

**Mainline (`origin/main`):** `d350932` (PRs #62, #63, #64 merged)  
**Active Wave Branch (`sprint/wave-01-brain-import-ops` / PR #65):** `76cba10` (Sprints 50–70 scaffolds & partial brain/import/ops)  
**Tailscale Dev Node (`dhruv-ai` / `100.71.216.94`):** `~/dhruv-ai-dev` cloned, `~/dhruv-exports/` copied (`368 MB`), `claude2-12-26` indexed (`1,086` records, `2,724` chunks).

---

## 1. What Is Completed & Merged on `origin/main` (`d350932`)

1. **S1–S7 + Web/Engine Fixes (`integrate/s1-s7`, `21d055c`):**
   - `git_sha` on `/health` and `/ready`, `scripts/backup_restore_drill.py`
   - Persistent chat sessions, titles, and groups (`GET /api/v1/sessions`, `PATCH /api/v1/session/{id}`, `/messages`)
   - All PWA pages & controls test suite (`tests/test_s3_pages_controls.py`, 66 cases)
   - Import hardening (`claude_export.py` UTF-8 handling, `datasets.py` SHA-256 dedup)
   - Local-first project memory lookup (`app/brain/direct.py`)
   - Offline domain eval scorecard (`app/evals/scorecard.py`)
   - Truthful mission failure status (`app/missions/scheduler.py`)
   - Mission provider key sharing (`EngineRouter` reading `provider_secrets`), public `web.fetch`/`web.search` in chat without approval card, dynamic AI Gateway form presets (`fa13c8f`), and `netguard.py` NAT64 (`64:ff9b::/96`) support (`21d055c`).
2. **S8–S12 Integration (PR #63, `3cefda9`):** S8–S12 baseline tests + gitleaks/Postgres test fixes.
3. **UI Happy Journey + Backend Fixes (PR #62, `4540667`):** All 26 tickets from `CURSOR-SPRINT-UI-HAPPY-JOURNEY-FIXES.md`:
   - **Backend (`BE-FIX-01`–`08`):** `nodes/pc/agent.py` hardened (`shell=False`, allowlist enforced), schema collisions resolved (`episodes`, `memory_candidates`, `procedures`), `router.is_supported()` unlocked, alerts pipeline wired (`schedule/jobs.py`), fleet kill switch wired, plan validator wired, async workspace routes unblocked with `asyncio.to_thread`.
   - **UI (`UI-BUG-01`–`12`, `UI-FEAT-01`–`06`):** `Project workshop` scoped to `#missions`, dark URL inputs, pre-login `401` removed, chat scrollbar/reload/spinner/feedback fixed, mission errors + Retry/Cancel, AI Gateway `View` fixed, Safe Markdown rendered, persistent chat UI wired, Brain candidates/episodes/briefing UI wired, Agency Studio & Claude import UI wired.
4. **Trackers Updated (PR #64, `d350932`).**

---

## 2. What Is Built in PR #65 (`sprint/wave-01-brain-import-ops`, `76cba10` — Pending Merge)

- **Sprint 50 (Strong Partial):** `D-061`–`D-063`, unified Context Assembler, `verify_draft`, `math.run`, deep model settings, Memory v2, `episodes.search`, Hinglish/fragment style hints.
- **Sprint 51 (Strong Partial):** `app/vault/` (`vault_documents`, `vault.search`), ChatGPT & Claude full history parsers (`app/imports/chatgpt_history.py`, `claude_history.py`), CLI scripts (`scripts/feed_claude_memory.py`, `scripts/feed_memory_hints.py`, `scripts/import_chat_history.py`), and `docs/OWNER-HISTORY-IMPORT.md`.
- **Sprint 56 (Partial):** `scripts/backup.sh`, `scripts/restore.sh`, CI `test-postgres` job.
- **Sprints 52–55 & 58–70 (Scaffolds + Fixture Tests):** Mail, Social, Agency Ops, Autonomy (`standing_grants`, halt), Media, Connector Lifecycle, Email Deliverability, Client Trust, Client Schema `0006`, CRM scoring, Ads fixture, Portal HMAC, Brain↔Agency loop, Browser Playbooks, Community moderation, Content QA, Agency E2E skeleton.

---

## 3. Immediate Fixes & Owner Actions Remaining

1. **Land `app/search/service.py` NAT64 fix on `main`:** Unify `app/search/service.py:_blocked_ip` to call `app.core.netguard._blocked_ip` so `fetch_page()` works over Tailscale DNS64 (`64:ff9b::/96`). *(Tested 30/30 in `/tmp/dhruv-ai-integrate`.)*
2. **Rebase/Merge PR #65 (`sprint/wave-01-brain-import-ops`) onto `origin/main` (`d350932`):** Reconcile with PR #62/#63/#64, run full `make check` on SQLite + Postgres, and merge PR #65.
3. **Connect Neon DBs on ThinkPad (`dhruv-ai`) & Feed History:**
   - Copy active `DATABASE_URL` and `MEMORY_DATABASE_URL` from EC2 (or Neon Console) into `dhruv-ai:~/dhruv-ai-dev/.env`.
   - Run `scripts/import_chat_history.py` + `scripts/feed_claude_memory.py` on `dhruv-ai` against `~/dhruv-exports/` (`claude2-12-26/` and `chatgptdata2-12-26.zip`) using local Ollama (`qwen3:14b`) so Neon holds your full reviewed history.
4. **Install local Postgres 16 on Mac (`P0-3`):** `brew install postgresql@16` for local dual-dialect test runs.

---

## 4. Next Sprints Roadmap (After PR #65 Merges)

| Priority | Sprint(s) | Goal |
|---|---|---|
| **1** | **Sprint 50–51 Remainder + Sprint 57** | Wire `dataset_chunks` vector+RRF recall into `context.py`, complete `Dhruv-Vault/` sync & graph (`knowledge_links`), and build `recall@k` retrieval quality gate (`Sprint 57`, currently doc-only). |
| **2** | **Sprint 11 (Owner Eval Set) + Sprint 22 (`UI-01`–`UI-05`)** | Write 10+ real questions per domain (`EVL-002`) and run frontier vs Jarvis scorecard; add Ambient Voice mode + right-side inspector. |
| **3** | **Sprints 52–55 & 58–70 Depth Pass** | Replace fixture stubs with real IMAP/SMTP/CalDAV, social OAuth, full autonomy loop, Ads/GA4/Portal, Lenovo Command Panel (`#fleet`), and golden `70-E1`–`E5` E2E suite. |
| **4** | **Sprints 46–49 (Hardening & Ops)** | Secrets Vault & Node Broker (`46`), 365-Day Data Archiver (`47`), MCP Expansion + Telegram Inline Approvals (`48`), Fleet Desktop + JarvisOS (`49`). |
