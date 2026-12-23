# Track A (Scratch LLM) & Track B (Qwen3.5-9B) — Complete Engineering & Learning Plan

> **Model Clarification (`Qwen3.5-9B` vs `Qwen3-14B`):**
> - **Deployed `dhruv-ai` Brain (Student):** **`Qwen3.5-9B`** (`dhruvdp/dhruv-ai-qwen35-9b` on Hugging Face & `dhruvdp/dhruv-ai` Space, fine-tuned in Colab Stage 3 from `unsloth/Qwen3.5-9B`).
> - **Stage 4 Examiner Only (Judge):** `unsloth/Qwen3-14B-bnb-4bit` was **only** used inside Kaggle (`06_kaggle_examiner.py`) to grade `Qwen3.5-9B`'s 10-question exam. It is **not** deployed in `dhruv-ai`.

---

## Why Track A v7 Failed Basic `hi` / `wassup` / `what is your name` (Code-Level Diagnosis)

Looking directly at `llm-factory/scripts/09_track_a_v2_refinement.py` and `llm-factory/dashboard.py`, the failure was **not just missing data** — 5 foundational LLM pipeline issues caused it:

1. **Catastrophic Forgetting in the Training Loop (`09_track_a_v2_refinement.py` lines 1456–1505):**
   - `comm_qa` (basic dialogue/greetings) ran **only once** in Phase 0b (`epochs=1`), and then **zero** communication examples were replayed during 6 standards × up to 4 rounds × 4 epochs + 6 Joint Mastery rounds (`~100+` epochs of pure math/NCERT Q&A). The academic SFT completely overwrote Phase 0b.
2. **Weak Tokenizer (`6.5 KB` corpus):**
   - Training BPE on a tiny text corpus produced broken subwords (`Computeute`, `aste`, `pl`).
3. **Stateless, Single-Format Prompt Processing (`dashboard.py` line 536):**
   - No `<|system|>` role, no multi-turn conversation history, and every prompt (even `"hi"`) forced the model down the same `<think>` math/NCERT pathway — causing `"hi"` to output `Computeute times times:: 2 * * = 4`.
4. **Sequential Overfitting Instead of Unified Mixed SFT:**
   - Training `100+` epochs on small Q&A templates memorized fixed answers instead of learning general language + reasoning.
5. **No Pretrain/SFT Boundary or Unseen Validation Gate:**
   - Validation was only run on the same closed standard packs rather than unseen conversational + math + general knowledge prompts.

---

## The 6-Layer Track A Rebuild Plan (Learn & Build Properly From Scratch)

Each layer below will be built as a clean, testable module so you can inspect and understand how every real LLM works end-to-end:

### Layer 1: Tokenizer & Atomic Special Tokens (`track_a_tokenizer.py`)
- **What we build:** Train a **16,384-token ByteLevel BPE** tokenizer on a real `~50MB+` text sample (`TinyStories` + `DailyDialog` + `NCERT` + Python/Math).
- **Special tokens (atomic, never split into subwords):**
  - `<|pad|>`, `<|bos|>`, `<|eos|>`, `<|system|>`, `<|user|>`, `<|assistant|>`, `<|end|>`, `<think>`, `</think>`
- **Verification test:** Print token IDs and round-trip `encode -> decode` on `"hi"`, `"wassup"`, `"120 + 15"`, and `"<|user|>hi<|end|>\n<|assistant|>"` to prove special tokens map to single IDs and common words aren't shredded.

### Layer 2: Prompt Processor & Multi-Turn Chat Template (`track_a_prompt.py`)
- **Single source of truth** shared by **both** training and EC2 inference (`dashboard.py`):
  - **System block:** `<|system|>You are DhruvScratchLLM, a helpful AI learning assistant.<|end|>`
  - **Multi-turn history:** Keeps the last `N` turns (`<|user|>...<|end|>\n<|assistant|>...<|end|>`) within `max_seq_len=512`.
  - **Input normalization:** Strips extra whitespace, handles case variations (`hi`, `Hi!`, `HI`), and preserves math symbols (`10+20+30-55+66`).
  - **Two response modes learned cleanly in SFT:**
    - *Direct mode* (greetings, small talk, simple facts like `"hi"`, `"wassup"`, `"what is your name"`): replies naturally **without** forcing a fake `<think>` math trace.
    - *Reasoning mode* (math, logic, science "why" questions): outputs `<think>step-by-step</think>\nFinal Answer`.

