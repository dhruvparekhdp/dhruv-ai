"""Kaggle 2x T4 Stage 4: Automated AST/JSON + Qwen3-32B Board Exam & Remediation Loop.

Evaluates the fine-tuned Qwen3.5-9B student on 50-100 unseen tasks:
1. Auto-fails Python code blocks that fail ast.parse() -> 0/10.
2. Auto-fails JSON code blocks that fail json.loads() -> 0/10.
3. Grades reasoning depth and domain accuracy (0-10) using Qwen3-32B.
4. Writes exam_report.json and remediation_topics.jsonl for any item < 8/10.

Usage (on Kaggle 2x T4):
    python 06_kaggle_examiner.py \
        --student-model dhruvparekhdp/dhruv-ai-qwen35-9b \
        --examiner-model Qwen/Qwen3-32B-AWQ \
        --num-questions 60 \
        --out-dir /kaggle/working/exam
"""

from __future__ import annotations

import argparse
import ast
import json
import os
import re
from pathlib import Path
from typing import Any

PYTHON_BLOCK_RE = re.compile(r"```python\s*(.*?)```", re.DOTALL | re.IGNORECASE)
JSON_BLOCK_RE = re.compile(r"```json\s*(.*?)```", re.DOTALL | re.IGNORECASE)

DEFAULT_EXAM_BANK = [
    (
        "python_engineering",
        "Write a FastAPI dependency and async SQLAlchemy 2.0 endpoint that reads a user profile "
        "by ID and raises HTTP 404 when missing. Include valid Python only.",
    ),
    (
        "dhruv_ai_agency",
        "Draft a JSON SEO & content funnel brief for a SaaS client with target_persona, "
        "hook_hinglish, and cta_steps keys. Return valid JSON.",
    ),
    (
        "crypto_signal_engine",
        "Explain how an order-book wall veto and a 2:1 R:R cost-floor check prevent false "
        "4h swing entries. Include <think> reasoning.",
    ),
    (
        "nse_trade",
        "Write a Python guard function for NSE MIS/CNC trades that blocks orders when daily "
        "loss exceeds max_drawdown or kill_switch is True.",
    ),
    (
        "general_reasoning",
        "Compare context isolation per mission vs a single global chat buffer when "
        "orchestrating specialist agents.",
    ),
]


def load_4bit_model(model_id: str) -> tuple[Any, Any]:
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

    token = os.environ.get("HF_TOKEN")
    tokenizer = AutoTokenizer.from_pretrained(model_id, token=token)
    kwargs: dict[str, Any] = {"device_map": "auto", "token": token, "low_cpu_mem_usage": True}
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
            kwargs["max_memory"] = {0: "10GiB", **dict.fromkeys(range(1, gpu_count), "13GiB")}
        else:
            kwargs["max_memory"] = {0: "13GiB"}

    model = AutoModelForCausalLM.from_pretrained(model_id, **kwargs)
    model.eval()
    return model, tokenizer


