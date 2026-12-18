"""Google Colab T4 Stage 3: Unsloth QLoRA Fine-Tuning for Qwen3.5-9B + GGUF/HF Export.

Designed for free Colab T4 (15 GB VRAM) with Google Drive checkpointing every 50 steps.

Usage (in Google Colab T4):
    python 05_colab_qwen35_finetune.py \
        --dataset /content/drive/MyDrive/dhruv-llm/teacher_traces.jsonl \
        --output-dir /content/drive/MyDrive/dhruv-llm/checkpoints \
        --gguf-dir /content/drive/MyDrive/dhruv-llm/gguf \
        --hf-repo dhruvparekhdp/dhruv-ai-qwen35-9b
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
from typing import Any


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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-model", default="unsloth/Qwen3.5-9B")
    parser.add_argument("--hf-dataset", default="", help="Optional HF dataset repo (e.g. dhruvdp/dhruv-llm-data)")
    parser.add_argument("--dataset", type=Path, default=None, help="JSONL dataset (or teacher_traces.jsonl)")
    parser.add_argument("--extra-dataset", type=Path, default=None, help="Optional second JSONL to merge")
    parser.add_argument("--output-dir", type=Path, default=Path("/content/drive/MyDrive/dhruv-llm/checkpoints"))
    parser.add_argument("--gguf-dir", type=Path, default=Path("/content/drive/MyDrive/dhruv-llm/gguf"))
    parser.add_argument("--hf-repo", default="", help="Optional HF repo ID to push merged_16bit")
    parser.add_argument("--max-seq-length", type=int, default=4096)
    parser.add_argument("--epochs", type=int, default=2)
    parser.add_argument("--batch-size", type=int, default=2)
    parser.add_argument("--grad-accum", type=int, default=4)
    parser.add_argument("--lr", type=float, default=2e-4)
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
        r=16,
        target_modules=[
            "q_proj",
            "k_proj",
            "v_proj",
            "o_proj",
            "gate_proj",
            "up_proj",
            "down_proj",
        ],
        lora_alpha=16,
        lora_dropout=0,
        bias="none",
        use_gradient_checkpointing="unsloth",
        random_state=3407,
    )

    exclude_track_a = not args.include_track_a
    raw_ds = _load_conversations_dataset(args.dataset, load_dataset, exclude_track_a=exclude_track_a)
    if args.extra_dataset and args.extra_dataset.exists():
        extra_ds = _load_conversations_dataset(args.extra_dataset, load_dataset, exclude_track_a=exclude_track_a)
        raw_ds = concatenate_datasets([raw_ds, extra_ds])
    print(f"[stage 3] loaded {len(raw_ds)} Qwen3.5-9B production training rows (exclude_track_a={exclude_track_a})")

    # Qwen3.5-9B uses AutoProcessor; unwrap .tokenizer for text SFT formatting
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

    train_ds = raw_ds.map(format_sharegpt, batched=True, remove_columns=raw_ds.column_names)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    resume_ckpt = any(args.output_dir.glob("checkpoint-*"))

    sft_cfg_params = inspect.signature(SFTConfig.__init__).parameters
    sft_trainer_params = inspect.signature(SFTTrainer.__init__).parameters

    cfg_kwargs: dict[str, Any] = {
        "per_device_train_batch_size": args.batch_size,
        "gradient_accumulation_steps": args.grad_accum,
        "warmup_steps": 10,
        "num_train_epochs": args.epochs,
        "learning_rate": args.lr,
        "fp16": not is_bfloat16_supported(),
        "bf16": is_bfloat16_supported(),
        "logging_steps": 10,
        "save_steps": 50,
        "save_total_limit": 3,
        "optim": "adamw_8bit",
        "weight_decay": 0.01,
        "lr_scheduler_type": "cosine",
        "seed": 3407,
        "output_dir": str(args.output_dir),
        "report_to": "none",
    }
    trainer_kwargs: dict[str, Any] = {
        "model": model,
        "train_dataset": train_ds,
    }
    if "processing_class" in sft_trainer_params:
        trainer_kwargs["processing_class"] = chat_tok
    elif "tokenizer" in sft_trainer_params:
        trainer_kwargs["tokenizer"] = chat_tok

    for key, val in (
        ("dataset_text_field", "text"),
        ("dataset_num_proc", 2),
        ("packing", True),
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

    trainer.train(resume_from_checkpoint=resume_ckpt)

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
    else:
        print("[hf] skipped HF push (set both --hf-repo and HF_TOKEN to upload)")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