### Layer 3: Architecture & Loss Masking (`04_scratch_transformer.py` + `track_a_sft.py`)
- **Scale model cleanly:** `~85M` params (`dim=640`, `n_layers=12`, `n_heads=10`, `hidden_dim=1792`, `max_seq_len=512`, RMSNorm + RoPE + SwiGLU + tied/untied embeddings).
- **Exact SFT Loss Masking (`-100`):**
  - Mask `<|system|>`, `<|user|>`, `<|end|>`, and `<|pad|>` tokens with `-100` so cross-entropy loss **only** trains on `<|assistant|>`'s reply + its closing `<|end|>`.
  - **Visual verification unit test:** Print `(input_token -> target_token | loss_active?)` for `"hi"` and `"what is 120 + 15"` before running GPU training.

### Layer 4: Stage 1 — Clean Pretraining (`~200M–300M` Tokens)
- **Data:** `roneneldan/TinyStories` (60%) + `HuggingFaceTB/smoltalk` prose (25%) + NCERT Nursery–Class 5 / SimpleWiki prose (15%).
- **Goal:** Teach English grammar, sentence structure, vocabulary, and general knowledge *before* any Q&A formatting.
- **Check:** After Stage 1, test raw text completion (`"Once upon a time..."`, `"Mahatma Gandhi was..."`) — it should produce fluent English!

### Layer 5: Stage 2 — Unified Mixed SFT (`2–3` Epochs Max, Zero Forgetting)
- **Mix ALL skills together in every epoch (shuffled, never sequential overwrite):**
  - `25%` **Communication & Dialogue:** `li2017dailydialog/daily_dialog` (`~13K` dialogues) + `track_a_comm_skills.jsonl` (greetings, `hi`/`wassup`/`what is your name`, polite etiquette) + `SmolTalk` casual turns.
  - `45%` **Procedural Reasoning & Math:** Programmatically generated 1–4 digit `+`, `-`, `*`, `/` and 3–5 term BODMAS chains (`50K–80K` examples) with exact `<think>` steps.
  - `30%` **Nursery–Class 5 Academics:** NCERT/CBSE K-5, phonics, grammar, science, GK (`~5K` clean pairs).
- **Hyperparameters:** `2–3` epochs max, `lr=5e-5` cosine decay, `weight_decay=0.1`, **held-out validation loss** checked every 250 steps (stop if val loss rises!).

### Layer 6: Inference Engine & Unseen Eval Gate (`dashboard.py` + `track_a_eval.py`)
- **Proper Decoding:**
  - Verify `stop_token_ids` contains exact `<|end|>` and `<|eos|>` IDs.
  - Low-temp (`0.1`) for math/facts; balanced (`0.35`, `top_p=0.9`) for casual conversation.
  - Strip any incomplete trailing tags cleanly.
- **3-Part Unseen Exam Gate (`>= 90%` required before EC2 deploy):**
  1. **Communication (`hi`, `wassup`, `how are you`, `what is your name`, `thank you`, `bye`)**
  2. **Unseen Math & Sequences (`120 + 15`, `10+20+30-55+66`, `a,b,c,?,e`, `A–Z`)**
  3. **Nursery–Class 5 Academics + Kokoro/Whisper Voice Viva**

---

## Track B (`dhruv-ai` / Jarvis `Qwen3.5-9B`) Parallel Summary
- **Currently live on EC2 (`https://52.62.37.4/jarvis/`):** `Qwen3.5-9B` (`dhruvdp/dhruv-ai-qwen35-9b`) + `Groq -> Echo` fallback + `80` seeded Neon Postgres memories.
- **Planned after your testing:** Stage 3 `v2` LoRA (`2–3` epochs with `personal_identity_qa.jsonl` + your test fixes), Stage 4 clean re-grade (`enable_thinking=False` on `Qwen3-14B` judge), and EC2 TLS cert renewal before **Dec 24**.
