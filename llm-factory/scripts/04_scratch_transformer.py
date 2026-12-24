"""Pure PyTorch DhruvScratchLLM (RMSNorm, RoPE, SwiGLU) + Pretrain/SFT Trainer.

Trains from zero KB using a custom BPE tokenizer (16K for Milestone 1 or 32K for
Milestone 2 Class 6-12 / JEE / NEET / Reasoning), supporting gradient accumulation,
cosine LR warmup/decay, activation checkpointing, checkpoint resume, and Phase 2 SFT.

Usage:
    # Milestone 1 (~34M):
    python llm-factory/scripts/04_scratch_transformer.py --epochs 3 --batch-size 32

    # Milestone 2 (~125M Class 6-12 STEM + JEE/NEET + Logical Reasoning):
    python llm-factory/scripts/04_scratch_transformer.py \\
        --dim 768 --n-layers 14 --n-heads 12 --hidden-dim 2048 --vocab-size 32768 \\
        --seq-len 1024 --batch-size 8 --grad-accum 4 --epochs 3 --cosine-lr \\
        --sft-corpus llm-factory/data/processed/m2_sft_corpus.txt --sft-epochs 2

    # Local 2-step CPU/MPS smoke check:
    python llm-factory/scripts/04_scratch_transformer.py --smoke-test
"""

from __future__ import annotations

import argparse
import math
from pathlib import Path

import torch
import torch.nn as nn
import torch.nn.functional as fn
from torch.utils.checkpoint import checkpoint as torch_checkpoint
from torch.utils.data import DataLoader, Dataset

FACTORY_DIR = Path(__file__).resolve().parents[1]
PROCESSED_DIR = FACTORY_DIR / "data" / "processed"


class RMSNorm(nn.Module):
    def __init__(self, dim: int, eps: float = 1e-6) -> None:
        super().__init__()
        self.eps = eps
        self.weight = nn.Parameter(torch.ones(dim))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return x * torch.rsqrt(x.pow(2).mean(-1, keepdim=True) + self.eps) * self.weight


def apply_rope(x: torch.Tensor, freqs_cos: torch.Tensor, freqs_sin: torch.Tensor) -> torch.Tensor:
    x_r, x_i = x.float().reshape(*x.shape[:-1], -1, 2).unbind(-1)
    cos = freqs_cos.unsqueeze(0).unsqueeze(2)
    sin = freqs_sin.unsqueeze(0).unsqueeze(2)
    out = torch.stack([x_r * cos - x_i * sin, x_r * sin + x_i * cos], dim=-1)
    return out.flatten(-2).type_as(x)


class CausalSelfAttention(nn.Module):
    def __init__(
        self,
        dim: int,
        n_heads: int,
        n_kv_heads: int | None = None,
        qk_norm: bool = False,
    ) -> None:
        super().__init__()
        self.n_heads = n_heads
        self.n_kv_heads = n_kv_heads or n_heads
        assert n_heads % self.n_kv_heads == 0, "n_heads must be divisible by n_kv_heads"
        self.n_rep = n_heads // self.n_kv_heads
        self.head_dim = dim // n_heads
        self.wq = nn.Linear(dim, dim, bias=False)
        self.wk = nn.Linear(dim, self.n_kv_heads * self.head_dim, bias=False)
        self.wv = nn.Linear(dim, self.n_kv_heads * self.head_dim, bias=False)
        self.wo = nn.Linear(dim, dim, bias=False)
        self.q_norm = RMSNorm(self.head_dim) if qk_norm else None
        self.k_norm = RMSNorm(self.head_dim) if qk_norm else None

    def forward(self, x: torch.Tensor, cos: torch.Tensor, sin: torch.Tensor) -> torch.Tensor:
        bsz, seq_len, channels = x.shape
        q = self.wq(x).view(bsz, seq_len, self.n_heads, self.head_dim)
        k = self.wk(x).view(bsz, seq_len, self.n_kv_heads, self.head_dim)
        v = self.wv(x).view(bsz, seq_len, self.n_kv_heads, self.head_dim).transpose(1, 2)
        if self.q_norm is not None and self.k_norm is not None:
            q = self.q_norm(q)
            k = self.k_norm(k)
        q = apply_rope(q, cos, sin).transpose(1, 2)
        k = apply_rope(k, cos, sin).transpose(1, 2)
        if self.n_rep > 1:
            k = k.repeat_interleave(self.n_rep, dim=1)
            v = v.repeat_interleave(self.n_rep, dim=1)
        out = fn.scaled_dot_product_attention(q, k, v, is_causal=True)
        return self.wo(out.transpose(1, 2).contiguous().view(bsz, seq_len, channels))


