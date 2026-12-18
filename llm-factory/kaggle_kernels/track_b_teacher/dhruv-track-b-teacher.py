"""Kaggle 2x T4 launcher for Track B Stage 1-2: Qwen3 Syllabus & <think> Teacher."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


def find_input_file(filename: str) -> Path:
    matches = list(Path("/kaggle/input").rglob(filename))
    if not matches:
        raise FileNotFoundError(f"Could not find {filename} under /kaggle/input")
    return matches[0]


def main() -> None:
    subprocess.run(
        [
            sys.executable,
            "-m",
            "pip",
            "install",
            "-q",
            "transformers>=4.51.0",
            "accelerate",
            "bitsandbytes",
        ],
        check=True,
    )

    import torch

    gpu_count = torch.cuda.device_count()
    total_vram_gb = sum(torch.cuda.get_device_properties(i).total_memory for i in range(gpu_count)) / (1024**3)
    # 14B-bnb-4bit (~9.5 GB) runs 3-4x faster on T4 without 2-GPU PCIe bottleneck so 300 traces finish well inside 12h
    teacher_model = "unsloth/Qwen3-14B-bnb-4bit"
    print(f"Detected {gpu_count} GPU(s), {total_vram_gb:.1f} GB VRAM -> using {teacher_model}")

    gen_script = find_input_file("02_kaggle_curriculum_gen.py")
    try:
        sharegpt = find_input_file("dhruv_production_clean.jsonl")
    except FileNotFoundError:
        sharegpt = find_input_file("all_3_types_combined.jsonl")
    repo_ctx = find_input_file("repo_context.json")

    cmd = [
        sys.executable,
        str(gen_script),
        "--teacher-model",
        teacher_model,
        "--sharegpt",
        str(sharegpt),
        "--repo-context",
        str(repo_ctx),
        "--out",
        str(Path("/kaggle/working/teacher_traces.jsonl")),
        "--num-tasks",
        "120",
        "--max-personal",
        "180",
        "--batch-size",
        "6",
        "--max-new-tokens",
        "512",
    ]
    try:
        seed_traces = find_input_file("teacher_traces_v3_partial.jsonl")
        cmd.extend(["--seed-traces", str(seed_traces)])
        print(f"Resuming from partial traces: {seed_traces}")
    except FileNotFoundError:
        pass

    out_path = Path("/kaggle/working/teacher_traces.jsonl")
    run_env = os.environ.copy()
    run_env.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")
    print(f"Running {gen_script} on {sharegpt} + {repo_ctx}...")
    subprocess.run(cmd, check=True, env=run_env)  # noqa: S603
    print(f"Done! Output size: {out_path.stat().st_size / 1e6:.2f} MB")


if __name__ == "__main__":
    main()
