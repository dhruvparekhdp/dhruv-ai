"""Private ZeroGPU Gradio + MCP Space for Dhruv's One-Man AI Company."""

from __future__ import annotations

import os
import time

import gradio as gr
import spaces  # Must be imported before torch / transformers
import torch
from transformers import AutoConfig, AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

MODEL_ID = os.environ.get("MODEL_ID", "Qwen/Qwen3-8B")
HF_TOKEN = os.environ.get("HF_TOKEN") or None

DEFAULT_SYSTEM_PROMPT = (
    "You are Dhruv's personal AI company brain across Python 3.12/FastAPI engineering, "
    "NSE/Crypto trading risk gates, digital marketing funnels, and vault research. "
    "Be concise, verify constraints, and never fabricate values."
)

bnb_config = BitsAndBytesConfig(
    load_in_4bit=True,
    bnb_4bit_quant_type="nf4",
    bnb_4bit_use_double_quant=True,
    bnb_4bit_compute_dtype=torch.bfloat16,
)

cfg = AutoConfig.from_pretrained(MODEL_ID, token=HF_TOKEN)
archs = " ".join(getattr(cfg, "architectures", None) or [])
model_cls = AutoModelForCausalLM
if getattr(cfg, "model_type", "") == "qwen3_5" or "ConditionalGeneration" in archs:
    try:
        from transformers import AutoModelForImageTextToText

        model_cls = AutoModelForImageTextToText
    except ImportError:
        pass

tokenizer = AutoTokenizer.from_pretrained(MODEL_ID, token=HF_TOKEN)
model = model_cls.from_pretrained(
    MODEL_ID,
    quantization_config=bnb_config,
    device_map="cuda",
    dtype=torch.bfloat16,
    token=HF_TOKEN,
).eval()


@spaces.GPU(duration=90)
def generate_reply(
    prompt: str,
    system_prompt: str = DEFAULT_SYSTEM_PROMPT,
    enable_thinking: bool = True,
    max_new_tokens: int = 768,
    temperature: float = 0.3,
) -> tuple[str, str]:
    """Generate a response from Dhruv's AI Brain with optional <think> reasoning.

    Args:
        prompt: User request or engineering/trading prompt.
        system_prompt: System instructions guiding model behavior.
        enable_thinking: Whether Qwen3 thinking mode (<think>...</think>) is enabled.
        max_new_tokens: Maximum tokens to generate.
        temperature: Sampling temperature (0.0 for deterministic output).

    Returns:
        Tuple of (generated_reply, latency_status).
    """
    t0 = time.perf_counter()
    messages = [
        {"role": "system", "content": system_prompt.strip() or DEFAULT_SYSTEM_PROMPT},
        {"role": "user", "content": prompt.strip()},
    ]
    template_kwargs: dict[str, object] = {
        "tokenize": False,
        "add_generation_prompt": True,
    }
    try:
        text = tokenizer.apply_chat_template(
            messages,
            enable_thinking=enable_thinking,
            **template_kwargs,
        )
    except TypeError:
        text = tokenizer.apply_chat_template(messages, **template_kwargs)

    inputs = tokenizer(text, return_tensors="pt").to("cuda")
    do_sample = temperature > 0.0
    gen_kwargs: dict[str, object] = {
        "max_new_tokens": int(max_new_tokens),
        "do_sample": do_sample,
        "pad_token_id": tokenizer.eos_token_id,
    }
    if do_sample:
        gen_kwargs["temperature"] = float(temperature)
        gen_kwargs["top_p"] = 0.9

    with torch.no_grad():
        output_ids = model.generate(**inputs, **gen_kwargs)

    new_tokens = output_ids[0][inputs["input_ids"].shape[1] :]
    reply = tokenizer.decode(new_tokens, skip_special_tokens=True).strip()
    elapsed = time.perf_counter() - t0
    status = f"Model: `{MODEL_ID}` | Latency: `{elapsed:.2f}s` | New tokens: `{len(new_tokens)}`"
    return reply, status


CSS = """
#col-container { max-width: 1050px; margin: 0 auto; }
.dark .gradio-container { color: var(--body-text-color); }
"""

with gr.Blocks(theme=gr.themes.Citrus(), css=CSS, elem_id="col-container") as demo:
    gr.Markdown(
        f"# Dhruv AI Brain\nPrivate ZeroGPU workspace powered by **`{MODEL_ID}`** "
        "(swap `MODEL_ID` in Space Variables once Qwen3.5-9B Stage 3 weights are pushed)."
    )
    with gr.Row():
        prompt_box = gr.Textbox(
            label="Prompt",
            placeholder="Ask about FastAPI architecture, NSE/Crypto risk checks, or agency funnels...",
            lines=4,
            scale=4,
        )
        run_btn = gr.Button("Generate", variant="primary", scale=1)

    output_box = gr.Markdown(label="Response")
    status_box = gr.Markdown()

    with gr.Accordion("Advanced Settings", open=False):
        system_box = gr.Textbox(label="System Prompt", value=DEFAULT_SYSTEM_PROMPT, lines=3)
        with gr.Row():
            thinking_toggle = gr.Checkbox(label="Enable <think> Reasoning", value=True)
            max_tokens_slider = gr.Slider(64, 2048, value=768, step=64, label="Max New Tokens")
            temp_slider = gr.Slider(0.0, 1.0, value=0.3, step=0.05, label="Temperature")

    run_btn.click(
        fn=generate_reply,
        inputs=[prompt_box, system_box, thinking_toggle, max_tokens_slider, temp_slider],
        outputs=[output_box, status_box],
        api_name="generate",
    )

    gr.Examples(
        examples=[
            [
                "Write a Python 3.12 guard function for NSE MIS trades that vetoes orders "
                "if kill_switch is True or daily loss exceeds max_drawdown."
            ],
            [
                "Explain why a 2:1 reward-to-risk cost-floor check and order-book wall veto "
                "protect 4h crypto swing entries."
            ],
            ["Draft a short Hinglish LinkedIn + WhatsApp funnel hook for an AI automation audit."],
        ],
        inputs=[prompt_box],
        outputs=[output_box, status_box],
        fn=generate_reply,
        cache_examples=True,
        cache_mode="lazy",
    )


if __name__ == "__main__":
    demo.launch(mcp_server=True)