class SwiGLUFeedForward(nn.Module):
    def __init__(self, dim: int, hidden_dim: int) -> None:
        super().__init__()
        self.w1 = nn.Linear(dim, hidden_dim, bias=False)
        self.w2 = nn.Linear(hidden_dim, dim, bias=False)
        self.w3 = nn.Linear(dim, hidden_dim, bias=False)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.w2(fn.silu(self.w1(x)) * self.w3(x))


class TransformerBlock(nn.Module):
    def __init__(
        self,
        dim: int,
        n_heads: int,
        hidden_dim: int,
        n_kv_heads: int | None = None,
        qk_norm: bool = False,
    ) -> None:
        super().__init__()
        self.norm1 = RMSNorm(dim)
        self.attn = CausalSelfAttention(dim, n_heads, n_kv_heads=n_kv_heads, qk_norm=qk_norm)
        self.norm2 = RMSNorm(dim)
        self.ffn = SwiGLUFeedForward(dim, hidden_dim)

    def forward(self, x: torch.Tensor, cos: torch.Tensor, sin: torch.Tensor) -> torch.Tensor:
        x = x + self.attn(self.norm1(x), cos, sin)
        return x + self.ffn(self.norm2(x))


class DhruvScratchLLM(nn.Module):
    def __init__(
        self,
        vocab_size: int = 16384,
        dim: int = 512,
        n_layers: int = 8,
        n_heads: int = 8,
        max_seq_len: int = 1024,
        hidden_dim: int | None = None,
        grad_checkpoint: bool = False,
        n_kv_heads: int | None = None,
        qk_norm: bool = False,
        rope_theta: float = 10000.0,
    ) -> None:
        super().__init__()
        self.max_seq_len = max_seq_len
        self.grad_checkpoint = grad_checkpoint
        ffn_dim = hidden_dim if hidden_dim and hidden_dim > 0 else int(dim * 2.7)
        self.tok_emb = nn.Embedding(vocab_size, dim)
        self.layers = nn.ModuleList(
            [
                TransformerBlock(dim, n_heads, hidden_dim=ffn_dim, n_kv_heads=n_kv_heads, qk_norm=qk_norm)
                for _ in range(n_layers)
            ]
        )
        self.norm = RMSNorm(dim)
        self.lm_head = nn.Linear(dim, vocab_size, bias=False)
        self.lm_head.weight = self.tok_emb.weight  # Weight tying

        head_dim = dim // n_heads
        inv_freq = 1.0 / (rope_theta ** (torch.arange(0, head_dim, 2).float() / head_dim))
        t = torch.arange(max_seq_len).float()
        freqs = torch.outer(t, inv_freq)
        self.register_buffer("freqs_cos", freqs.cos(), persistent=False)
        self.register_buffer("freqs_sin", freqs.sin(), persistent=False)

    def forward(
        self, idx: torch.Tensor, targets: torch.Tensor | None = None
    ) -> tuple[torch.Tensor, torch.Tensor | None]:
        _, seq_len = idx.shape
        x = self.tok_emb(idx)
        cos, sin = self.freqs_cos[:seq_len], self.freqs_sin[:seq_len]
        for layer in self.layers:
            if self.grad_checkpoint and self.training:
                x = torch_checkpoint(layer, x, cos, sin, use_reentrant=False)
            else:
                x = layer(x, cos, sin)
        logits = self.lm_head(self.norm(x))
        loss = fn.cross_entropy(logits.view(-1, logits.size(-1)), targets.view(-1)) if targets is not None else None
        return logits, loss

    @torch.no_grad()
    def generate(
        self,
        idx: torch.Tensor,
        max_new_tokens: int = 200,
        temperature: float = 0.7,
        top_k: int = 40,
        top_p: float = 0.9,
        repetition_penalty: float = 1.15,
        stop_token_ids: set[int] | None = None,
    ) -> torch.Tensor:
        self.eval()
        for _ in range(max_new_tokens):
            idx_cond = idx[:, -self.max_seq_len :]
            logits, _ = self(idx_cond)
            next_logits = logits[:, -1, :].clone()

            if repetition_penalty > 1.0:
                recent = idx[0, -128:].unique()
                vals = next_logits[:, recent]
                next_logits[:, recent] = torch.where(vals < 0, vals * repetition_penalty, vals / repetition_penalty)

            next_logits = next_logits / max(temperature, 1e-5)
            if 0 < top_k < next_logits.size(-1):
                kth_vals, _ = torch.topk(next_logits, top_k, dim=-1)
                next_logits = next_logits.masked_fill(next_logits < kth_vals[:, [-1]], float("-inf"))

            if 0.0 < top_p < 1.0:
                sorted_logits, sorted_indices = torch.sort(next_logits, descending=True, dim=-1)
                cum_probs = torch.cumsum(fn.softmax(sorted_logits, dim=-1), dim=-1)
                sorted_remove = cum_probs > top_p
                sorted_remove[..., 1:] = sorted_remove[..., :-1].clone()
                sorted_remove[..., 0] = False
                remove_mask = sorted_remove.scatter(-1, sorted_indices, sorted_remove)
                next_logits = next_logits.masked_fill(remove_mask, float("-inf"))

            probs = fn.softmax(next_logits, dim=-1)
            next_tok = torch.multinomial(probs, num_samples=1)
            idx = torch.cat([idx, next_tok], dim=1)
            if stop_token_ids and int(next_tok[0, 0].item()) in stop_token_ids:
                break
        return idx


