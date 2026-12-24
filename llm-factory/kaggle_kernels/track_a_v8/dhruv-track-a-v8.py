"""Kaggle GPU entrypoint for Track A v8 (~85M Pretrain + Cumulative School SFT + Strict Grade Exams)."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path


def _find_input_root() -> Path:
    for p in Path("/kaggle/input").rglob("track_a_v8_train.py"):
        return p.parent.parent
    raise FileNotFoundError("Could not locate track_a_v8_train.py in /kaggle/input")


def main() -> None:
    subprocess.run(["pip", "install", "-q", "datasets", "tokenizers"], check=True)
    input_root = _find_input_root()
    work_repo = Path("/kaggle/working/repo/llm-factory")
    work_scripts = work_repo / "scripts"
    work_processed = work_repo / "data" / "processed"
    shutil.rmtree(work_repo, ignore_errors=True)
    shutil.copytree(input_root / "scripts", work_scripts)
    work_processed.mkdir(parents=True, exist_ok=True)
    for f in (input_root / "track_a").glob("*.jsonl"):
        shutil.copy2(f, work_processed / f.name)

    env = dict(os.environ)
    env["PYTHONPATH"] = f"{work_scripts}:{env.get('PYTHONPATH', '')}"

    cmd = [
        sys.executable,
        str(work_scripts / "track_a_v8_train.py"),
        "--out-dir", "/kaggle/working/track_a_v8",
        "--pretrain-epochs", "1",
        "--sft-epochs", "2",
        "--math-samples", "4000",
    ]
    print("Running:", " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True, env=env)


if __name__ == "__main__":
    main()
