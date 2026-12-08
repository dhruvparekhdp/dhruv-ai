# Dhruv-AI Digital Twin & Intelligence Kickstart Guide

**Goal:** Turn Jarvis from a "code project" into **you in the digital world** — thinking in your style, recalling years of your ChatGPT & Claude history, grounded in live data, and continuously improving via your Tailscale-connected dev machine.

---

## 1. The Architecture Truth: How "Frontier-Level You" Actually Works

You don't get frontier intelligence by training a small model from scratch. As documented in [`docs/brain/DOMAIN-BRAIN-ROADMAP.md`](brain/DOMAIN-BRAIN-ROADMAP.md), frontier-level performance comes from **4 layers working together**:

1. **Strong Reasoning Engine:** Groq (`gpt-oss-120b`), Gemini Pro, or local `qwen3:14b` (via Ollama on your Tailscale machine for private data).
2. **Your Digital Brain (Memory + Vault + History):**
   - `memory_entries` (`MEMORY_DATABASE_URL`): durable facts, decisions, preferences, corrections.
   - `dataset_chunks` (`app/imports/datasets.py`): your imported ChatGPT & Claude exports.
   - `Dhruv-Vault/` (Sprint 45): your structured Markdown notes, projects, assets, and Memory Graph (`knowledge_links`).
   - `episodes` (`app/brain/episodes.py`): daily/weekly summaries of what you worked on.
3. **Your Voice & Thinking Style (Persona + Few-Shot + Fine-Tuning):**
   - `config/persona.yaml` + `app/brain/persona.py`: your tone, rules, and principles.
   - `IMP-06` (Sprint 29): your own past messages from ChatGPT/Claude used as style examples.
   - `GET /api/v1/dataset/export`: ShareGPT JSONL trajectories + `👍/👎` feedback rewards for LoRA fine-tuning once your Scorecard (`app/evals/scorecard.py`) shows where retrieval alone isn't enough.
4. **Live World & Action Tools:** Trading adapters, SearXNG web search, fleet nodes, mail/calendar.

---

## 2. Backend & DB Audit — 5 Improvements Needed Before Heavy Ingestion

Before you dump years of ChatGPT/Claude data into Jarvis, fix these 5 bottlenecks found in `origin/main` (`fdd17bd`):

| # | Current Bottleneck in Code | Why It Blocks Your Digital Twin | Improvement |
|---|---|---|---|
| 1 | `app/memory/store.py:44` hard-caps `MAX_ENTRIES_PER_SCOPE = 500` | Years of personal facts, project decisions, and preferences will hit the 500-entry ceiling fast. | Raise/make configurable via `JARVIS_MAX_MEMORIES_PER_SCOPE` (e.g., `50000`), and plan `pgvector` (`NEON-MEMORY-DATABASE.md`) once >50k rows. |
| 2 | `app/imports/datasets.py` is **keyword-only** (`ILIKE`/token match) and **not wired into `app/brain/context.py`** | Importing ChatGPT/Claude exports into `dataset_chunks` doesn't automatically surface them in normal chat! | Add `fastembed` vector + RRF search to `dataset_chunks` and pull top-K relevant chunks into `context.py` on every turn (Sprint 29 + Sprint 45). |
| 3 | `app/imports/claude_export.py:28` caps `MAX_ARCHIVE_BYTES = 8 MB` | Real ChatGPT/Claude export zips are often 20–200 MB. | Use Sprint 29 `IMP-01` limits (up to 2 GB uncompressed) and stream-parse `conversations.json` (both Claude flat format and ChatGPT `mapping` tree format). |
| 4 | `app/core/db.py:73` opens a fresh `psycopg.connect(url)` per query (no pool) | Every chat turn makes 5–10 DB queries; over Tailscale/Neon this adds 300–1000ms latency per turn. | Add `psycopg_pool.ConnectionPool` (`OPS-04` in Sprint 21) for `DATABASE_URL` and `MEMORY_DATABASE_URL`. |
| 5 | `app/agent/router.py:83-90` still blocks non-chat intents (`is_supported()`) | Chat appends `_UNSUPPORTED_NOTE` on trading/coding/OS prompts. | Unlock all intents (`BE-FIX-03`) and wire `app/evals/scorecard.py` against your own 10+ questions per domain (`EVL-002`). |

