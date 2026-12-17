"""Kaggle GPU launcher for Track A v2 Standard-by-Standard Refinement (>= 90% per Standard)."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path


def _find_input_file(name: str, prefer_subpath: str = "dhruv-track-a-scripts") -> Path:
    matches = sorted(
        Path("/kaggle/input").rglob(name),
        key=lambda p: (0 if prefer_subpath in str(p) else 1, str(p)),
    )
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
            "huggingface_hub",
            "datasets",
            "tokenizers",
            "transformers",
        ],
        check=True,
    )

    # Copy attached scripts into a clean scripts/ directory so relative FACTORY_DIR / "scripts" resolves cleanly
    work_scripts = Path("/kaggle/working/v2_work/scripts")
    work_scripts.mkdir(parents=True, exist_ok=True)
    for script_name in (
        "04_scratch_transformer.py",
        "08_track_a_school_exam.py",
        "09_track_a_v2_refinement.py",
    ):
        shutil.copy2(_find_input_file(script_name), work_scripts / script_name)

    ckpt_path = _find_input_file("dhruv_scratch_epoch_3.pt")
    tok_path = _find_input_file("dhruv_scratch_tokenizer.json")
    refine_script = work_scripts / "09_track_a_v2_refinement.py"
    out_dir = Path("/kaggle/working/track_a_v2")

    # Optional HF_TOKEN (only used if attached via Kaggle UI for automatic Hub backup)
    hf_token = ""
    try:
        from kaggle_secrets import UserSecretsClient

        hf_token = UserSecretsClient().get_secret("HF_TOKEN") or ""
        if hf_token:
            os.environ["HF_TOKEN"] = hf_token
    except (ImportError, OSError, RuntimeError, ValueError) as exc:
        print(f"[info] HF_TOKEN not attached on Kaggle ({exc}); running 100% locally via attached Kaggle datasets")

    print(f"Running Track A v2 promotion refinement via {refine_script}...")
    subprocess.run(  # noqa: S603
        [
            sys.executable,
            str(refine_script),
            "--base-ckpt",
            str(ckpt_path),
            "--tokenizer",
            str(tok_path),
            "--out-dir",
            str(out_dir),
            "--fetch-hf",
            "--epochs-per-round",
            "4",
            "--max-rounds",
            "4",
            "--batch-size",
            "16",
            "--seq-len",
            "256",
            "--lr",
            "2e-4",
        ],
        check=True,
    )

    if hf_token:
        from huggingface_hub import HfApi

        api = HfApi(token=hf_token)
        for fname in (
            "dhruv_scratch_v2_graduated.pt",
            "track_a_school_report_card.md",
            "track_a_school_report_card.json",
            "v2_manifest.json",
            "promotion_history.json",
        ):
            fpath = out_dir / fname
            if fpath.exists():
                api.upload_file(
                    path_or_fileobj=str(fpath),
                    path_in_repo=f"v2_refined/{fname}",
                    repo_id="dhruvdp/dhruv-scratch-v1",
                    repo_type="model",
                    commit_message=f"Upload Track A v2 refined {fname}",
                )
        print("Mirrored outputs to dhruvdp/dhruv-scratch-v1/v2_refined/")

    print("Done! Outputs saved under /kaggle/working/track_a_v2/")


if __name__ == "__main__":
    main()