def run_chat(model: Any, tokenizer: Any, system: str, prompt: str, max_new_tokens: int = 1024) -> str:
    import torch

    text = tokenizer.apply_chat_template(
        [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
        tokenize=False,
        add_generation_prompt=True,
    )
    inputs = tokenizer(text, return_tensors="pt", truncation=True, max_length=2048).to(model.device)
    with torch.no_grad():
        out = model.generate(
            **inputs,
            max_new_tokens=max_new_tokens,
            temperature=0.2,
            do_sample=True,
            pad_token_id=tokenizer.eos_token_id,
        )
    return tokenizer.decode(out[0][inputs["input_ids"].shape[1] :], skip_special_tokens=True).strip()


def deterministic_syntax_check(answer: str) -> str | None:
    """Return failure reason if Python AST or JSON blocks are invalid, else None."""
    for idx, block in enumerate(PYTHON_BLOCK_RE.findall(answer), 1):
        try:
            ast.parse(block)
        except SyntaxError as exc:
            return f"python_ast_error_block_{idx}: {exc.msg} (line {exc.lineno})"

    for idx, block in enumerate(JSON_BLOCK_RE.findall(answer), 1):
        try:
            json.loads(block)
        except json.JSONDecodeError as exc:
            return f"json_decode_error_block_{idx}: {exc.msg}"

    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--student-model", required=True, help="HF repo or local path of fine-tuned Qwen3.5-9B")
    parser.add_argument("--examiner-model", default="unsloth/Qwen3-32B-bnb-4bit")
    parser.add_argument("--exam-file", type=Path, default=None, help="Optional JSONL of {domain, prompt}")
    parser.add_argument("--num-questions", type=int, default=50)
    parser.add_argument("--out-dir", type=Path, default=Path("exam_results"))
    args = parser.parse_args(argv)

    questions: list[tuple[str, str]] = []
    if args.exam_file and args.exam_file.exists():
        for line in args.exam_file.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                questions.append((row.get("domain", "general"), row["prompt"]))
    else:
        questions = list(DEFAULT_EXAM_BANK)
    questions = questions[: args.num_questions]

    print(f"[1/2] Generating student answers ({len(questions)} questions)...")
    student_model, student_tok = load_4bit_model(args.student_model)
    student_system = "You are Dhruv's personal AI company brain. Think step by step in <think>...</think>."
    responses: list[dict[str, Any]] = []
    for domain, prompt in questions:
        reply = run_chat(student_model, student_tok, student_system, prompt)
        syntax_err = deterministic_syntax_check(reply)
        responses.append({"domain": domain, "prompt": prompt, "reply": reply, "syntax_error": syntax_err})

    del student_model
    import gc

    import torch

    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()

    print("[2/2] Grading with Board Examiner...")
    exam_model, exam_tok = load_4bit_model(args.examiner_model)
    examiner_system = (
        "You are a strict Board Examiner. Grade the student's answer from 0 to 10 for technical "
        "accuracy, domain compliance, and <think> reasoning depth. Return JSON only: "
        '{"score": <int 0-10>, "reason": "<short explanation>"}'
    )

    report: list[dict[str, Any]] = []
    remediation: list[dict[str, str]] = []
    for item in responses:
        if item["syntax_error"]:
            score = 0
            reason = f"Auto-fail: {item['syntax_error']}"
        else:
            verdict_raw = run_chat(
                exam_model,
                exam_tok,
                examiner_system,
                f"Domain: {item['domain']}\nQuestion: {item['prompt']}\n\nStudent Answer:\n{item['reply']}",
                max_new_tokens=256,
            )
            score, reason = 5, verdict_raw[:200]
            start, end = verdict_raw.find("{"), verdict_raw.rfind("}")
            if start != -1 and end > start:
                try:
                    parsed = json.loads(verdict_raw[start : end + 1])
                    score = int(parsed.get("score", 5))
                    reason = str(parsed.get("reason", ""))
                except (ValueError, json.JSONDecodeError):
                    pass

        entry = {**item, "score": score, "reason": reason}
        report.append(entry)
        if score < 8:
            remediation.append({"domain": item["domain"], "prompt": item["prompt"], "reason": reason})

    args.out_dir.mkdir(parents=True, exist_ok=True)
    avg = sum(r["score"] for r in report) / max(len(report), 1)
    report_path = args.out_dir / "exam_report.json"
    report_path.write_text(
        json.dumps({"average_score": round(avg, 2), "total": len(report), "results": report}, indent=2),
        encoding="utf-8",
    )
    remed_path = args.out_dir / "remediation_topics.jsonl"
    with remed_path.open("w", encoding="utf-8") as fh:
        for row in remediation:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")

    print(f"[done] Average Score: {avg:.2f}/10 | Remediation items (<8): {len(remediation)}")
    print(f"Report: {report_path}")
    print(f"Remediation: {remed_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
