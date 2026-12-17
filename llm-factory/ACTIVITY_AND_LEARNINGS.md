# DHRUV-LLM — Activity Log & Engineering Learnings

Comprehensive record of everything built, tested, learned, and deployed across **Track A (`DhruvScratchLLM`)**, **Track B (`Qwen3.5-9B` Company Brain)**, **Voice Viva**, and **Live Operations**.

---

## 1. Architecture & Pipeline Built (`llm-factory/`)

- **Track A (From-Scratch PyTorch `DhruvScratchLLM`):**
  - Pure-PyTorch Transformer (`RMSNorm`, `RoPE`, `SwiGLU`, `F.scaled_dot_product_attention`, weight tying, cosine LR schedule, gradient accumulation/checkpointing) with custom `16,384`-vocab ByteLevel BPE tokenizer (`dhruv_scratch_tokenizer.json`, `33.77M` params for Nursery–Class 5).
  - Standard-by-standard promotion exam (`scripts/08_track_a_school_exam.py`) requiring `>= 90%` per standard (`Nursery-UKG` through `Class 5`) before unlocking Milestone 2 (`~124M`, Class 6–12 + JEE/NEET + Hindi/Gujarati/Sanskrit).
  - Local Voice Viva engine (`kokoro_onnx` / macOS `say` TTS + `Systran/faster-whisper-base.en` STT in isolated subprocess to avoid OpenMP dual-init crash).
- **Track B (Production One-Man Company Brain — `unsloth/Qwen3.5-9B`):**
  - Personal chat exports + coding agent logs + repo engineering docs scrubbed cleanly (`1,985 -> 1,558` rows in `dhruv_production_clean.jsonl`, `8.45 MB`, `0` Assort mentions, `0` Guardian bot JSONs, `0` Track A curriculum leakage).
  - Stage 2 Teacher (`dhruvparekhdp/dhruv-track-b-teacher` on Kaggle `2× T4`, `Qwen3-32B` 4-bit) → Stage 3 Student QLoRA (`notebooks/Stage3_Colab_Qwen35_9B.ipynb` + `scripts/05_colab_qwen35_finetune.py`) → Stage 4 Examiner (`scripts/06_kaggle_examiner.py`) → HF Space `dhruvdp/dhruv-ai` + local `deploy/Modelfile`.

---

## 2. Track A Progression & Exam Results

| Version | Key Changes | Exam Scope | Score | Key Outcome |
|---|---|---|---:|---|
| **v1 (`epoch_3.pt`)** | Base pretrain + initial SFT on Kaggle `2× T4` | `Nursery-UKG` | `6.3%` | Severe `<|user|>` loop/under-trained SFT; backed up to HF `dhruvdp/dhruv-scratch-v1`. |
| **v2–v4 (`track_a_v2`)** | Progressive `Nursery -> Class 5` SFT + replay + joint polish (`14.6m` on Kaggle) | `30` Qs (`5/std`) | `80.0%` (`480/600`) | `Class 4: 100% PROMOTED`; `Nursery/C2/C3/C5: 80%`, `C1: 60%`. Voice Viva verified `100%` STT clarity on `4/5` Class 2 clips. |
| **v5 (`track_a_v2`)** | Place-value tens+ones rule, decade borrow, positive vs. negative verb contrast, `0` leaks | `30` Qs (`5/std`) | `82.0%` (`492/600`) | `Class 1` jumped `60% -> 80%` (`What is 12 + 15?` hit `20/20` via `10+10=20, 2+5=7` with zero exam leakage); `Class 4: 92% PROMOTED`. |
| **v6 (`track_a_v2`)** | MiniMind-style prompt `loss_mask` (`-100` on prompt+pad), combinatorial copy-attention, `2..12×2..9` tables, HF `CBSE K-5 + ARC-Easy + OpenBookQA + GSM8K + SimpleWiki`, harder `Think & Explain` exam | **`36` Qs (`6/std`) + Stricter Grading** | **`66.5%` (`478.7/720`)** | Hardened anti-rote exam exposed memorization collapse (`N-4/N-6/C2-6/C5-6` defaulted to `Class 4` IPO cycle because concept cards had only `2` templates vs `4+`; `C3-5` learned to copy `Aarav` & `mango saplings` from prompt for the first time). |