class PackedTokenDataset(Dataset):
    def __init__(self, token_ids: list[int], seq_len: int) -> None:
        self.data = torch.tensor(token_ids, dtype=torch.long)
        self.seq_len = seq_len

    def __len__(self) -> int:
        return max(0, (len(self.data) - 1) // self.seq_len)

    def __getitem__(self, idx: int) -> tuple[torch.Tensor, torch.Tensor]:
        start = idx * self.seq_len
        x = self.data[start : start + self.seq_len]
        y = self.data[start + 1 : start + self.seq_len + 1]
        return x, y


def _encode_corpus_chunked(
    corpus_file: Path, tokenizer: object, chunk_bytes: int = 2_000_000
) -> list[int]:
    """Encode large text corpora in bounded string chunks to keep host RAM low."""
    token_ids: list[int] = []
    with corpus_file.open("r", encoding="utf-8", errors="ignore") as fh:
        while True:
            block = fh.read(chunk_bytes)
            if not block:
                break
            token_ids.extend(tokenizer.encode(block))  # type: ignore[attr-defined]
    return token_ids


def _cosine_lr(step: int, total_steps: int, base_lr: float, warmup_steps: int, min_ratio: float = 0.1) -> float:
    if warmup_steps > 0 and step < warmup_steps:
        return base_lr * float(step + 1) / float(max(1, warmup_steps))
    if total_steps <= warmup_steps:
        return base_lr
    progress = min(1.0, float(step - warmup_steps) / float(max(1, total_steps - warmup_steps)))
    cosine = 0.5 * (1.0 + math.cos(math.pi * progress))
    return base_lr * (min_ratio + (1.0 - min_ratio) * cosine)


def _run_training_phase(
    *,
    phase_name: str,
    model: DhruvScratchLLM,
    corpus_file: Path,
    tokenizer: object,
    ckpt_dir: Path,
    ckpt_prefix: str,
    seq_len: int,
    batch_size: int,
    grad_accum: int,
    epochs: int,
    lr: float,
    warmup_steps: int,
    cosine_lr: bool,
    device: str,
    smoke_test: bool,
) -> None:
    token_ids = _encode_corpus_chunked(corpus_file, tokenizer)
    if smoke_test:
        seq_len = min(seq_len, 64)
        batch_size = 2
        grad_accum = 1
        epochs = 1
        while len(token_ids) < seq_len * batch_size * 2 + 2:
            token_ids = token_ids + token_ids

    dataset = PackedTokenDataset(token_ids, seq_len=seq_len)
    if len(dataset) == 0:
        raise ValueError(f"Corpus {corpus_file} too small ({len(token_ids)} tokens) for seq_len={seq_len}.")

    loader = DataLoader(dataset, batch_size=batch_size, shuffle=True, drop_last=True)
    if len(loader) == 0:
        raise ValueError(f"Dataset ({len(dataset)} seqs) smaller than batch_size={batch_size}.")

    print(
        f"[{phase_name}] corpus={corpus_file.name} | tokens={len(token_ids):,} | "
        f"seqs={len(dataset):,} | steps/epoch={len(loader)} | grad_accum={grad_accum}"
    )

    optimizer = torch.optim.AdamW(model.parameters(), lr=lr, betas=(0.9, 0.95), weight_decay=0.1)
    use_amp = device == "cuda"
    scaler = torch.amp.GradScaler("cuda", enabled=use_amp)

    updates_per_epoch = max(1, math.ceil(len(loader) / max(1, grad_accum)))
    total_updates = updates_per_epoch * max(1, epochs)
    global_update = 0

    ckpt_dir.mkdir(parents=True, exist_ok=True)
    for epoch in range(epochs):
        model.train()
        total_loss = 0.0
        steps_run = 0
        optimizer.zero_grad(set_to_none=True)

        for step, (x, y) in enumerate(loader):
            x, y = x.to(device), y.to(device)
            with torch.amp.autocast("cuda", enabled=use_amp, dtype=torch.float16):
                _, loss = model(x, y)
            if loss is None:
                raise RuntimeError("Expected training loss when targets are provided.")
            scaler.scale(loss / max(1, grad_accum)).backward()

            total_loss += loss.item()
            steps_run += 1

            is_update_step = ((step + 1) % max(1, grad_accum) == 0) or (step + 1 == len(loader))
            if is_update_step:
                if cosine_lr:
                    cur_lr = _cosine_lr(global_update, total_updates, lr, warmup_steps)
                    for group in optimizer.param_groups:
                        group["lr"] = cur_lr
                scaler.unscale_(optimizer)
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                scaler.step(optimizer)
                scaler.update()
                optimizer.zero_grad(set_to_none=True)
                global_update += 1

            if step % 100 == 0 or smoke_test:
                cur_lr = optimizer.param_groups[0]["lr"]
                print(
                    f"[{phase_name}] Epoch {epoch + 1}/{epochs} | Step {step}/{len(loader)} | "
                    f"LR: {cur_lr:.2e} | Loss: {loss.item():.4f}"
                )
            if smoke_test and steps_run >= 2:
                break

        avg_loss = total_loss / max(steps_run, 1)
        print(f"[{phase_name}] Epoch {epoch + 1} complete | Avg Loss: {avg_loss:.4f}")
        if not smoke_test:
            ckpt_path = ckpt_dir / f"{ckpt_prefix}_epoch_{epoch + 1}.pt"
            torch.save(model.state_dict(), ckpt_path)
            print(f"[saved] {ckpt_path}")


def train_scratch(
    corpus_file: Path,
    tokenizer_file: Path,
    ckpt_dir: Path,
    seq_len: int = 512,
    batch_size: int = 32,
    epochs: int = 3,
    lr: float = 5e-4,
    smoke_test: bool = False,
    *,
    dim: int = 512,
    n_layers: int = 8,
    n_heads: int = 8,
    hidden_dim: int = 0,
    vocab_size: int = 16384,
    max_seq_len: int = 1024,
    grad_accum: int = 1,
    warmup_steps: int = 100,
    cosine_lr: bool = False,
    grad_checkpoint: bool = False,
    resume_from: Path | None = None,
    sft_corpus: Path | None = None,
    sft_epochs: int = 2,
    sft_lr: float = 1e-4,
    sft_only: bool = False,
) -> None:
    device = "cuda" if torch.cuda.is_available() else "cpu"

    from transformers import PreTrainedTokenizerFast

    if not tokenizer_file.exists():
        raise FileNotFoundError(
            f"Tokenizer not found at {tokenizer_file}. Run 03_scratch_tokenizer.py or 07_track_a_milestone2_dataset.py."
        )
    tokenizer = PreTrainedTokenizerFast(
        tokenizer_file=str(tokenizer_file),
        pad_token="<|pad|>",  # noqa: S106
        bos_token="<|bos|>",  # noqa: S106
        eos_token="<|eos|>",  # noqa: S106
    )

    eff_vocab = max(vocab_size, len(tokenizer))
    model = DhruvScratchLLM(
        vocab_size=eff_vocab,
        dim=dim,
        n_layers=n_layers,
        n_heads=n_heads,
        max_seq_len=max(max_seq_len, seq_len),
        hidden_dim=hidden_dim or None,
        grad_checkpoint=grad_checkpoint,
    ).to(device)

    if resume_from and resume_from.exists():
        state = torch.load(resume_from, map_location=device, weights_only=True)
        model.load_state_dict(state, strict=True)
        print(f"[resume] loaded weights strictly from {resume_from}")

    param_m = sum(p.numel() for p in model.parameters()) / 1e6
    print(
        f"Initialized DhruvScratchLLM: {param_m:.2f}M params "
        f"(dim={dim}, layers={n_layers}, heads={n_heads}, vocab={eff_vocab}) on {device}"
    )

    if not sft_only:
        _run_training_phase(
            phase_name="pretrain",
            model=model,
            corpus_file=corpus_file,
            tokenizer=tokenizer,
            ckpt_dir=ckpt_dir,
            ckpt_prefix="dhruv_scratch",
            seq_len=seq_len,
            batch_size=batch_size,
            grad_accum=grad_accum,
            epochs=epochs,
            lr=lr,
            warmup_steps=warmup_steps,
            cosine_lr=cosine_lr,
            device=device,
            smoke_test=smoke_test,
        )

    if sft_corpus and sft_corpus.exists():
        _run_training_phase(
            phase_name="sft",
            model=model,
            corpus_file=sft_corpus,
            tokenizer=tokenizer,
            ckpt_dir=ckpt_dir,
            ckpt_prefix="dhruv_scratch_sft",
            seq_len=seq_len,
            batch_size=batch_size,
            grad_accum=grad_accum,
            epochs=sft_epochs,
            lr=sft_lr,
            warmup_steps=min(50, warmup_steps),
            cosine_lr=True,
            device=device,
            smoke_test=smoke_test,
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", type=Path, default=PROCESSED_DIR / "scratch_corpus.txt")
    parser.add_argument("--tokenizer", type=Path, default=PROCESSED_DIR / "dhruv_scratch_tokenizer.json")
    parser.add_argument("--ckpt-dir", type=Path, default=PROCESSED_DIR / "checkpoints")
    parser.add_argument("--seq-len", type=int, default=512)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--grad-accum", type=int, default=1)
    parser.add_argument("--epochs", type=int, default=3)
    parser.add_argument("--lr", type=float, default=5e-4)
    parser.add_argument("--warmup-steps", type=int, default=100)
    parser.add_argument("--cosine-lr", action="store_true")
    parser.add_argument("--dim", type=int, default=512)
    parser.add_argument("--n-layers", type=int, default=8)
    parser.add_argument("--n-heads", type=int, default=8)
    parser.add_argument("--hidden-dim", type=int, default=0, help="0 uses legacy int(dim * 2.7)")
    parser.add_argument("--vocab-size", type=int, default=16384)
    parser.add_argument("--max-seq-len", type=int, default=1024)
    parser.add_argument("--grad-checkpoint", action="store_true")
    parser.add_argument("--resume-from", type=Path, default=None)
    parser.add_argument("--sft-corpus", type=Path, default=None)
    parser.add_argument("--sft-epochs", type=int, default=2)
    parser.add_argument("--sft-lr", type=float, default=1e-4)
    parser.add_argument("--sft-only", action="store_true")
    parser.add_argument("--smoke-test", action="store_true", help="Run 2 fast steps to verify model & gradients")
    args = parser.parse_args(argv)

    train_scratch(
        corpus_file=args.corpus,
        tokenizer_file=args.tokenizer,
        ckpt_dir=args.ckpt_dir,
        seq_len=args.seq_len,
        batch_size=args.batch_size,
        epochs=args.epochs,
        lr=args.lr,
        smoke_test=args.smoke_test,
        dim=args.dim,
        n_layers=args.n_layers,
        n_heads=args.n_heads,
        hidden_dim=args.hidden_dim,
        vocab_size=args.vocab_size,
        max_seq_len=args.max_seq_len,
        grad_accum=args.grad_accum,
        warmup_steps=args.warmup_steps,
        cosine_lr=args.cosine_lr,
        grad_checkpoint=args.grad_checkpoint,
        resume_from=args.resume_from,
        sft_corpus=args.sft_corpus,
        sft_epochs=args.sft_epochs,
        sft_lr=args.sft_lr,
        sft_only=args.sft_only,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
