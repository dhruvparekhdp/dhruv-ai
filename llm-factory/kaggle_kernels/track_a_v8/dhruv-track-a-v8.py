"""Kaggle GPU entrypoint for Track A v8 (~85M Pretrain + Cumulative School SFT + Strict Grade Exams)."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


def _find_scripts_dir() -> Path:
    for root in (
        Path("/kaggle/input/dhruv-llm-data/scripts"),
        Path("/kaggle/input/datasets/dhruvparekhdp/dhruv-llm-data/scripts"),
    ):
        if root.exists():
            return root
    # Fallback: search /kaggle/input
    for p in Path("/kaggle/input").rglob("track_a_v8_train.py"):
        return p.parent
    raise FileNotFoundError("Could not locate track_a_v8_train.py in /kaggle/input")


def main() -> None:
    subprocess.run(["pip", "install", "-q", "datasets", "tokenizers"], check=True)
    scripts_dir = _find_scripts_dir()
    print("Using scripts_dir:", scripts_dir, flush=True)
    env = dict(os.environ)
    env["PYTHONPATH"] = f"{scripts_dir}:{env.get('PYTHONPATH', '')}"

    cmd = [
        sys.executable,
        str(scripts_dir / "track_a_v8_train.py"),
        "--out-dir", "/kaggle/working/track_a_v8",
        "--pretrain-epochs", "1",
        "--sft-epochs", "2",
        "--math-samples", "4000",
    ]
    print("Running:", " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True, env=env)


if __name__ == "__main__":
    main()
