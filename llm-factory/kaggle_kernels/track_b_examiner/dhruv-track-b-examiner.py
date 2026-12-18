"""Kaggle 2x T4 Stage 4: Automated Board Exam for fine-tuned Qwen3.5-9B."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


def _find_input_file(name: str) -> Path:
    matches = list(Path("/kaggle/input").rglob(name))
    if not matches:
        raise FileNotFoundError(f"Could not find {name} under /kaggle/input")
    return matches[0]


def main() -> None:
    subprocess.run(
        [
            sys.executable,
            "-m",
            "pip",
            "install",
            "-q",
            "transformers>=5.18.0",
            "accelerate",
            "bitsandbytes",
            "huggingface_hub",
        ],
        check=True,
    )

    from kaggle_secrets import UserSecretsClient

    hf_token = UserSecretsClient().get_secret("HF_TOKEN") or ""
    assert hf_token, "Attach HF_TOKEN in Kaggle Add-ons -> Secrets so private dhruvdp/dhruv-ai-qwen35-9b can load"
    os.environ["HF_TOKEN"] = hf_token

    examiner_script = _find_input_file("06_kaggle_examiner.py")
    out_dir = Path("/kaggle/working/stage4_exam")
    out_dir.mkdir(parents=True, exist_ok=True)

    run_env = os.environ.copy()
    run_env.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")
    subprocess.run(  # noqa: S603
        [
            sys.executable,
            str(examiner_script),
            "--student-model",
            "dhruvdp/dhruv-ai-qwen35-9b",
            "--examiner-model",
            "unsloth/Qwen3-14B-bnb-4bit",
            "--num-questions",
            "10",
            "--out-dir",
            str(out_dir),
        ],
        check=True,
        env=run_env,
    )
    print(f"Done! Stage 4 exam results saved in {out_dir}")


if __name__ == "__main__":
    main()
