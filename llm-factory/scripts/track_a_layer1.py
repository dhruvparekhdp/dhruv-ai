"""Track A Layer 1: Data Cleanup, Digit-Split BPE Tokenizer, and Shared PromptProcessor.

Used identically by both Track A training (pretrain + SFT) and EC2 inference (dashboard.py)
so tokenization, special tokens, chat formatting, and assistant-only loss masking match 100%.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

SPECIAL_TOKENS: list[str] = [
    "<|pad|>",
    "<|bos|>",
    "<|eos|>",
    "<|system|>",
    "<|user|>",
    "<|assistant|>",
    "<|end|>",
    "<think>",
    "</think>",
]

DEFAULT_SYSTEM_PROMPT = (
    "You are DhruvScratchLLM, a helpful, polite AI assistant built by Dhruv Parekh. "
    "Answer greetings naturally. For math, science, and logic, think step by step inside <think>...</think>."
)

NOISE_WORDS = frozenset(
    {"salary", "alcohol", "wine", "beer", "cigarette", "divorce", "dating", "gambling", "nsfw"}
)
_HTML_RE = re.compile(r"<(?!/?think\b)[^>]+>")
_URL_RE = re.compile(r"https?://\S+")
_MULTI_WS_RE = re.compile(r"[ \t]+")


def clean_text(text: str) -> str:
    """Normalize whitespace and strip stray HTML tags/URLs while keeping <think> tags."""
    cleaned = _HTML_RE.sub(" ", str(text or ""))
    cleaned = _URL_RE.sub(" ", cleaned)
    cleaned = cleaned.replace("\r\n", "\n").replace("\r", "\n")
    cleaned = _MULTI_WS_RE.sub(" ", cleaned)
    return cleaned.strip()


def validate_sft_record(prompt: str, answer: str, think: str = "") -> tuple[bool, str]:
    """Check whether a Track A SFT example is clean, safe, and structurally valid."""
    p = clean_text(prompt)
    a = clean_text(answer)
    t = clean_text(think)
    if len(p) < 2 or len(a) < 1:
        return False, "empty_prompt_or_answer"
    combined_low = f"{p} {a} {t}".lower()
    if any(w in combined_low for w in NOISE_WORDS):
        return False, "off_topic_noise"
    if "<think>" in a and "</think>" not in a:
        return False, "unclosed_think_tag"
    # Reject non-ASCII mojibake bursts (allow standard punctuation/Indian currency)
    non_ascii = sum(1 for ch in combined_low if ord(ch) > 127)
    if non_ascii > max(6, int(len(combined_low) * 0.15)):
        return False, "high_non_ascii"
    return True, "ok"


def clean_and_audit_jsonl(
    inputs: list[Path],
    out_path: Path,
) -> dict[str, Any]:
    """Clean, validate, and deduplicate Track A SFT JSONL files."""
    kept: list[dict[str, Any]] = []
    seen_prompts: set[str] = set()
    rejected: dict[str, int] = {}

    for path in inputs:
        if not path.exists():
            continue
        with path.open(encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                row = json.loads(line)
                convs = row.get("conversations") or []
                if len(convs) < 2:
                    rejected["bad_conversations"] = rejected.get("bad_conversations", 0) + 1
                    continue
                prompt = clean_text(convs[0].get("value", ""))
                raw_gpt = clean_text(convs[1].get("value", ""))
                think = ""
                answer = raw_gpt
                if "<think>" in raw_gpt and "</think>" in raw_gpt:
                    think = raw_gpt.split("<think>", 1)[1].split("</think>", 1)[0].strip()
                    answer = raw_gpt.split("</think>", 1)[1].strip()
                elif "<think>" in raw_gpt:
                    rejected["unclosed_think_tag"] = rejected.get("unclosed_think_tag", 0) + 1
                    continue

                ok, reason = validate_sft_record(prompt, answer, think)
                if not ok:
                    rejected[reason] = rejected.get(reason, 0) + 1
                    continue

                dedup_key = prompt.lower().strip()
                if dedup_key in seen_prompts:
                    rejected["duplicate_prompt"] = rejected.get("duplicate_prompt", 0) + 1
                    continue
                seen_prompts.add(dedup_key)

                body = f"<think>{think}</think>\n{answer}" if think else answer
                kept.append(
                    {
                        "id": row.get("id") or f"clean-{len(kept) + 1:05d}",
                        "domain": row.get("domain", "general"),
                        "conversations": [
                            {"from": "human", "value": prompt},
                            {"from": "gpt", "value": body},
                        ],
                    }
                )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as f:
        for r in kept:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return {"kept": len(kept), "rejected": rejected, "out_path": str(out_path)}


def train_track_a_tokenizer(
    texts: list[str],
    out_path: Path,
    *,
    vocab_size: int = 16384,
) -> Any:
    """Train a ByteLevel BPE tokenizer with individual digit splitting and atomic special tokens."""
    from tokenizers import AddedToken, Tokenizer, decoders, models, pre_tokenizers, trainers

    tok = Tokenizer(models.BPE(unk_token="<|pad|>"))
    tok.pre_tokenizer = pre_tokenizers.Sequence(
        [
            pre_tokenizers.Digits(individual_digits=True),
            pre_tokenizers.ByteLevel(add_prefix_space=False),
        ]
    )
    tok.decoder = decoders.ByteLevel()

    trainer = trainers.BpeTrainer(
        vocab_size=vocab_size,
        min_frequency=2,
        special_tokens=SPECIAL_TOKENS,
        initial_alphabet=pre_tokenizers.ByteLevel.alphabet(),
    )
    tok.train_from_iterator(texts, trainer=trainer)
    tok.add_special_tokens([AddedToken(t, special=True) for t in SPECIAL_TOKENS])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tok.save(str(out_path))
    return tok


class PromptProcessor:
    """Shared chat formatter and SFT tensor/loss-mask builder for Track A."""

    def __init__(self, system_prompt: str = DEFAULT_SYSTEM_PROMPT) -> None:
        self.system_prompt = system_prompt

    @staticmethod
    def normalize_input(prompt: str) -> str:
        return _MULTI_WS_RE.sub(" ", str(prompt or "").strip())

    def format_chat(
        self,
        history: list[dict[str, str]],
        *,
        add_generation_prompt: bool = True,
        max_history_turns: int = 6,
    ) -> str:
        parts = [f"<|system|>{self.system_prompt}<|end|>"]
        for msg in history[-max_history_turns:]:
            role = (msg.get("role") or "user").lower()
            content = self.normalize_input(msg.get("content", ""))
            if not content:
                continue
            tag = "<|assistant|>" if role == "assistant" else "<|user|>"
            parts.append(f"{tag}{content}<|end|>")
        joined = "\n".join(parts)
        return f"{joined}\n<|assistant|>" if add_generation_prompt else joined

    def format_sft_pair(self, prompt: str, answer: str, think: str = "") -> tuple[str, str]:
        p = self.normalize_input(prompt)
        prefix = f"<|system|>{self.system_prompt}<|end|>\n<|user|>{p}<|end|>\n<|assistant|>"
        body = f"<think>{think.strip()}</think>\n{answer.strip()}" if think.strip() else answer.strip()
        full = f"{prefix}{body}<|end|>"
        return prefix, full

    def encode_sft_example(
        self,
        tok: Any,
        prompt: str,
        answer: str,
        think: str = "",
        *,
        seq_len: int = 256,
    ) -> tuple[list[int], list[int]]:
        """Encode (x, y) token lists with -100 masking on system/user prompt and padding."""
        pad_id = tok.token_to_id("<|pad|>") or 0
        prefix, full = self.format_sft_pair(prompt, answer, think)
        p_ids = tok.encode(prefix).ids
        f_ids = tok.encode(full).ids[: seq_len + 1]
        valid_len = max(0, len(f_ids) - 1)
        padded = f_ids + [pad_id] * max(0, (seq_len + 1) - len(f_ids))
        x = padded[:seq_len]
        y = padded[1 : seq_len + 1]

        # y[i] is the target when model sees x[0..i]. Mask all targets before the first assistant token.
        mask_until = min(max(0, len(p_ids) - 1), valid_len)
        for i in range(mask_until):
            y[i] = -100
        for i in range(valid_len, seq_len):
            y[i] = -100
        return x, y


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[2]
    comm_jsonl = root / "llm-factory" / "data" / "processed" / "track_a_comm_skills.jsonl"
    cleaned_out = root / "llm-factory" / "data" / "processed" / "track_a_comm_clean.jsonl"
    audit = clean_and_audit_jsonl([comm_jsonl], cleaned_out)
    print("[Layer 1 Data Audit]", json.dumps(audit, indent=2))

    # Build a small local demo tokenizer on comm_skills + scratch_corpus to verify digit-split & loss mask
    corpus_texts = []
    scratch_txt = root / "llm-factory" / "data" / "kaggle_dataset" / "track_a" / "scratch_corpus.txt"
    if scratch_txt.exists():
        corpus_texts.extend(scratch_txt.read_text(encoding="utf-8").splitlines())
    if cleaned_out.exists():
        with cleaned_out.open(encoding="utf-8") as f:
            for line in f:
                d = json.loads(line)
                corpus_texts.extend(c["value"] for c in d["conversations"])

    demo_tok_path = root / "llm-factory" / "data" / "processed" / "track_a_layer1_demo_tokenizer.json"
    tok = train_track_a_tokenizer(corpus_texts, demo_tok_path, vocab_size=4096)
    proc = PromptProcessor()

    print("\n[Layer 1 Digit-Split Check]")
    for sample in ("hi", "what is 12 + 10?", "120 + 15", "what is internet?"):
        enc = tok.encode(sample)
        print(f"  {sample!r:22s} -> tokens={enc.tokens}")

    print("\n[Layer 1 Assistant-Only Loss Mask Check]")
    x_ids, y_ids = proc.encode_sft_example(tok, "what is 12 + 10?", "22.", think="12 + 10 = 22.", seq_len=64)
    for idx, (xi, yi) in enumerate(zip(x_ids, y_ids)):
        if xi == tok.token_to_id("<|pad|>") and yi == -100:
            break
        xt = tok.id_to_token(xi)
        yt = "MASK(-100)" if yi == -100 else tok.id_to_token(yi)
        print(f"  pos={idx:02d} | in={xt!r:14s} -> target={yt}")
