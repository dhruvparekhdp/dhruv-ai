"""Kaggle GPU Stage 3 v3 (~2h15m):
Trains Qwen3.5-9B (LoRA r=64, alpha=128, assistant-only loss) on cleaned data
(zero harness loops) + boosted 420-row personal_identity_qa.jsonl, then pushes
merged 16-bit + Q4_K_M GGUF directly to Hugging Face.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path


def main() -> None:
    from kaggle_secrets import UserSecretsClient

    hf_token = UserSecretsClient().get_secret("HF_TOKEN") or ""
    if not hf_token:
        raise RuntimeError("Attach HF_TOKEN secret in Kaggle Add-ons -> Secrets!")
    os.environ["HF_TOKEN"] = hf_token
    os.environ["UNSLOTH_DISK_PREFLIGHT"] = "0"

    subprocess.run(
        ["pip", "install", "-q", "unsloth", "trl", "peft", "accelerate", "bitsandbytes", "datasets", "huggingface_hub"],
        check=True,
    )

    from huggingface_hub import snapshot_download
    from datasets import concatenate_datasets, load_dataset
    from trl import SFTConfig, SFTTrainer
    from unsloth import FastLanguageModel, is_bfloat16_supported

    data_dir = Path("/kaggle/working/dhruv-data")
    snapshot_download(repo_id="dhruvdp/dhruv-llm-data", repo_type="dataset", local_dir=str(data_dir), token=hf_token)

    model, tokenizer = FastLanguageModel.from_pretrained(
        model_name="unsloth/Qwen3.5-9B",
        max_seq_length=2048,
        dtype=None,
        load_in_4bit=True,
        token=hf_token,
    )
    model = FastLanguageModel.get_peft_model(
        model,
        r=64,
        target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
        lora_alpha=128,
        lora_dropout=0.05,
        bias="none",
        use_gradient_checkpointing="unsloth",
        random_state=3407,
    )
    chat_tok = getattr(tokenizer, "tokenizer", tokenizer)

    ds_list = []
    for fname in ("teacher_traces.jsonl", "dhruv_production_clean.jsonl", "personal_identity_qa.jsonl"):
        p = data_dir / "data" / fname
        if p.exists():
            ds = load_dataset("json", data_files=str(p), split="train")
            if "data_type" in ds.column_names:
                ds = ds.filter(lambda row: row["data_type"] != "track_a_curriculum")
            ds_list.append(ds.select_columns(["conversations"]))

    raw_ds = concatenate_datasets(ds_list).shuffle(seed=3407)
    print(f"[stage 3 v3] loaded {len(raw_ds)} total rows", flush=True)

    def format_sharegpt(batch: dict) -> dict:
        texts = []
        for conv in batch["conversations"]:
            msgs = [{"role": "user" if t["from"] == "human" else "assistant", "content": t["value"]} for t in conv]
            texts.append(chat_tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=False))
        return {"text": texts}

    formatted = raw_ds.map(format_sharegpt, batched=True, remove_columns=raw_ds.column_names)
    split = formatted.train_test_split(test_size=0.05, seed=3407)

    cfg = SFTConfig(
        per_device_train_batch_size=1,
        per_device_eval_batch_size=1,
        gradient_accumulation_steps=8,
        warmup_ratio=0.06,
        num_train_epochs=1,
        learning_rate=1.8e-4,
        fp16=not is_bfloat16_supported(),
        bf16=is_bfloat16_supported(),
        logging_steps=10,
        save_steps=50,
        eval_steps=50,
        eval_strategy="steps",
        save_total_limit=2,
        load_best_model_at_end=True,
        metric_for_best_model="eval_loss",
        greater_is_better=False,
        optim="adamw_8bit",
        weight_decay=0.02,
        lr_scheduler_type="cosine",
        seed=3407,
        output_dir="/kaggle/working/checkpoints_v3",
        report_to="none",
        dataset_text_field="text",
        max_length=2048,
        packing=False,
    )
    trainer = SFTTrainer(model=model, processing_class=chat_tok, train_dataset=split["train"], eval_dataset=split["test"], args=cfg)
    try:
        from unsloth.chat_templates import train_on_responses_only

        trainer = train_on_responses_only(trainer, instruction_part="<|im_start|>user\n", response_part="<|im_start|>assistant\n")
        print("[stage 3 v3] enabled train_on_responses_only", flush=True)
    except Exception as exc:
        print("train_on_responses_only skipped:", exc)

    trainer.train()

    print("[stage 3 v3] Pushing merged 16-bit -> dhruvdp/dhruv-ai-qwen35-9b...", flush=True)
    model.push_to_hub_merged("dhruvdp/dhruv-ai-qwen35-9b", tokenizer, save_method="merged_16bit", token=hf_token)
    print("[stage 3 v3] Pushing Q4_K_M GGUF -> dhruvdp/dhruv-ai-qwen35-9b-GGUF...", flush=True)
    model.push_to_hub_gguf("dhruvdp/dhruv-ai-qwen35-9b-GGUF", tokenizer, quantization_method="q4_k_m", token=hf_token)
    print("DONE v3!", flush=True)


if __name__ == "__main__":
    main()
