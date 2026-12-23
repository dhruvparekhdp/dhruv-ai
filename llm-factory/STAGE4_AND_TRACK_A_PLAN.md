# Dhruv-AI Master Remediation & Next-Release Plan (Review Draft)

This plan covers the exact fixes for **Track A (`DhruvScratchLLM`)** — specifically fixing basic communication skills (`hi`, `wassup`, `what is your name`) alongside Nursery–Class 5 academics — and **Track B (`dhruv-ai` / Jarvis `Qwen3.5-9B`)**.

---

## Part A: Track A v8 — Fixing Basic Communication Skills + Reasoning (`64M–124M` Scratch)

### 1. Why Track A v7 (`33.77M`) Failed `hi`, `wassup`, `what is your name`
- **Tiny pretraining corpus:** `scratch_corpus.txt` was only **`6.5 KB`** (not enough English grammar, greetings, or conversational fluency).
- **114-epoch SFT overfitting:** Repeating `~300–500` academic Q&A templates `114` times forced the model to map *every* unseen input (`hi` → `4 * 2 = 4`, `wassup` → `A kind friend...`, `what is your name` → `14 comes right before 194`) to the closest memorized math/NCERT template.
- **No conversational dialogue data:** Zero everyday multi-turn greetings, introductions, or polite etiquette pairs were in the training mix.

### 2. New Track A v8 Dataset Mix (Pretrain + SFT)

#### Phase 1 — Clean English Pretraining (`~200M–300M` tokens on Kaggle P100/T4 x2)
| Source (Verified on HF) | Purpose | Target Share |
|---|---|---|
| `roneneldan/TinyStories` | Clean Nursery–Class 5 English grammar, vocabulary, narrative coherence | 60% |
| `HuggingFaceTB/smoltalk` (prose/dialogue subset) | Modern conversational English & natural Q&A phrasing | 25% |
| NCERT / Nursery–Class 5 clean prose + `scratch_corpus` | School concepts (plants, water cycle, India/Gandhi, safety) | 15% |

#### Phase 2 — Balanced Conversational + Academic SFT (`2–3` epochs max, NO 114-epoch memorization)
| Dataset | Rows | Purpose |
|---|---|---|
| `li2017dailydialog/daily_dialog` (verified on HF) | `~13,000` dialogues | Natural greetings (`hi`, `wassup`, `how are you`), small talk, polite turn-taking |
| `llm-factory/data/processed/track_a_comm_skills.jsonl` (generated via `12_track_a_comm_dataset.py`) | `80+` (expandable to `500+`) | Direct identity (`what is your name` → `DhruvScratchLLM`), polite school etiquette, `A–Z`, Gandhi, `120+15` |
| `HuggingFaceTB/smoltalk` (sampled conversational subset) | `~20,000` turns | General instruction following & conversational coherence |
| Procedural `<think>` Math & BODMAS Generator | `50,000–100,000` | Programmatic 1–4 digit `+`, `-`, `*`, `/` and multi-term chains (`10+20+30-55+66`) |
| Nursery–Class 5 NCERT / Phonics / Grammar Q&A | `~2,000` | Core school syllabus without template repetition |

### 3. Track A v8 Model & Training Recipe
- **Architecture:** Scale from `33.77M` to **`~85M` params** (`d_model=640`, `n_layers=12`, `n_heads=10`, `vocab_size=16,384` BPE trained on TinyStories + DailyDialog + NCERT).
- **Stage 1 (Pretrain):** `1` pass over `~200M` tokens (`cosine` LR `3e-4`, `bf16`/`fp16` on Kaggle `T4 x2`), saving `pretrained_base.pt`.
- **Stage 2 (SFT):** `2–3` epochs max (`lr=5e-5`, early stopping on held-out val loss) on the balanced `~85K` SFT mix.
- **Stage 3 (Unseen Exam Gate — must score `>= 90%` before EC2 deploy):**
  - **Communication Test:** `hi`, `hello`, `wassup`, `how are you`, `what is your name`, `who made you`, `thank you`, `bye`.
  - **Arithmetic & Sequence Test:** `120 + 15`, `10+20+30-55+66`, `a,b,c,?,e`, `A-Z` in order.
  - **Nursery–Class 5 Theory + Voice Viva:** Kokoro TTS + Whisper STT (`>= 90%`).

---

## Part B: Track B (`dhruv-ai` / Jarvis `Qwen3.5-9B`) — `v2` Refinement Plan

1. **Current Live State on EC2 (`https://52.62.37.4/jarvis/`):**
   - `TrackBEngine` (`dhruvdp/dhruv-ai-qwen35-9b` on HF Spaces) + `Groq -> Echo` fallback + `80` Neon Postgres memory entries are live.
2. **Planned `v2` Fixes (after your testing):**
   - **Stage 3 `v2` LoRA Fine-Tune (Colab):** Combine `dhruv_production_clean.jsonl` (`1,889` rows) + `teacher_traces.jsonl` (`296` rows) + `personal_identity_qa.jsonl` (`86` rows, already uploaded to `dhruvdp/dhruv-llm-data`, expanded with any corrections you note during testing) and train **`2–3` epochs** so your exact bio (Senior full-stack engineer at VoloFin, NSEIT NSEIndia.com revamp, Saloni Collection, Sthira Works, `dhruv-ai`, `NSE-TRADE`, `crypto-signal-engine`) is accurate in-weights without embellishment.
   - **Memory Retrieval Tuning in `dhruv-ai`:** Ensure `store.pack(...)` surfaces top personal identity memories on open-ended queries (`who is dhruv`, `what recent data on dhruv-ai`) so `TrackBEngine` always has exact context.
   - **Stage 4 Examiner Fix (`06_kaggle_examiner.py`):** Disable `<think>` on the `Qwen3-14B` grader (`enable_thinking=False`) and raise student `max_new_tokens` to `1024` so all 10 Board Exam questions get clean JSON grades (fixing the 4 false `5/10` fallbacks).
   - **EC2 TLS Cert Auto-Renewal:** Switch `52.62.37.4` certbot renewal from `--nginx` to `--webroot` (or attach a domain/DuckDNS) before **Dec 24, 2026 23:29 UTC**.

---

## Part C: Execution Order (Awaiting Your Review)
1. You finish testing `https://52.62.37.4/jarvis/` and `https://52.62.37.4/track-a/` and share any extra fixes.
2. We build & push the full **Track A v8** dataset + Kaggle pretrain/SFT script (`85M` + TinyStories + DailyDialog + SmolTalk + `track_a_comm_skills.jsonl` + procedural math).
3. We run **Track B `v2`** (Colab 2–3 epochs with `personal_identity_qa.jsonl`) + clean **Stage 4** re-grade + EC2 cert renewal.
