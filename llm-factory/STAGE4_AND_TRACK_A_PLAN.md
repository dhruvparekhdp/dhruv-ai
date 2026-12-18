# Dhruv-AI Deployment, Stage 4 Evaluation & Track A Remediation Plan

## 1. Track B (`dhruvdp/dhruv-ai-qwen35-9b`) Live Deployment

### Hugging Face Space (`dhruvdp/dhruv-ai`)
- **Status:** `RUNNING` on `zero-a10g` GPU (`MODEL_ID=dhruvdp/dhruv-ai-qwen35-9b`).
- **Live Inference Test Results (via `gradio_client` `/generate`):**
  - `120 + 15` -> **`135`** (`<think>` step-by-step addition, `31.51s` cold start)
  - `10+20+30-55+66` -> **`71`** (`10+20=30`, `30+30=60`, `60-55=5`, `5+66=71`, `6.71s`)
  - `who is mahatma gandhi?` -> Accurate biography (`Mohandas Karamchand Gandhi, 2 October 1869 – 30 January 1948`, `14.68s`)
  - `a,b,c,?, e complete the sentence` -> **`d`** (`7.79s`)
  - `tell me a-z complete in sequence` -> Complete **A–Z** (`1` to `26`, `6.92s`)
  - `FastAPI + NSE trading Risk:Reward` -> Correct long-trade formula (`Risk = (Entry - StopLoss) * qty`, `Reward = (Target - Entry) * qty`, `Ratio = Reward / Risk`, `17.74s`)

### `dhruv-ai` App Integration (`app/agent/engines.py`, `app/api/chat.py`, `app/static/`)
- **Primary + Fallback Chain:** Added `TrackBEngine` (`TRACK_B`, enabled when `DHRUV_TRACK_B_SPACE` is set, configured in `.env` as `dhruvdp/dhruv-ai`). `EngineRouter` tries `TrackBEngine` first on normal chat turns (and automatically falls back to `Groq -> Gemini -> Ollama -> Echo` on any Space error, quota limit, or native tool-calling turn).
- **Gemini-style Chat History:**
  - `GET /api/v1/sessions` returns recent chat threads (`session_id`, `title`, `turn_count`, `last_active`).
  - `GET /api/v1/session/{session_id}/turns` loads full turn history for any saved session.
  - UI (`app/static/index.html`, `app/static/app.js`) now includes a **Recent chats…** selector and **+ New Chat** button.

---

## 2. Why Track A v7 (`33.77M` Scratch) Failed Those 5 Prompts

On EC2 (`https://52.62.37.4/llm/`), `DhruvScratchLLM` (`33.77M` parameters trained from scratch on Nursery–Class 5) produced:
- `120 + 15` -> `20 + 15 = 35` (dropped the hundreds digit `1`)
- `10+20+30-55+66` -> `11 * 5 = 55`
- `who is mahatma gandhi?` -> cotton/wool answer
- `a,b,c,?, e complete the sentence` -> states of matter
- `tell me a-z complete in sequence` -> primary colors

**Root Causes:**
1. **Severe SFT Overfitting (`114` epochs on `~300–500` template Q&A pairs):** The model memorized fixed answer templates (cotton/wool, states of matter, primary colors) and mapped unfamiliar prompts to the nearest memorized template rather than generalizing.
2. **Insufficient Pretraining & Capacity (`33.77M` params):** At `33.77M`, a randomly initialized model lacks the capacity to retain both broad world knowledge (Mahatma Gandhi, full alphabet) and multi-step arithmetic generalization unless pretrained on hundreds of millions of clean tokens.
3. **Out-of-Distribution Arithmetic:** Training arithmetic only on 1–2 digit templates caused `120 + 15` to truncate to `20 + 15 = 35` and multi-operator expressions (`10+20+30-55+66`) to collapse to a memorized multiplication pair (`11 * 5 = 55`).

---

## 3. Stage 4 Board Exam (`dhruvparekhdp/dhruv-track-b-examiner`)

- **Pushed:** `dhruvparekhdp/dhruv-track-b-examiner` (`scripts/06_kaggle_examiner.py` + `dhruv_llm_data` updated).
- **Current Blocker:** First run errored at `UserSecretsClient().get_secret("HF_TOKEN")` (`HTTP Error 400: Bad Request`) because the `HF_TOKEN` Kaggle Secret is not yet attached to this new notebook.
- **Action Needed:** Open `https://www.kaggle.com/code/dhruvparekhdp/dhruv-track-b-examiner/edit`, click **Add-ons -> Secrets -> check `HF_TOKEN`**, and click **Save & Run All** (with GPU T4 x2 + Internet enabled). It will grade `dhruvdp/dhruv-ai-qwen35-9b` against `unsloth/Qwen3-14B-bnb-4bit` across the 10-question Board Exam (including `120 + 15`, `10+20+30-55+66`, Mahatma Gandhi, FastAPI, NSE Risk:Reward, and personal context) and output `/kaggle/working/stage4_exam/exam_report.json`.

---

## 4. Detailed Remediation Plan for Track A (When Revisited)

1. **Scale Base Capacity (`64M–124M` params):** Increase `d_model`, `n_layers`, and `n_heads` to `64M–124M` so world facts and procedural reasoning do not collide.
2. **Clean Pretraining First:** Pretrain on a clean `200M–500M` token corpus (FineWeb-Edu / Cosmopedia / NCERT Nursery–Class 5 prose) *before* any Q&A SFT.
3. **Procedural Arithmetic Generator (`100K+` examples):** Generate programmatic step-by-step `<think>` traces for 1–4 digit addition, subtraction, multiplication, division, and 3–5 term BODMAS chains (`10+20+30-55+66`) so numbers are computed rather than memorized.
4. **Low-Epoch Diverse SFT (`2–3` epochs max):** Mix general instructions, alphabet/sequence completion, and Nursery–Class 5 NCERT Q&A with early stopping on held-out validation loss (never `100+` epochs).
5. **Strict Unseen Eval Gate:** Require `>= 90%` on unseen prompts (like `120 + 15`, multi-step arithmetic, unseen GK) before promoting to EC2.
