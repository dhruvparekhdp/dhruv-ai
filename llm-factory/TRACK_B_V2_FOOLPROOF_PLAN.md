# Track B (`Qwen3.5-9B`) v2 — 100% Foolproof Production Plan (Review Draft)

**Goal:** Make `dhruvdp/dhruv-ai-qwen35-9b` behave smoothly like Claude / Gemini / ChatGPT across **personal identity, your projects, coding, NSE/Crypto trading, and agency work** — with **zero** loops, **zero** fake Google Brain/Zomato hallucinations, and **zero** daily quota lockouts — verified **before** deploying to EC2.

---

## 1. Why v1 Fell Short (Exact Root Causes)
1. **Capacity & Epochs:** `r=16, lora_alpha=16` (`0.31%` params) for **`1` epoch** only learned style/domain patterns, not personal facts.
2. **Missing Identity Data:** `personal_identity_qa.jsonl` (`86` rows) was created *after* Stage 3 finished, so **0** explicit identity Q&As were in v1 weights.
3. **Full-Sequence Loss (No Assistant Masking):** `05_colab_qwen35_finetune.py` trained on user tokens too, wasting LoRA capacity.
4. **No Validation Split or Early Stopping:** Risk of overfitting/repeating without a held-out val loss check.
5. **Hosting Bottleneck:** Free HF Spaces ZeroGPU gives only `~3–5` min/day and locked out mid-test.

---

## 2. Complete v2 Dataset Mix (`~2,800+` High-Signal Rows)

| Dataset | Rows | Weight | Purpose |
|---|---|---|---|
| `dhruv_production_clean.jsonl` | `1,889` | `1x` | All exported chats (Cursor, Claude Code, Antigravity, Codex, Gemini, ChatGPT) + `NSE-TRADE`, `crypto-signal-engine`, `dhruv-ai` code/git/docs |
| `teacher_traces.jsonl` | `296` | `1x` | `Qwen3-14B` + `Qwen3-32B` deep `<think>` reasoning traces |
| `personal_identity_qa.jsonl` (expanded) | `~150` | **`3x` (`~450`)** | Explicit Q&As for Dhruv's bio (VoloFin, NSEIT, Mumbai, B.Sc. CS, M.M.S.), `dhruvparekh.in`, Saloni Collection, Sthira Works, `dhruv-ai`, `NSE-TRADE`, `crypto-signal-engine`, **plus anti-hallucination pairs** |
| General Chat & Reasoning Anchors (`SmolTalk` / clean multi-turn) | `~200` | `1x` | Keeps ChatGPT/Claude-level conversational smoothness and prevents looping |

---

## 3. Foolproof Stage 3 `v2` Training Config (`05_colab_qwen35_finetune.py` Upgrade)
1. **LoRA Capacity Upgrade:** `r=32`, `lora_alpha=64`, `lora_dropout=0.05` across all attention + MLP projections (`q, k, v, o, gate, up, down`).
2. **Assistant-Only Loss Masking:** Use Unsloth's `train_on_responses_only` (`<|im_start|>user\n` / `<|im_start|>assistant\n`) so 100% of LoRA capacity learns accurate answers, not user prompts.
3. **Max-Quality Training Schedule with Safety Guard:**
   - **95% Train / 5% Validation split** (`seed=3407`).
   - **`3` full epochs** (`lr=1.5e-4`, `cosine` schedule, `warmup_ratio=0.06`, `weight_decay=0.02`, `max_seq_length=2048`).
   - **Eval every 50 steps + `load_best_model_at_end=True`** on `eval_loss` — trains to maximum useful capacity and automatically keeps the best checkpoint before any repetition/overfitting.
4. **Export BOTH:**
   - Merged 16-bit HF weights → `dhruvdp/dhruv-ai-qwen35-9b`
   - Quantized **GGUF (`Q4_K_M`, `~5.5 GB`)** → `dhruvdp/dhruv-ai-qwen35-9b-GGUF` (so you can also run it locally on Mac via Ollama anytime!)

---

## 4. Mandatory 15-Prompt Pre-Deploy Gate (Must Pass in Colab BEFORE Deploy)
Before pushing to EC2, run all 15 prompts directly on the trained `v2` model:
- **Personal & Projects (5):** `who is dhruv parekh?`, `what projects are on dhruv-ai?`, `what is dhruvparekh.in?`, `what is Saloni Collection and Sthira Works?`, `what is my current role and target?` (Must be 100% accurate; **0** Google Brain / Zomato hallucinations)
- **General & Math (4):** `120 + 15`, `10+20+30-55+66`, `who is mahatma gandhi?`, `tell me a-z complete`
- **Coding, Trading & Agency (6):** FastAPI + SQLAlchemy 2.0, `pytest.raises`, NSE MIS/CNC daily loss guard, SEBI/RBI policy, Crypto 2:1 R:R `validate_swing_rr`, WhatsApp AI audit JSON

---

## 5. Permanent Hosting Options (Eliminate ZeroGPU Lockouts)
1. **Option A — Local Mac Ollama (`$0/mo`, Zero Quota):** Run `dhruv-ai-qwen35-9b-GGUF` (`Q4_K_M`) in Ollama on your Mac (or expose via Tailscale/Cloudflare Tunnel to EC2 `OllamaEngine`).
2. **Option B — HF PRO (`$9/mo`):** Keep exact `dhruvdp/dhruv-ai` HF Space with `40 min/day` ZeroGPU quota.
3. **Option C — Dedicated GPU Endpoint (`~$0.20–$0.35/hr`):** `vLLM` / Ollama on RunPod/Vast.ai connected via `OpenAICompatibleEngine` in `dhruv-ai`.

*(Groq / Gemini remain strictly last-resort fallback if the primary `Qwen3.5-9B` endpoint is unreachable.)*
