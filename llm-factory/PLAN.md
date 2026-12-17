# DHRUV-LLM: Master Blueprint & Execution Plan

> **Architecture Goal:** Build a two-track AI system for **Dhruv's One-Man AI Company** (`dhruv-ai`, `crypto-signal-engine`, `NSE-TRADE`) using **100% free GPU compute** (Kaggle `2× T4` 30 GB VRAM + Google Colab `T4` 15 GB VRAM) and zero paid APIs.
> - **Track A (DIY Pure-PyTorch Scratch Model):** Build `DhruvScratchLLM` (~45M parameters) from **zero KB** (custom BPE tokenizer + pure `nn.Module` Transformer) trained on an **Indian ICSE Nursery-to-Class-5 + Maharashtra Balbharati Marathi + Dictionary/Encyclopedia** curriculum with `<think>` reasoning.
> - **Track B (Production One-Man Company Model):** Fine-tune **Qwen3.5-9B** (with 262K native / 1M YaRN context) via a **4-Stage Kaggle 32B Syllabus -> Teacher -> Colab Student -> Examiner Loop** using Gemini, Claude, ChatGPT exports, GitHub codebases, and trading logs.

---

## 1. Repository Layout (`dhruv-ai/llm-factory/`)

```text
dhruv-ai/llm-factory/
├── PLAN.md                              # Master execution blueprint
├── .gitignore                           # Keeps raw exports, checkpoints, GGUFs out of Git
├── data/
│   ├── raw/                             # Takeout MyActivity.html, claude/chatgpt JSONs, eBalbharati PDFs
│   └── processed/                       # Generated JSONL, corpus.txt, tokenizer, checkpoints
├── scripts/
│   ├── 01_parse_personal_exports.py     # Merges Gemini, Claude, ChatGPT & Git commits into ShareGPT JSONL
│   ├── 02_kaggle_curriculum_gen.py      # Kaggle 2× T4 (Qwen3-32B): Syllabus Writer + Teacher (<think> traces)
│   ├── 03_scratch_tokenizer.py          # Builds scratch_corpus.txt + 16K English/Marathi BPE tokenizer
│   ├── 04_scratch_transformer.py        # Pure PyTorch DhruvScratchLLM (RMSNorm, RoPE, SwiGLU) + trainer
│   ├── 05_colab_qwen35_finetune.py      # Unsloth QLoRA fine-tuning for Qwen3.5-9B + GGUF / HF export
│   └── 06_kaggle_examiner.py            # Automated AST/JSON + Qwen3-32B Board Exam & remediation loop
└── deploy/
    └── Modelfile                        # Ollama 131K–1M YaRN context configuration for Debian i5 laptop
```

---

## 2. Data Collection Checklist (Local Laptop)

### A. Personal AI Exports (Zero Noise)
- **Google Takeout (Gemini Only):** `takeout.google.com` -> Deselect all -> **My Activity** -> **All activity data included** -> Deselect all -> **Gemini Apps** -> place `MyActivity.html` (or `.json`) in `data/raw/`.
- **Claude & ChatGPT Exports:** Place `claude_conversations.json` and `chatgpt_conversations.json` (or `.zip` archives) in `data/raw/`.
- **GitHub Repos (`dhruv-ai`, `NSE-TRADE`, `crypto-signal-engine`):** Kept cloned alongside `dhruv-ai` so `01_parse_personal_exports.py` extracts clean `git log -p` diffs and `CLAUDE.md` / `AGENTS.md` / `SYSTEM_CONTEXT.md` rules.
- **Privacy Rule:** Never bake raw Gmail receipts, passwords, bank records, Aadhaar/PAN, or private client briefs into model weights. Keep personal facts inside `dhruv-ai`'s local Postgres RAG.