---

## 3. Core Technical Learnings

1. **BPE Multi-Digit Token Opacity (`['49']`, `['50']`, `['27']`, `['180']`):**
   - `ByteLevelBPETokenizer` (`16K`) encodes two-digit numbers as single opaque tokens. Tiny (`33.77M`) models struggle unless arithmetic uses **explicit place-value decomposition** (`10+10=20, 2+5=7 -> 27`) and single-digit multiplication tables (`6 * 3 = 18`).
2. **Copy-Attention Requires Combinatorial Variety:**
   - Small fixed lists (`6–12` sentences) cause `33.77M` models to memorize fixed names (`"Maya washes"`, `"Ananya planted 6 tulsi"`) instead of attending to the user's quoted sentence. Procedural `subject × verb × tail` generation (`96+` unique combinations) forces real copy-attention.
3. **Dataset Balance & Template Weighting Matter with `loss_mask`:**
   - When adding prompt `loss_mask` (`-100` on prompt/pad tokens), concepts with fewer phrasing templates (e.g., `2` templates for `N-4`, `N-6`, `C2-6`, `C5-6`) get drowned out by higher-frequency packs (like `Class 4` IPO cycle), causing mode collapse toward high-weight concepts.
4. **Steal the Best of `MiniMind` (`jingyaogong/minimind`) for Milestone 2:**
   - Prompt `loss_mask` (`-100` on `<|user|>`, weighted `<think>`).
   - **GQA (`8Q / 4KV`) + Sparse MoE (`~198M` total / `~64M` active)** so specialized experts handle STEM vs. Humanities vs. Coding without slowing down inference.
   - Native **YaRN** inside `DhruvScratchLLM` RoPE for long Class 6–12 / JEE / NEET passages.
   - **Exam-Failure DPO / ORPO + Verifiable GRPO + `<calc>` Tool-Integrated Reasoning (TIR)** for Milestone 2 math & science.
5. **Track B `Qwen3-32B` Teacher Throughput on Kaggle `2× T4`:**
   - `dhruv-track-b-teacher` ran up to Kaggle's `12`-hour limit (`43,168s`, `KernelWorkerStatus.CANCEL_ACKNOWLEDGED`) generating **`36` traces (`271 KB` `teacher_traces.jsonl`)** at `~11 min/trace` (`max_new_tokens=1536`).
   - Actionable improvement: use a faster `14B` teacher (or tighter `max_new_tokens=512–768`) for bulk syllabus distillation alongside the `1,558` cleaned personal/engineering rows in `dhruv_production_clean.jsonl`.
6. **Inference Model Class Compatibility (`Qwen3.5-9B`):**
   - `unsloth/Qwen3.5-9B` uses `Qwen3_5ForConditionalGeneration` (`model_type: qwen3_5`), which should be guarded in [06_kaggle_examiner.py](file:///Users/dhruv/personal/dhruv-ai/llm-factory/scripts/06_kaggle_examiner.py) and [app.py](file:///Users/dhruv/personal/dhruv-ai/llm-factory/hf-space/app.py) (`AutoModelForImageTextToText` / `AutoModelForCausalLM` fallback).

---

## 4. Infrastructure & Operations

- **EC2 Live Dashboard:** Deployed [dashboard.py](file:///Users/dhruv/personal/dhruv-ai/llm-factory/dashboard.py) on `52.62.37.4` under `systemd` (`dhruv-llm-dashboard.service`) behind `nginx` at `https://52.62.37.4/llm/`.
- **Kaggle Auth Note:** `kaggle auth login` browser OAuth (`~/.kaggle/credentials.json`) expires every ~3 hours; save a permanent `KGAT_...` token in `~/.kaggle/access_token` for uninterrupted unattended polling.
