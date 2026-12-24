"""Kaggle GPU entrypoint for Stage 3 v2 (Qwen3.5-9B QLoRA r=64, 3 epochs, 15-prompt gate, HF + GGUF export)."""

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

    subprocess.run(
        ["pip", "install", "-q", "unsloth", "trl", "peft", "accelerate", "bitsandbytes", "datasets", "huggingface_hub"],
        check=True,
    )

    from huggingface_hub import snapshot_download

    data_dir = Path("/kaggle/working/dhruv-data")
    snapshot_download(
        repo_id="dhruvdp/dhruv-llm-data",
        repo_type="dataset",
        local_dir=str(data_dir),
        token=hf_token,
    )

    cmd = [
        "python3",
        str(data_dir / "scripts" / "05_colab_qwen35_finetune.py"),
        "--base-model", "unsloth/Qwen3.5-9B",
        "--output-dir", "/kaggle/working/checkpoints_v2",
        "--gguf-dir", "/kaggle/working/gguf_v2",
        "--hf-repo", "dhruvdp/dhruv-ai-qwen35-9b",
        "--max-seq-length", "2048",
        "--batch-size", "1",
        "--grad-accum", "8",
        "--epochs", "3",
        "--lr", "1.5e-4",
        "--lora-r", "64",
        "--lora-alpha", "128",
        "--dataset", str(data_dir / "data" / "teacher_traces.jsonl"),
        "--extra-dataset", str(data_dir / "data" / "dhruv_production_clean.jsonl"),
        "--extra-dataset", str(data_dir / "data" / "personal_identity_qa.jsonl"),
    ]
    print("Running:", " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True)


if __name__ == "__main__":
    main()
