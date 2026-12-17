"""Kaggle 2x T4 launcher for Track A: Tokenizer + DhruvScratchLLM (~45M pure PyTorch)."""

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
        [sys.executable, "-m", "pip", "install", "-q", "datasets", "tokenizers", "transformers"],
        check=True,
    )

    tok_script = find_input_file("03_scratch_tokenizer.py")
    trn_script = find_input_file("04_scratch_transformer.py")

    out_dir = Path("/kaggle/working/track_a")
    ckpt_dir = Path("/kaggle/working/track_a_ckpts")
    out_dir.mkdir(parents=True, exist_ok=True)
    ckpt_dir.mkdir(parents=True, exist_ok=True)

    print(f"Using scripts: {tok_script}, {trn_script}")
    subprocess.run(  # noqa: S603
        [
            sys.executable,
            str(tok_script),
            "--fetch-hf",
            "--fetch-cosmopedia",
            "--max-wiki-articles",
            "60000",
            "--max-cosmo-articles",
            "20000",
            "--out-dir",
            str(out_dir),
        ],
        check=True,
        env=os.environ.copy(),
    )

    subprocess.run(  # noqa: S603
        [
            sys.executable,
            str(trn_script),
            "--corpus",
            str(out_dir / "scratch_corpus.txt"),
            "--tokenizer",
            str(out_dir / "dhruv_scratch_tokenizer.json"),
            "--ckpt-dir",
            str(ckpt_dir),
            "--epochs",
            "3",
            "--batch-size",
            "32",
            "--seq-len",
            "512",
        ],
        check=True,
        env=os.environ.copy(),
    )

    # Quick generation sanity check on final epoch checkpoint
    import importlib.util

    import torch
    from transformers import PreTrainedTokenizerFast

    spec = importlib.util.spec_from_file_location("scratch_mod", trn_script)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load {trn_script}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    tok = PreTrainedTokenizerFast(
        tokenizer_file=str(out_dir / "dhruv_scratch_tokenizer.json"),
        pad_token="<|pad|>",  # noqa: S106
        bos_token="<|bos|>",  # noqa: S106
        eos_token="<|eos|>",  # noqa: S106
    )
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = mod.DhruvScratchLLM(vocab_size=max(16384, len(tok))).to(device)
    model.load_state_dict(torch.load(ckpt_dir / "dhruv_scratch_epoch_3.pt", map_location=device))
    prompt = "<|user|>ICSE Class 4 Science: What is the IPO cycle?<|end|>\n<|assistant|>"
    ids = torch.tensor([tok.encode(prompt)], dtype=torch.long, device=device)
    out_ids = model.generate(ids, max_new_tokens=120, temperature=0.7)
    sample = tok.decode(out_ids[0].tolist())
    (Path("/kaggle/working") / "track_a_sample.txt").write_text(sample, encoding="utf-8")
    print("Sample output:\n", sample)


if __name__ == "__main__":
    main()