### B. Free Indian ICSE + Maharashtra Marathi + Reference Sources (Track A)
- **Maharashtra Balbharati (Std 1–5 Marathi):** Official PDFs from `cart.ebalbharati.in` placed in `data/raw/balbharati/`.
- **ICSE Preschool–Class 5 Syllabus:** `cisce.org` curriculum scope (English, Math, EVS, History, Geography, Civics, General Science, Computer Studies, Drawing/Arts, Music, Moral Science).
- **Dictionary & Encyclopedia:** Pulled in Python via Hugging Face `datasets` (`wikimedia/wikipedia` `20231101.simple` + `20231101.mr`).

---

## 3. Track A: Pure-PyTorch Scratch DIY (`DhruvScratchLLM`)

| Stage | Subjects Covered | Reference Grounding |
|---|---|---|
| **Nursery – UKG** | English Alphabet & Phonics, Counting 1–100, Colors/Shapes, Moral Science, Marathi Swar & Vyanjan (अ–अः, क–ज्ञ) | Basic Wiktionary nouns + Balbharati Std 1 vocabulary |
| **Class 1 & 2** | English Grammar & Stories, Math (2-digit ops, clock, INR), EVS, Balbharati Marathi poems, Drawing, Music | Simple English Wikipedia + Marathi Wikipedia short articles |
| **Class 3 – 5** | History, Geography, Civics, Science, Computer Studies, Drawing & Music (Warli, Swar Sa–Ni, Taal), Moral Science | Simple Wikipedia + Marathi Wikipedia + eBalbharati Std 3–5 |

---

## 4. Track B: One-Man AI Company Brain (`Qwen3.5-9B` + 1M Context)

1. **Stage 1 — Syllabus Writer (Kaggle 2× T4, Qwen3-32B 4-bit):**
   - 30% Python 3.12 / FastAPI / async SQLAlchemy / pytest / ruff / mypy
   - 25% `dhruv-ai` Agency Studio (marketing funnels, SEO, vault synthesis, Hinglish/Gujarati/Marathi)
   - 20% `crypto-signal-engine` (order-book wall vetoes, 4h/8h swing validation, 2:1 R:R cost-floor checks)
   - 15% `NSE-TRADE` (Angel One MIS/CNC setups, Indian RSS filtering, RBI/SEBI context)
   - 10% General `<think>` reasoning replay
2. **Stage 2 — Teacher (Kaggle 2× T4, Qwen3-32B):** Injects `<think>...</think>` traces into `teacher_traces.jsonl`.
3. **Stage 3 — Student Fine-Tuning (Google Colab T4, `unsloth/Qwen3.5-9B`):** 4-bit QLoRA (`r=16`, `max_seq_length=4096`, 2 epochs), checkpoints to Google Drive every 50 steps, exports `Q4_K_M.gguf` + HF `merged_16bit`.
4. **Stage 4 — Examiner & Remediation Loop (Kaggle 2× T4, `Qwen3-32B` + `ast.parse`):** Grades 50–100 unseen exam prompts; any topic `< 8/10` loops back into Stage 1.

---

## 5. Execution Timeline & Milestones

- [ ] **Phase 1 (30 mins — Local):** Export Gemini `MyActivity.html` + Claude/ChatGPT JSONs; run `01_parse_personal_exports.py`.
- [ ] **Phase 2 (3–5 hrs — Kaggle 2× T4):** Run Track A `03_scratch_tokenizer.py` & `04_scratch_transformer.py` on ICSE Nursery–Class 5 + Marathi + Wikipedia.
- [ ] **Phase 3 (3 hrs — Kaggle 2× T4):** Run `02_kaggle_curriculum_gen.py` (`Qwen3-32B`) to distill personal exports, repo commits, and trading rules into `teacher_traces.jsonl`.
- [ ] **Phase 4 (2 hrs — Colab T4):** Run `05_colab_qwen35_finetune.py` to fine-tune `unsloth/Qwen3.5-9B` and export `Q4_K_M.gguf` + HF weights.
- [ ] **Phase 5 (1 hr — Kaggle 2× T4 + Local):** Run `06_kaggle_examiner.py` report card, load `dhruv-ai` into Ollama on Debian laptop, and wire `HF_BASE_URL` into `crypto-signal-engine` and `NSE-TRADE`.
