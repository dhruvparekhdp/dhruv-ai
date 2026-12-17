---
title: Dhruv AI Brain
emoji: 🧠
colorFrom: blue
colorTo: indigo
sdk: gradio
sdk_version: 6.33.1
app_file: app.py
short_description: Private ZeroGPU Qwen3 brain for Dhruv AI Company
python_version: "3.12"
startup_duration_timeout: 1h
---

# Dhruv AI Brain (Private Space)

Private ZeroGPU Space for **Dhruv's One-Man AI Company** (`dhruv-ai`, `NSE-TRADE`, `crypto-signal-engine`).

- Defaults to `Qwen/Qwen3-8B` (4-bit NF4 via `bitsandbytes`) with `<think>` reasoning.
- Set the Space variable `MODEL_ID` to `dhruvdp/dhruv-ai-qwen35-9b` once Stage 3 fine-tuning finishes to switch seamlessly to your custom fine-tuned weights.
- Exposes both a Gradio UI and MCP / REST API (`/gradio_api/call/generate`).
