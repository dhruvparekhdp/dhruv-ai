"""Kaggle 2x T4 Stage 1 (Syllabus Writer) + Stage 2 (Teacher <think> Distillation).

Runs Qwen3-32B (AWQ or 4-bit BNB) with device_map="auto" across 2x T4 GPUs
(30 GB total VRAM) to:
  1. Generate weighted company-domain tasks from repo_context.json (and any
     Stage 4 remediation_topics.jsonl from a previous exam loop).
  2. Solve each task and personal prompt with explicit <think>...</think> traces,
     appending incrementally to teacher_traces.jsonl so Kaggle restarts resume cleanly.

Usage (on Kaggle 2x T4):
    python 02_kaggle_curriculum_gen.py \
        --sharegpt /kaggle/input/dhruv-llm-data/personal_sharegpt.jsonl \
        --repo-context /kaggle/input/dhruv-llm-data/repo_context.json \
        --out /kaggle/working/teacher_traces.jsonl \
        --num-tasks 200
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
from typing import Any

DOMAIN_WEIGHTS: list[tuple[str, float, str]] = [
    (
        "python_engineering",
        0.30,
        "Python 3.12, FastAPI, async SQLAlchemy 2.0, pytest, ruff, mypy strict typing, clean boundaries.",
    ),
    (
        "dhruv_ai_agency",
        0.25,
        "dhruv-ai multi-agent orchestrator, Agency Studio digital marketing funnels, SEO, vault synthesis, "
        "English/Hinglish support.",
    ),
    (
        "crypto_signal_engine",
        0.20,
        "crypto-signal-engine: order-book wall vetoes, 4h/8h swing validation, >=2:1 R:R cost-floor checks, "
        "risk gates.",
    ),
    (
        "nse_trade",
        0.15,
        "NSE-TRADE: Angel One SmartAPI MIS/CNC setups, Indian RSS headline filtering, RBI/SEBI context, "
        "kill-switch & guard checks.",
    ),
    (
        "general_reasoning",
        0.10,
        "First-principles systems debugging, architecture trade-offs, and structured <think> reasoning.",
    ),
]


def load_teacher_model(model_id: str) -> tuple[Any, Any]:
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

    token = os.environ.get("HF_TOKEN")
    tokenizer = AutoTokenizer.from_pretrained(model_id, token=token)

    kwargs: dict[str, Any] = {
        "device_map": "auto",
        "token": token,
        "low_cpu_mem_usage": True,
    }
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token = tokenizer.eos_token
    tokenizer.padding_side = "left"
    upper_id = model_id.upper()
    if "BNB-4BIT" in upper_id or "AWQ" in upper_id:
        kwargs["dtype"] = torch.float16
    else:
        kwargs["quantization_config"] = BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_compute_dtype=torch.float16,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_use_double_quant=True,
        )
    if torch.cuda.is_available():
        gpu_count = torch.cuda.device_count()
        if gpu_count >= 2:
            # Keep ~4.5 GiB headroom on GPU 0 for embeddings, KV cache, and SDPA activations
            kwargs["max_memory"] = {0: "10GiB", **dict.fromkeys(range(1, gpu_count), "13GiB")}
        else:
            kwargs["max_memory"] = {0: "13GiB"}

    model = AutoModelForCausalLM.from_pretrained(model_id, **kwargs)
    model.eval()
    return model, tokenizer


def chat_generate(
    model: Any,
    tokenizer: Any,
    system: str,
    user_prompt: str,
    max_new_tokens: int = 1024,
    temperature: float = 0.4,
) -> str:
    import torch

    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": user_prompt},
    ]
    text = tokenizer.apply_chat_template(
        messages,
        tokenize=False,
        add_generation_prompt=True,
    )
    inputs = tokenizer(text, return_tensors="pt", truncation=True, max_length=2048).to(model.device)
    with torch.no_grad():
        output_ids = model.generate(
            **inputs,
            max_new_tokens=max_new_tokens,
            temperature=temperature,
            do_sample=temperature > 0,
            top_p=0.9,
            pad_token_id=tokenizer.eos_token_id,
        )
    generated = output_ids[0][inputs["input_ids"].shape[1] :]
    return tokenizer.decode(generated, skip_special_tokens=True).strip()


def chat_generate_batch(
    model: Any,
    tokenizer: Any,
    system: str,
    user_prompts: list[str],
    max_new_tokens: int = 512,
    temperature: float = 0.3,
) -> list[str]:
    import torch

    if not user_prompts:
        return []
    texts = [
        tokenizer.apply_chat_template(
            [{"role": "system", "content": system}, {"role": "user", "content": p}],
            tokenize=False,
            add_generation_prompt=True,
        )
        for p in user_prompts
    ]
    inputs = tokenizer(
        texts,
        return_tensors="pt",
        padding=True,
        truncation=True,
        max_length=1536,
    ).to(model.device)
    prompt_len = inputs["input_ids"].shape[1]
    with torch.no_grad():
        output_ids = model.generate(
            **inputs,
            max_new_tokens=max_new_tokens,
            temperature=temperature,
            do_sample=temperature > 0,
            top_p=0.9,
            pad_token_id=tokenizer.pad_token_id,
        )
    return [
        tokenizer.decode(output_ids[i][prompt_len:], skip_special_tokens=True).strip()
        for i in range(len(user_prompts))
    ]


def prompt_hash(text: str) -> str:
    return hashlib.sha256(text.strip().encode("utf-8")).hexdigest()[:16]


def load_seen_hashes(out_path: Path) -> set[str]:
    seen: set[str] = set()
    if not out_path.exists():
        return seen
    for line in out_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
            if row.get("prompt_hash"):
                seen.add(row["prompt_hash"])
        except json.JSONDecodeError:
            continue
    return seen


def build_syllabus(
    model: Any,
    tokenizer: Any,
    repo_context: list[dict[str, str]],
    num_tasks: int,
    remediation_path: Path | None,
) -> list[dict[str, str]]:
    context_summary = "\n\n".join(
        f"[{doc['repo']} :: {doc['path']}]\n{doc['content'][:700]}"
        for doc in repo_context[:6]
    )
    tasks: list[dict[str, str]] = []

    if remediation_path and remediation_path.exists():
        for line in remediation_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            item = json.loads(line)
            tasks.append(
                {
                    "domain": item.get("domain", "remediation"),
                    "prompt": str(item["prompt"]),
                }
            )
        print(f"[stage 1] loaded {len(tasks)} remediation tasks from {remediation_path}")

    for domain, weight, focus in DOMAIN_WEIGHTS:
        count = max(1, round(num_tasks * weight))
        batch_size = 10
        generated_for_domain = 0
        while generated_for_domain < count:
            ask = min(batch_size, count - generated_for_domain)
            sys_msg = (
                "You are the Syllabus Writer for Dhruv's One-Man AI Company. "
                "Output strictly a JSON array of strings, where each string is a concrete, "
                "challenging engineering or trading task."
            )
            usr_msg = (
                f"Domain: {domain}\nFocus: {focus}\n\n"
                f"Project Context:\n{context_summary}\n\n"
                f"Generate {ask} distinct, practical tasks (JSON array of strings only)."
            )
            raw = chat_generate(model, tokenizer, sys_msg, usr_msg, max_new_tokens=768, temperature=0.6)
            start, end = raw.find("["), raw.rfind("]")
            if start != -1 and end > start:
                try:
                    items = json.loads(raw[start : end + 1])
                    for q in items:
                        if isinstance(q, str) and len(q.strip()) > 15:
                            tasks.append({"domain": domain, "prompt": q.strip()})
                            generated_for_domain += 1
                    continue
                except json.JSONDecodeError:
                    pass
            generated_for_domain += ask  # avoid infinite loop on parse failure

    print(f"[stage 1] total syllabus tasks prepared: {len(tasks)}")
    return tasks


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--teacher-model", default="unsloth/Qwen3-32B-bnb-4bit")
    parser.add_argument("--hf-dataset", default="", help="Optional HF dataset repo (e.g. dhruvdp/dhruv-llm-data)")
    parser.add_argument(
        "--sharegpt",
        type=Path,
        default=None,
        help="all_3_types_combined.jsonl or personal_sharegpt.jsonl",
    )
    parser.add_argument("--repo-context", type=Path, default=None, help="repo_context.json")
    parser.add_argument("--remediation", type=Path, default=None, help="Optional Stage 4 remediation_topics.jsonl")
    parser.add_argument("--seed-traces", type=Path, default=None, help="Optional partial teacher_traces.jsonl to resume")
    parser.add_argument("--out", type=Path, default=Path("teacher_traces.jsonl"))
    parser.add_argument("--num-tasks", type=int, default=400)
    parser.add_argument("--max-personal", type=int, default=500)
    parser.add_argument("--batch-size", type=int, default=6)
    parser.add_argument("--max-new-tokens", type=int, default=512)
    args = parser.parse_args(argv)

    if args.hf_dataset:
        from huggingface_hub import snapshot_download

        local_ds = Path(
            snapshot_download(
                repo_id=args.hf_dataset,
                repo_type="dataset",
                token=os.environ.get("HF_TOKEN"),
                local_dir=str(Path("hf_data_cache")),
            )
        )
        if args.sharegpt is None:
            args.sharegpt = local_ds / "data" / "all_3_types_combined.jsonl"
        if args.repo_context is None:
            args.repo_context = local_ds / "context" / "repo_context.json"

    if args.sharegpt is None or args.repo_context is None:
        raise SystemExit("Provide either --hf-dataset or both --sharegpt and --repo-context")

    repo_context = json.loads(args.repo_context.read_text(encoding="utf-8")) if args.repo_context.exists() else []
    personal_prompts: list[dict[str, str]] = []
    if args.sharegpt.exists():
        for line in args.sharegpt.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            if row.get("data_type") == "track_a_curriculum":
                continue
            convs = row.get("conversations") or []
            if convs and convs[0].get("from") == "human":
                personal_prompts.append(
                    {"domain": f"personal:{row.get('source', 'export')}", "prompt": convs[0]["value"]}
                )
            if len(personal_prompts) >= args.max_personal:
                break

    model, tokenizer = load_teacher_model(args.teacher_model)
    syllabus_tasks = build_syllabus(model, tokenizer, repo_context, args.num_tasks, args.remediation)
    all_tasks = syllabus_tasks + personal_prompts

    args.out.parent.mkdir(parents=True, exist_ok=True)
    if args.seed_traces and args.seed_traces.exists() and not args.out.exists():
        import shutil

        shutil.copy2(args.seed_traces, args.out)
    seen = load_seen_hashes(args.out)
    pending_tasks = [t for t in all_tasks if prompt_hash(t["prompt"]) not in seen]
    print(
        f"[stage 2] resuming with {len(seen)} completed traces; "
        f"{len(pending_tasks)} remaining / {len(all_tasks)} total prompts (batch_size={args.batch_size})"
    )

    teacher_system = (
        "You are Dhruv's Senior Principal Engineer and Risk Strategist. "
        "Always reason step-by-step inside <think>...</think> tags before giving a concise, "
        "production-accurate final answer. Never fabricate APIs, credentials, or prices."
    )

    import torch

    written = 0
    bs = max(1, args.batch_size)
    with args.out.open("a", encoding="utf-8") as fh:
        for start in range(0, len(pending_tasks), bs):
            chunk = pending_tasks[start : start + bs]
            prompts = [t["prompt"] for t in chunk]
            try:
                answers = chat_generate_batch(
                    model,
                    tokenizer,
                    teacher_system,
                    prompts,
                    max_new_tokens=args.max_new_tokens,
                    temperature=0.3,
                )
            except torch.cuda.OutOfMemoryError:
                torch.cuda.empty_cache()
                answers = [
                    chat_generate(
                        model,
                        tokenizer,
                        teacher_system,
                        p,
                        max_new_tokens=args.max_new_tokens,
                        temperature=0.3,
                    )
                    for p in prompts
                ]

            for task, answer in zip(chunk, answers, strict=True):
                p_hash = prompt_hash(task["prompt"])
                if "<think>" not in answer:
                    answer = f"<think>Analyzed domain requirements for {task['domain']}.</think>\n{answer}"
                record = {
                    "prompt_hash": p_hash,
                    "domain": task["domain"],
                    "conversations": [
                        {"from": "human", "value": task["prompt"]},
                        {"from": "gpt", "value": answer},
                    ],
                }
                fh.write(json.dumps(record, ensure_ascii=False) + "\n")
                seen.add(p_hash)
                written += 1
            fh.flush()
            done_cnt = min(start + len(chunk), len(pending_tasks))
            print(f"[stage 2] processed {done_cnt}/{len(pending_tasks)} pending (new written: {written})")

    print(f"[done] wrote {written} new traces to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