---

## 3. Step-by-Step Kickstart Guide (Tailscale + Lenovo + Exports)

You already have a Tailscale-connected machine (`dhruv-ai` / `100.71.216.94` with Ollama `qwen3:14b`, `qwen3:8b`, `deepseek-r1:8b`, `llama3.2:3b` per `docs/LENOVO-DAY1-RUNBOOK.md`) and EC2 (`jarvis-ec2` / `100.95.0.104`).

### Step 1 — Verify Your Tailscale Dev Node (5 mins, on Mac)
```bash
# 1. Confirm Tailscale connection to your dev machine
tailscale status
ssh dhruv-ai "ollama list && free -h && df -h /"
```
Keep Ollama bound to `127.0.0.1` on the Lenovo and expose it only over Tailscale (`tailscale serve` or SSH tunnel `ssh -L 11434:127.0.0.1:11434 dhruv-ai` for local dev on your Mac).

### Step 2 — Run Jarvis Locally Against Tailscale Ollama + Local Postgres (10 mins)
Using your Tailscale dev box for **private** history extraction means your personal ChatGPT/Claude exports **never leave your private network**:
1. Tunnel Ollama (or point `OLLAMA_BASE_URL` to your Tailscale IP over `tailscale serve`):
   ```bash
   ssh -N -L 11434:127.0.0.1:11434 dhruv-ai
   ```
2. Set in your local `.env`:
   ```dotenv
   OLLAMA_BASE_URL=http://127.0.0.1:11434
   OLLAMA_MODEL=qwen3:14b
   ```
   *(Use `qwen3:8b` if RAM is tight while desktop is running.)*

### Step 3 — Start Importing Your ChatGPT & Claude Exports Safely (Today!)
You can start **right now** with what already exists in `main` (`fdd17bd`), even before Sprint 29 finishes:

1. **Test on a small subset first** (never upload raw 100 MB zips directly to a public endpoint before Sprint 29 `IMP-01` raises the 8 MB limit):
   - **Option A — Dataset Indexer (`POST /api/v1/datasets/import`):** Supports `.zip`, `.json`, `.jsonl`, `.md`, `.txt` up to **64 MB upload / 250 MB expanded**, automatically quarantines secrets (`API keys`, `tokens`), deduplicates by SHA-256, and is 100% reversible (`DELETE /api/v1/datasets/{batch_id}`).
   - **Option B — Claude Export Preview (`POST /api/v1/imports/claude/preview`):** For Claude exports under 8 MB, extracts **only user-authored statements** as reviewable memory candidates (never auto-accepting assistant text as truth).
   - **Option C — Curated Seed Facts (`scripts/import_context_dataset.py`):** Import clean JSONL facts directly into `memory_entries` with provenance.

2. **Build Your Personal Benchmark (`EVL-002` — 30 mins):**
   Write 10–15 real questions per domain (how *you* think, your projects, trading rules, agency style, coding preferences) so Sprint 11's `app/evals/scorecard.py` can grade whether Jarvis actually sounds and reasons like you.

### Step 4 — Cursor Execution Order for the "Digital Twin" Stack
Run these sprints in Cursor in this exact order:
1. **`CURSOR-SPRINT-UI-HAPPY-JOURNEY-FIXES.md`** (fixes chat, memory UI, `is_supported()`, and wires S2/Brain routes).
2. **`CURSOR-SPRINT-45-SECOND-BRAIN-VAULT-AND-MEMORY.md`** (builds `Dhruv-Vault/`, hybrid FTS+vector RRF, Memory v2 with contradiction tracking, and `knowledge_links` graph).
3. **`CURSOR-SPRINT-29-PERSONAL-HISTORY-IMPORT.md`** (full 2 GB ChatGPT + Claude importer, local Ollama extraction via Tailscale, conflict review UI, and `IMP-06` writing-style examples).
4. **`CURSOR-SPRINT-11-DOMAIN-EVALS-AND-SCORECARD.md`** (scorecard against frontier + your domain questions -> **only after this passes**, export `GET /api/v1/dataset/export` + `IMP-06` for LoRA fine-tuning).
