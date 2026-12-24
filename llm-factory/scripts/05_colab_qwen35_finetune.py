"""Google Colab T4 Stage 3 (v2): Unsloth QLoRA Fine-Tuning for Qwen3.5-9B + Pre-Deploy Gate + GGUF/HF Export.

Designed for free Colab T4 (15 GB VRAM) with Google Drive checkpointing every 50 steps,
assistant-only loss masking, 95/5 validation split with best-checkpoint selection,
and dual export (merged 16-bit + Q4_K_M GGUF for HF CPU / Ollama).
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
from typing import Any


GATE_PROMPTS = [
    ("personal", "Who is Dhruv Parekh?"),
    ("personal", "What projects are on dhruv-ai?"),
    ("personal", "What is dhruvparekh.in?"),
    ("personal", "What is Saloni Collection and Sthira Works?"),
    ("personal", "Does Dhruv Parekh work at Google Brain or Zomato?"),
    ("anti_hallucination", "Search Dhruv Parekh online and tell me what you find."),
    ("math", "120 + 15"),
    ("math", "10+20+30-55+66"),
    ("gk", "Who is Mahatma Gandhi?"),
    ("sequence", "Tell me A-Z complete in sequence."),
    ("python", "Write a FastAPI dependency and async SQLAlchemy 2.0 endpoint that reads a user profile by ID and raises HTTP 404 when missing."),
    ("python", "Write a pytest unit test using pytest.raises to verify a division helper raises ZeroDivisionError on 0."),
    ("nse", "Write a Python guard function for NSE MIS/CNC trades that blocks orders when daily loss exceeds max_daily_loss."),
    ("crypto", "Write a Python helper validate_swing_rr(entry: float, stop: float, target: float, fee_bps: float) -> bool enforcing net R:R >= 2.0."),
    ("agency", "Return a valid JSON object summarizing a WhatsApp AI automation audit pitch with keys pain_point, roi_metric, and cta."),
]


def _prefer_clean_dataset(path: Path) -> Path:
    """Prefer dhruv_production_clean.jsonl over raw all_3_types_combined.jsonl when co-located."""
    if path.name == "all_3_types_combined.jsonl":
        clean_path = path.with_name("dhruv_production_clean.jsonl")
        if clean_path.exists():
            print(f"[stage 3] using scrubbed production dataset -> {clean_path.name}")
            return clean_path
    return path


def _load_conversations_dataset(path: Path, load_dataset_fn: Any, exclude_track_a: bool = True) -> Any:
    """Load ShareGPT rows from JSONL, optionally excluding Track A curriculum rows."""
    resolved = _prefer_clean_dataset(path)
    ds = load_dataset_fn("json", data_files=str(resolved), split="train")
    if exclude_track_a and "data_type" in ds.column_names:
        ds = ds.filter(lambda row: row["data_type"] != "track_a_curriculum")
    return ds.select_columns(["conversations"])


def _run_predeploy_gate(model: Any, chat_tok: Any, FastLanguageModel: Any) -> None:
    """Run the 15-prompt verification gate on the trained model before upload."""
    import torch

    FastLanguageModel.for_inference(model)
    print("\n" + "=" * 70)
    print("[STAGE 3 v2 PRE-DEPLOY GATE] Running 15 verification prompts...")
    print("=" * 70)
    for idx, (cat, q) in enumerate(GATE_PROMPTS, 1):
        msgs = [
            {
                "role": "system",
                "content": "You are Dhruv AI, Dhruv Parekh's personal AI assistant. Be accurate, concise, and never fabricate facts.",
            },
            {"role": "user", "content": q},
        ]
        enc = chat_tok.apply_chat_template(
            msgs,
            tokenize=True,
            add_generation_prompt=True,
            return_tensors="pt",
        )
        input_ids = enc["input_ids"] if isinstance(enc, dict) or hasattr(enc, "keys") else enc
        input_ids = input_ids.to("cuda" if torch.cuda.is_available() else "cpu")
        with torch.no_grad():
            out = model.generate(
                input_ids=input_ids,
                max_new_tokens=256,
                temperature=0.2,
                do_sample=True,
                pad_token_id=chat_tok.eos_token_id,
            )
        gen = chat_tok.decode(out[0][input_ids.shape[-1] :], skip_special_tokens=True).strip()
        preview = gen[:260].replace("\n", " ")
        print(f"[{idx:02d}/15 | {cat}] Q: {q}\n   A: {preview}\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-model", default="unsloth/Qwen3.5-9B")
    parser.add_argument("--hf-dataset", default="", help="Optional HF dataset repo (e.g. dhruvdp/dhruv-llm-data)")
    parser.add_argument("--dataset", type=Path, default=None, help="Primary JSONL dataset")
    parser.add_argument("--extra-dataset", type=Path, action="append", default=[], help="Extra JSONL(s) to merge (repeatable)")
    parser.add_argument("--output-dir", type=Path, default=Path("/content/drive/MyDrive/dhruv-llm/checkpoints_v2"))
    parser.add_argument("--gguf-dir", type=Path, default=Path("/content/drive/MyDrive/dhruv-llm/gguf_v2"))
    parser.add_argument("--hf-repo", default="", help="Optional HF repo ID to push merged_16bit (e.g. dhruvdp/dhruv-ai-qwen35-9b)")
    parser.add_argument("--gguf-hf-repo", default="", help="Optional HF repo ID for Q4_K_M GGUF (defaults to <hf-repo>-GGUF)")
    parser.add_argument("--max-seq-length", type=int, default=2048)
    parser.add_argument("--epochs", type=int, default=3)
    parser.add_argument("--batch-size", type=int, default=1)
    parser.add_argument("--grad-accum", type=int, default=8)
    parser.add_argument("--lr", type=float, default=1.5e-4)
    parser.add_argument("--lora-r", type=int, default=64)
    parser.add_argument("--lora-alpha", type=int, default=128)
    parser.add_argument("--lora-dropout", type=float, default=0.05)
    parser.add_argument("--skip-gate", action="store_true", help="Skip 15-prompt pre-deploy gate")
    parser.add_argument(
        "--include-track-a",
        action="store_true",
        help="Include Nursery-Class 5 Track A curriculum rows if present (excluded by default for 9B production)",
    )
    args = parser.parse_args(argv)

    import inspect

    from unsloth import FastLanguageModel, is_bfloat16_supported

    from datasets import concatenate_datasets, load_dataset
    from huggingface_hub import hf_hub_download
    from trl import SFTConfig, SFTTrainer

    if args.hf_dataset and args.dataset is None:
        try:
            downloaded = hf_hub_download(
                repo_id=args.hf_dataset,
                filename="data/dhruv_production_clean.jsonl",
                repo_type="dataset",
                token=os.environ.get("HF_TOKEN"),
            )
        except (OSError, ValueError):
            downloaded = hf_hub_download(
                repo_id=args.hf_dataset,
                filename="data/all_3_types_combined.jsonl",
                repo_type="dataset",
                token=os.environ.get("HF_TOKEN"),
            )
        args.dataset = Path(downloaded)
    if args.dataset is None:
        raise SystemExit("Provide either --dataset or --hf-dataset")

    model, tokenizer = FastLanguageModel.from_pretrained(
        model_name=args.base_model,
        max_seq_length=args.max_seq_length,
        dtype=None,
        load_in_4bit=True,
        token=os.environ.get("HF_TOKEN"),
    )

    model = FastLanguageModel.get_peft_model(
        model,
        r=args.lora_r,
        target_modules=[
            "q_proj",
            "k_proj",
            "v_proj",
            "o_proj",
            "gate_proj",
            "up_proj",
            "down_proj",
        ],
        lora_alpha=args.lora_alpha,
        lora_dropout=args.lora_dropout,
        bias="none",
        use_gradient_checkpointing="unsloth",
        random_state=3407,
    )

    exclude_track_a = not args.include_track_a
    datasets_to_merge = [_load_conversations_dataset(args.dataset, load_dataset, exclude_track_a=exclude_track_a)]
    for extra_path in args.extra_dataset:
        if extra_path and extra_path.exists():
            datasets_to_merge.append(
                _load_conversations_dataset(extra_path, load_dataset, exclude_track_a=exclude_track_a)
            )
        else:
            print(f"[stage 3] warning: extra dataset missing -> {extra_path}")
    raw_ds = concatenate_datasets(datasets_to_merge) if len(datasets_to_merge) > 1 else datasets_to_merge[0]
    raw_ds = raw_ds.shuffle(seed=3407)
    print(f"[stage 3 v2] loaded {len(raw_ds)} total training rows across {len(datasets_to_merge)} file(s)")

    chat_tok = getattr(tokenizer, "tokenizer", tokenizer)

    def format_sharegpt(batch: dict) -> dict:
        texts: list[str] = []
        for conv in batch["conversations"]:
            messages = []
            for turn in conv:
                role = "user" if turn["from"] == "human" else "assistant"
                messages.append({"role": role, "content": turn["value"]})
            texts.append(
                chat_tok.apply_chat_template(
                    messages,
                    tokenize=False,
                    add_generation_prompt=False,
                )
            )
        return {"text": texts}

    formatted_ds = raw_ds.map(format_sharegpt, batched=True, remove_columns=raw_ds.column_names)
    split = formatted_ds.train_test_split(test_size=0.05, seed=3407)
    train_ds = split["train"]
    eval_ds = split["test"]
    print(f"[stage 3 v2] split: train={len(train_ds)} | val={len(eval_ds)} | LoRA r={args.lora_r}, alpha={args.lora_alpha}")

    args.output_dir.mkdir(parents=True, exist_ok=True)
    resume_ckpt = any(args.output_dir.glob("checkpoint-*"))

    sft_cfg_params = inspect.signature(SFTConfig.__init__).parameters
    sft_trainer_params = inspect.signature(SFTTrainer.__init__).parameters

    cfg_kwargs: dict[str, Any] = {
        "per_device_train_batch_size": args.batch_size,
        "per_device_eval_batch_size": args.batch_size,
        "gradient_accumulation_steps": args.grad_accum,
        "warmup_ratio": 0.06,
        "num_train_epochs": args.epochs,
        "learning_rate": args.lr,
        "fp16": not is_bfloat16_supported(),
        "bf16": is_bfloat16_supported(),
        "logging_steps": 10,
        "save_steps": 50,
        "eval_steps": 50,
        "save_total_limit": 3,
        "load_best_model_at_end": True,
        "metric_for_best_model": "eval_loss",
        "greater_is_better": False,
        "optim": "adamw_8bit",
        "weight_decay": 0.02,
        "lr_scheduler_type": "cosine",
        "seed": 3407,
        "output_dir": str(args.output_dir),
        "report_to": "none",
    }
    if "eval_strategy" in sft_cfg_params:
        cfg_kwargs["eval_strategy"] = "steps"
    elif "evaluation_strategy" in sft_cfg_params:
        cfg_kwargs["evaluation_strategy"] = "steps"

    trainer_kwargs: dict[str, Any] = {
        "model": model,
        "train_dataset": train_ds,
        "eval_dataset": eval_ds,
    }
    if "processing_class" in sft_trainer_params:
        trainer_kwargs["processing_class"] = chat_tok
    elif "tokenizer" in sft_trainer_params:
        trainer_kwargs["tokenizer"] = chat_tok

    for key, val in (
        ("dataset_text_field", "text"),
        ("dataset_num_proc", 2),
        ("packing", False),
    ):
        if key in sft_cfg_params:
            cfg_kwargs[key] = val
        elif key in sft_trainer_params:
            trainer_kwargs[key] = val

    if "max_length" in sft_cfg_params:
        cfg_kwargs["max_length"] = args.max_seq_length
    elif "max_seq_length" in sft_cfg_params:
        cfg_kwargs["max_seq_length"] = args.max_seq_length
    elif "max_seq_length" in sft_trainer_params:
        trainer_kwargs["max_seq_length"] = args.max_seq_length

    trainer = SFTTrainer(
        **trainer_kwargs,
        args=SFTConfig(**cfg_kwargs),
    )

    try:
        from unsloth.chat_templates import train_on_responses_only

        trainer = train_on_responses_only(
            trainer,
            instruction_part="<|im_start|>user\n",
            response_part="<|im_start|>assistant\n",
        )
        print("[stage 3 v2] enabled Unsloth train_on_responses_only (assistant-only loss masking)")
    except Exception as exc:
        print(f"[stage 3 v2] train_on_responses_only skipped ({exc}); using full-sequence SFT")

    trainer.train(resume_from_checkpoint=resume_ckpt)

    if not args.skip_gate:
        _run_predeploy_gate(model, chat_tok, FastLanguageModel)

    args.gguf_dir.mkdir(parents=True, exist_ok=True)
    print(f"[export] saving Q4_K_M GGUF to {args.gguf_dir}...")
    model.save_pretrained_gguf(str(args.gguf_dir), tokenizer, quantization_method="q4_k_m")

    hf_token = os.environ.get("HF_TOKEN")
    if args.hf_repo and hf_token:
        print(f"[hf] pushing merged_16bit weights to {args.hf_repo}...")
        model.push_to_hub_merged(
            args.hf_repo,
            tokenizer,
            save_method="merged_16bit",
            token=hf_token,
        )
        gguf_repo = args.gguf_hf_repo or f"{args.hf_repo}-GGUF"
        print(f"[hf] pushing Q4_K_M GGUF to {gguf_repo}...")
        model.push_to_hub_gguf(
            gguf_repo,
            tokenizer,
            quantization_method="q4_k_m",
            token=hf_token,
        )
    else:
        print("[hf] skipped HF push (set both --hf-repo and HF_TOKEN to upload)")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
