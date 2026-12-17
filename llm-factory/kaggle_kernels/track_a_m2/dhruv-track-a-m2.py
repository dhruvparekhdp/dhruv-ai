"""Kaggle GPU launcher for Track A Milestone 2 (~125M Class 6-12 + JEE/NEET + Reasoning)."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


def _find_script(name: str) -> Path:
    matches = list(Path("/kaggle/input").rglob(name))
    if matches:
        return matches[0]
    local = Path("/kaggle/working/dhruv-data/scripts") / name
    if local.exists():
        return local
    raise FileNotFoundError(f"Could not locate {name} under /kaggle/input or /kaggle/working/dhruv-data/scripts")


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

    # Pull latest scripts from Hugging Face if HF_TOKEN is attached, else fall back to Kaggle dataset mount
    try:
        from kaggle_secrets import UserSecretsClient

        hf_token = UserSecretsClient().get_secret("HF_TOKEN")
        if hf_token:
            os.environ["HF_TOKEN"] = hf_token
            from huggingface_hub import snapshot_download

            snapshot_download(
                repo_id="dhruvdp/dhruv-llm-data",
                repo_type="dataset",
                token=hf_token,
                allow_patterns=["scripts/*"],
                local_dir="/kaggle/working/dhruv-data",
            )
    except (ImportError, OSError, RuntimeError, ValueError) as exc:
        print(f"[info] Using attached Kaggle dataset scripts ({exc})")

    m2_script = _find_script("07_track_a_milestone2_dataset.py")
    train_script = _find_script("04_scratch_transformer.py")

    m2_dir = Path("/kaggle/working/track_a_m2")
    ckpt_dir = Path("/kaggle/working/track_a_m2_ckpts")

    print(f"Building Milestone 2 Class 6-12 + JEE/NEET + Reasoning corpus with {m2_script}...")
    subprocess.run(  # noqa: S603
        [
            sys.executable,
            str(m2_script),
            "--out-dir",
            str(m2_dir),
            "--fetch-hf",
            "--vocab-size",
            "32768",
            "--max-cbse-rows",
            "35000",
            "--max-pretrain-docs",
            "40000",
        ],
        check=True,
    )

    print(f"Training ~124M DhruvScratchLLM (Phase A Pretrain + Phase B <think> SFT) via {train_script}...")
    subprocess.run(  # noqa: S603
        [
            sys.executable,
            str(train_script),
            "--corpus",
            str(m2_dir / "m2_pretrain_corpus.txt"),
            "--tokenizer",
            str(m2_dir / "dhruv_m2_tokenizer.json"),
            "--ckpt-dir",
            str(ckpt_dir),
            "--dim",
            "768",
            "--n-layers",
            "14",
            "--n-heads",
            "12",
            "--hidden-dim",
            "2048",
            "--vocab-size",
            "32768",
            "--seq-len",
            "1024",
            "--max-seq-len",
            "1024",
            "--batch-size",
            "8",
            "--grad-accum",
            "4",
            "--epochs",
            "3",
            "--lr",
            "4e-4",
            "--warmup-steps",
            "150",
            "--cosine-lr",
            "--grad-checkpoint",
            "--sft-corpus",
            str(m2_dir / "m2_sft_corpus.txt"),
            "--sft-epochs",
            "2",
            "--sft-lr",
            "1e-4",
        ],
        check=True,
    )

    import torch
    from transformers import PreTrainedTokenizerFast

    sys.path.insert(0, str(train_script.parent))
    scratch_mod = __import__("04_scratch_transformer")
    device = "cuda" if torch.cuda.is_available() else "cpu"
    tok = PreTrainedTokenizerFast(
        tokenizer_file=str(m2_dir / "dhruv_m2_tokenizer.json"),
        pad_token="<|pad|>",  # noqa: S106
        bos_token="<|bos|>",  # noqa: S106
        eos_token="<|eos|>",  # noqa: S106
    )
    model = scratch_mod.DhruvScratchLLM(
        vocab_size=max(32768, len(tok)),
        dim=768,
        n_layers=14,
        n_heads=12,
        hidden_dim=2048,
        max_seq_len=1024,
    ).to(device)
    final_sft = ckpt_dir / "dhruv_scratch_sft_epoch_2.pt"
    ckpt = final_sft if final_sft.exists() else ckpt_dir / "dhruv_scratch_epoch_3.pt"
    model.load_state_dict(torch.load(ckpt, map_location=device, weights_only=True))

    stop_ids = {tok.convert_tokens_to_ids("<|end|>"), tok.eos_token_id}
    prompts = [
        (
            "<|user|>[JEE Main Physics] A solid sphere rolls without slipping down an incline "
            "of height h. Find its translational speed.<|end|>\n<|assistant|>"
        ),
        (
            "<|user|>[NEET Biology] What happens to the lac operon when lactose is added "
            "and glucose is absent?<|end|>\n<|assistant|>"
        ),
        (
            "<|user|>[Class 10 Science] Distinguish between photosynthesis and "
            "cellular respiration.<|end|>\n<|assistant|>"
        ),
    ]
    samples: list[str] = []
    for p in prompts:
        ids = tok.encode(p, return_tensors="pt").to(device)
        out_ids = model.generate(
            ids,
            max_new_tokens=220,
            temperature=0.6,
            top_k=40,
            top_p=0.9,
            repetition_penalty=1.18,
            stop_token_ids={x for x in stop_ids if x is not None and x >= 0},
        )
        samples.append(tok.decode(out_ids[0]))
    sample_text = "\n\n---\n\n".join(samples)
    print(sample_text)
    Path("/kaggle/working/track_a_m2_samples.txt").write_text(sample_text, encoding="utf-8")


if __name__ == "__main__":
    main()
