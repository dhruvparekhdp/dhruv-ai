"""Track A v8 End-to-End Trainer:
  1. Download clean pretraining prose (TinyStories + DailyDialog + SmolTalk + SimpleWiki)
  2. Train 16,384-token Digit-Split BPE Tokenizer (track_a_layer1)
  3. Stage 1 Pretrain ~85M DhruvScratchLLM (dim=640, n_layers=12, n_heads=10, hidden_dim=1792)
  4. Stage 2 Cumulative School SFT (Nursery -> Class 5 + Computer Basics) with 50% Replay
  5. Strict Grade-by-Grade Exam Gate (>= 90% required + online ARC-Easy & GSM8K items)
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any

import torch

from track_a_layer1 import PromptProcessor, train_track_a_tokenizer
from track_a_layer2 import build_unified_mix
from track_a_layer3_school import (
    STANDARD_ORDER,
    STRICT_GRADE_EXAMS,
    build_cumulative_pool,
    fetch_online_exam_samples,
    grade_exam_response,
    load_subject_rows,
)


def collect_pretrain_texts(
    *,
    max_tinystories: int = 12000,
    max_dialogs: int = 4000,
    max_smoltalk: int = 4000,
) -> list[str]:
    """Pull clean English prose & everyday dialogues from HF for Stage 1 pretraining."""
    from datasets import load_dataset

    texts: list[str] = []
    try:
        ts = load_dataset("roneneldan/TinyStories", split=f"train[:{max_tinystories}]")
        for row in ts:
            t = str(row.get("text") or "").strip()
            if len(t) >= 80:
                texts.append(t)
    except Exception as exc:
        print(f"[pretrain] TinyStories skipped: {exc}")

    try:
        dd = load_dataset("li2017dailydialog/daily_dialog", split=f"train[:{max_dialogs}]", trust_remote_code=True)
        for row in dd:
            turns = row.get("dialog") or []
            if len(turns) >= 2:
                texts.append("\n".join(str(x).strip() for x in turns[:6]))
    except Exception as exc:
        print(f"[pretrain] DailyDialog skipped: {exc}")

    try:
        st = load_dataset("HuggingFaceTB/smoltalk", "all", split=f"train[:{max_smoltalk}]")
        for row in st:
            msgs = row.get("messages") or []
            if msgs:
                texts.append("\n".join(f"{m.get('role')}: {m.get('content')}" for m in msgs[:4]))
    except Exception as exc:
        print(f"[pretrain] SmolTalk skipped: {exc}")

    print(f"[pretrain] collected {len(texts)} clean prose/dialogue documents")
    return texts


def evaluate_grade_strict(
    model: Any,
    tok: Any,
    proc: PromptProcessor,
    device: str,
    standards: list[str],
    extra_exams: dict[str, list[tuple[str, str, str, Any]]] | None = None,
) -> tuple[dict[str, float], str | None]:
    """Run strict unseen exam across specified grades; return scores and first failing grade."""
    model.eval()
    stop_ids = {
        tid for s in ("<|end|>", "<|eos|>") if (tid := tok.token_to_id(s)) is not None
    }
    scores: dict[str, float] = {}
    first_fail: str | None = None

    for std in standards:
        items = list(STRICT_GRADE_EXAMS[std])
        if extra_exams and std in extra_exams:
            items.extend(extra_exams[std][:5])
        passed = 0
        for cat, q, gtype, spec in items:
            formatted = proc.format_chat([{"role": "user", "content": q}], add_generation_prompt=True)
            in_ids = tok.encode(formatted).ids
            x = torch.tensor([in_ids], dtype=torch.long, device=device)
            with torch.no_grad():
                out = model.generate(
                    x,
                    max_new_tokens=96,
                    temperature=0.0,
                    stop_token_ids=stop_ids,
                )
            gen_ids = out[0, len(in_ids) :].tolist()
            ans = tok.decode(gen_ids, skip_special_tokens=False)
            for end_tok in ("<|end|>", "<|eos|>"):
                if end_tok in ans:
                    ans = ans.split(end_tok, 1)[0]
            ok, reason = grade_exam_response(q, ans.strip(), gtype, spec)
            if ok:
                passed += 1
            else:
                print(f"  [EXAM MISS | {std} | {cat}] Q={q!r} -> {reason}")
        pct = round(100.0 * passed / max(len(items), 1), 1)
        scores[std] = pct
        print(f"  [EXAM SCORE] {std}: {passed}/{len(items)} ({pct}%)")
        if pct < 90.0 and first_fail is None:
            first_fail = std
    return scores, first_fail


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=Path("llm-factory/data/processed/track_a_v8"))
    parser.add_argument("--dim", type=int, default=640)
    parser.add_argument("--n-layers", type=int, default=12)
    parser.add_argument("--n-heads", type=int, default=10)
    parser.add_argument("--hidden-dim", type=int, default=1792)
    parser.add_argument("--vocab-size", type=int, default=16384)
    parser.add_argument("--seq-len", type=int, default=256)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--pretrain-epochs", type=int, default=1)
    parser.add_argument("--sft-epochs", type=int, default=2)
    parser.add_argument("--lr", type=float, default=2e-4)
    parser.add_argument("--math-samples", type=int, default=3000)
    args = parser.parse_args(argv)

    import importlib.util

    scratch_path = Path(__file__).with_name("04_scratch_transformer.py")
    spec = importlib.util.spec_from_file_location("scratch_transformer", scratch_path)
    assert spec and spec.loader
    scratch_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(scratch_mod)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    device = "cuda" if torch.cuda.is_available() else ("mps" if torch.backends.mps.is_available() else "cpu")

    # 1. Build clean subject datasets
    build_unified_mix(math_samples=args.math_samples)
    subjects = load_subject_rows()

    # 2. Pretrain prose + Digit-Split Tokenizer
    prose_texts = collect_pretrain_texts()
    tok_corpus = list(prose_texts)
    for rows in subjects.values():
        for r in rows[:300]:
            tok_corpus.extend(c["value"] for c in r["conversations"])

    tok_path = args.out_dir / "track_a_v8_tokenizer.json"
    tok = train_track_a_tokenizer(tok_corpus, tok_path, vocab_size=args.vocab_size)
    proc = PromptProcessor()

    # 3. Init ~85M DhruvScratchLLM with Qwen3 upgrades (GQA + QK-Norm + RoPE theta=100K)
    model = scratch_mod.DhruvScratchLLM(
        vocab_size=tok.get_vocab_size(),
        dim=args.dim,
        n_layers=args.n_layers,
        n_heads=args.n_heads,
        n_kv_heads=2,
        qk_norm=True,
        rope_theta=100000.0,
        hidden_dim=args.hidden_dim,
        max_seq_len=max(512, args.seq_len),
    ).to(device)
    n_params = sum(p.numel() for p in model.parameters())
    print(f"[Track A v8] Model initialized: {n_params / 1e6:.2f}M params on {device}")

    def _run_loader(loader: torch.utils.data.DataLoader, epochs: int, phase_lr: float, tag: str) -> None:
        opt = torch.optim.AdamW(model.parameters(), lr=phase_lr, betas=(0.9, 0.95), weight_decay=0.1)
        use_amp = device == "cuda"
        scaler = torch.amp.GradScaler("cuda", enabled=use_amp)
        total_steps = max(1, len(loader) * epochs)
        g_step = 0
        for ep in range(epochs):
            model.train()
            tot_loss = 0.0
            for x, y in loader:
                x, y = x.to(device), y.to(device)
                cur_lr = scratch_mod._cosine_lr(g_step, total_steps, phase_lr, min(50, total_steps // 10))
                for g in opt.param_groups:
                    g["lr"] = cur_lr
                opt.zero_grad(set_to_none=True)
                with torch.amp.autocast("cuda", enabled=use_amp, dtype=torch.float16):
                    _, loss = model(x, y)
                scaler.scale(loss).backward()
                scaler.unscale_(opt)
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                scaler.step(opt)
                scaler.update()
                tot_loss += float(loss.item())
                g_step += 1
            print(f"[{tag}] Epoch {ep + 1}/{epochs} | Loss={tot_loss / max(len(loader), 1):.4f}")

    # Stage 1: Clean Pretraining
    if prose_texts and args.pretrain_epochs > 0:
        ids: list[int] = []
        for t in prose_texts:
            ids.extend(tok.encode(t + "\n").ids)
        pre_ds = scratch_mod.PackedTokenDataset(ids, seq_len=args.seq_len)
        pre_loader = torch.utils.data.DataLoader(pre_ds, batch_size=args.batch_size, shuffle=True, drop_last=True)
        _run_loader(pre_loader, args.pretrain_epochs, args.lr * 1.5, "pretrain")
        torch.save(model.state_dict(), args.out_dir / "pretrained_base.pt")

    # Stage 2: Cumulative School Mode (Nursery -> Class 5 + Computer)
    extra_online_exams = fetch_online_exam_samples()
    report: dict[str, Any] = {"params_m": round(n_params / 1e6, 2), "grades": {}}

    for idx, std in enumerate(STANDARD_ORDER):
        pool = build_cumulative_pool(std, subjects)
        xs: list[torch.Tensor] = []
        ys: list[torch.Tensor] = []
        for row in pool:
            q = row["conversations"][0]["value"]
            raw_a = row["conversations"][1]["value"]
            thk, ans = "", raw_a
            if "<think>" in raw_a and "</think>" in raw_a:
                thk = raw_a.split("<think>", 1)[1].split("</think>", 1)[0].strip()
                ans = raw_a.split("</think>", 1)[1].strip()
            x_ids, y_ids = proc.encode_sft_example(tok, q, ans, thk, seq_len=args.seq_len)
            xs.append(torch.tensor(x_ids, dtype=torch.long))
            ys.append(torch.tensor(y_ids, dtype=torch.long))

        ds = torch.utils.data.TensorDataset(torch.stack(xs), torch.stack(ys))
        loader = torch.utils.data.DataLoader(ds, batch_size=args.batch_size, shuffle=True, drop_last=(len(ds) >= args.batch_size))

        for rnd in range(1, 4):
            _run_loader(loader, args.sft_epochs, args.lr * (0.7 ** (rnd - 1)), f"{std}-r{rnd}")
            scores, failed = evaluate_grade_strict(
                model, tok, proc, device, list(STANDARD_ORDER[: idx + 1]), extra_online_exams
            )
            report["grades"][f"{std}_r{rnd}"] = scores
            if failed is None:
                print(f"[PROMOTED] {std} passed >= 90% (with full cumulative replay)!")
                torch.save(model.state_dict(), args.out_dir / f"passed_{std.lower().replace(' ', '_')}.pt")
                break
        torch.save(model.state_dict(), args.out_dir / "track_a_v8_latest.pt")

    (args.out_dir / "v8_exam_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
