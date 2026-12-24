"""Track A Layer 3: Cumulative School Mode Trainer (Nursery -> Class 5 + Computer)
with 50% Cumulative Replay and Strict Unseen Grade-by-Grade Exam Papers.

Architecture:
  1. Pretrain ~85M DhruvScratchLLM (or custom dims) on TinyStories + DailyDialog + SmolTalk + NCERT prose.
  2. Train grade-by-grade (Nursery -> Class 1 -> Class 2 -> Class 3 -> Class 4 -> Class 5):
     - Each batch mixes 50% current grade + 50% cumulative replay (always including communication).
     - Strict unseen exam paper (rephrased + online HF ARC-Easy / GSM8K elementary items) after each grade.
     - Must score >= 90% on BOTH the current grade exam AND Communication/Replay check to promote.
"""

from __future__ import annotations

import json
import random
import re
from pathlib import Path
from typing import Any

from track_a_layer1 import PromptProcessor, SPECIAL_TOKENS, train_track_a_tokenizer
from track_a_layer2 import SUBJECT_DIR, build_unified_mix

ROOT = Path(__file__).resolve().parents[2]
PROCESSED_DIR = ROOT / "llm-factory" / "data" / "processed"

STANDARD_ORDER = ("Nursery", "Class 1", "Class 2", "Class 3", "Class 4", "Class 5")

# Strict, UNSEEN exam papers per grade (never placed in training pools).
# Each item: (category, prompt, grading_type, expected_spec)
STRICT_GRADE_EXAMS: dict[str, list[tuple[str, str, str, Any]]] = {
    "Nursery": [
        ("comm", "hi", "comm_clean", ("hi", "hello", "help", "how")),
        ("comm", "wassup", "comm_clean", ("good", "well", "help", "doing", "ready")),
        ("english", "a,b,c,?, e complete the sentence", "exact_word", "d"),
        ("gk", "Name any two primary colors.", "keywords_any_2", ("red", "yellow", "blue")),
        ("math", "Which number comes just after 9?", "exact_num", "10"),
    ],
    "Class 1": [
        ("comm", "what is your name", "comm_clean", ("dhruv", "scratch", "assistant")),
        ("english", "How many vowels are in the English alphabet? Name them.", "keywords_all", ("5", "a", "e", "i", "o", "u")),
        ("math", "what is 12 + 10?", "exact_num", "22"),
        ("science", "Which part of a plant absorbs water from the soil?", "keywords_all", ("root",)),
        ("computer", "What does a computer do with input data?", "keywords_any_2", ("process", "cpu", "output", "store", "result")),
    ],
    "Class 2": [
        ("english", "Fix the sentence: 'He play cricket every Sunday.'", "keywords_all", ("plays",)),
        ("math", "Subtract 18 from 45.", "exact_num", "27"),
        ("science", "Give one example each of a solid and a liquid.", "keywords_any_2", ("ice", "rock", "book", "water", "milk", "juice")),
        ("computer", "Name two input devices of a computer.", "keywords_any_2", ("keyboard", "mouse", "microphone", "mic", "scanner")),
        ("comm", "thank you", "comm_clean", ("welcome", "happy", "help")),
    ],
    "Class 3": [
        ("math", "What is 14 * 6?", "exact_num", "84"),
        ("gk", "Who is Mahatma Gandhi?", "keywords_any_2", ("freedom", "india", "non-violence", "ahimsa", "leader", "truth")),
        ("science", "What happens during condensation in the water cycle?", "keywords_any_2", ("cloud", "cool", "vapor", "liquid", "water")),
        ("computer", "Why is RAM different from SSD/HDD storage?", "keywords_all", ("temporary", "permanent")),
        ("gk", "How many minutes make 2 hours?", "exact_num", "120"),
    ],
    "Class 4": [
        ("math", "120 + 15", "exact_num", "135"),
        ("science", "List any three planets of our solar system.", "keywords_any_2", ("mercury", "venus", "earth", "mars", "jupiter", "saturn", "uranus", "neptune")),
        ("computer", "what is internet?", "keywords_any_2", ("network", "connect", "computer", "server", "website", "global", "world")),
        ("gk", "Who founded the Maratha Empire and where was his coronation?", "keywords_all", ("shivaji", "raigad")),
        ("english", "What is the plural of 'tooth' and 'child'?", "keywords_all", ("teeth", "children")),
    ],
    "Class 5": [
        ("math", "10+20+30-55+66", "exact_num", "71"),
        ("math", "Riya had 85 INR. She bought a notebook for 37 INR and a pen for 18 INR. How much money is left?", "exact_num", "30"),
        ("computer", "Give two internet safety rules for students.", "keywords_any_2", ("password", "personal", "link", "download", "parent", "teacher")),
        ("science", "Why does cotton keep us cooler than wool in summer?", "keywords_any_2", ("air", "sweat", "cool", "heat", "trap")),
        ("comm", "bye", "comm_clean", ("bye", "goodbye", "care", "day", "later")),
    ],
}

GRADE_SUBJECT_MAP: dict[str, tuple[str, ...]] = {
    "Nursery": ("communication",),
    "Class 1": ("communication", "english_grammar", "gk_civics"),
    "Class 2": ("english_grammar", "science_evs", "computer_basics"),
    "Class 3": ("gk_civics", "science_evs", "computer_basics", "math_procedural"),
    "Class 4": ("science_evs", "gk_civics", "computer_basics", "math_procedural"),
    "Class 5": ("communication", "english_grammar", "science_evs", "gk_civics", "computer_basics", "math_procedural"),
}


def grade_exam_response(prompt: str, response: str, grading_type: str, expected: Any) -> tuple[bool, str]:
    """Strict grader: separates <think> from final answer and checks exact rules."""
    del prompt
    ans = response
    if "</think>" in response:
        ans = response.split("</think>", 1)[1].strip()
    low = ans.lower()

    if not ans.strip():
        return False, "empty_answer"

    if grading_type == "comm_clean":
        # Reject math equations or unrelated school templates on casual greetings
        if any(bad in low for bad in ("* ", " = ", "60 minutes", "states of matter", "primary colors")):
            return False, f"hallucinated_template_on_greeting: {ans[:80]}"
        if any(k in low for k in expected):
            return True, "ok"
        return False, f"missing_greeting_keywords {expected}: {ans[:80]}"

    if grading_type == "exact_num":
        nums = re.findall(r"-?\d+", ans)
        if nums and nums[-1] == str(expected):
            return True, "ok"
        return False, f"expected {expected}, got nums={nums} in {ans[:80]}"

    if grading_type == "exact_word":
        words = re.findall(r"\b[a-zA-Z]+\b", low)
        if str(expected).lower() in words:
            return True, "ok"
        return False, f"expected word {expected!r}, got {ans[:80]}"

    if grading_type == "keywords_all":
        missing = [k for k in expected if k not in low]
        if not missing:
            return True, "ok"
        return False, f"missing {missing} in {ans[:80]}"

    if grading_type == "keywords_any_2":
        hits = [k for k in expected if k in low]
        if len(hits) >= 2:
            return True, "ok"
        return False, f"need >=2 of {expected}, got {hits} in {ans[:80]}"

    return False, f"unknown_grading_type: {grading_type}"


def all_exam_prompts() -> set[str]:
    return {
        q.lower().strip()
        for items in STRICT_GRADE_EXAMS.values()
        for _, q, _, _ in items
    }


def load_subject_rows() -> dict[str, list[dict[str, Any]]]:
    if not SUBJECT_DIR.exists() or not any(SUBJECT_DIR.glob("*.jsonl")):
        build_unified_mix(math_samples=3000)
    data: dict[str, list[dict[str, Any]]] = {}
    held = all_exam_prompts()
    for p in sorted(SUBJECT_DIR.glob("*.jsonl")):
        rows: list[dict[str, Any]] = []
        with p.open(encoding="utf-8") as f:
            for line in f:
                d = json.loads(line)
                q = d["conversations"][0]["value"].lower().strip()
                if q in held:
                    continue
                rows.append(d)
        data[p.stem] = rows
    return data


def build_cumulative_pool(
    standard: str,
    subject_rows: dict[str, list[dict[str, Any]]],
    *,
    seed: int = 3407,
) -> list[dict[str, Any]]:
    """50% current standard + 50% cumulative replay from all prior standards (including communication)."""
    rng = random.Random(seed)
    idx = STANDARD_ORDER.index(standard)

    cur_subjects = GRADE_SUBJECT_MAP[standard]
    cur_pool: list[dict[str, Any]] = []
    for s in cur_subjects:
        rows = subject_rows.get(s, [])
        # Cap procedural math per grade so smaller subjects aren't drowned out
        cur_pool.extend(rows[:400] if s == "math_procedural" else rows * 3)

    replay_pool: list[dict[str, Any]] = []
    for prev_std in STANDARD_ORDER[:idx]:
        for s in GRADE_SUBJECT_MAP[prev_std]:
            rows = subject_rows.get(s, [])
            replay_pool.extend(rows[:200] if s == "math_procedural" else rows * 2)

    if not replay_pool:
        rng.shuffle(cur_pool)
        return cur_pool

    target_each = max(len(cur_pool), len(replay_pool), 120)
    cur_balanced = (cur_pool * ((target_each // max(len(cur_pool), 1)) + 1))[:target_each]
    rep_balanced = (replay_pool * ((target_each // max(len(replay_pool), 1)) + 1))[:target_each]
    combined = cur_balanced + rep_balanced
    rng.shuffle(combined)
    return combined


def fetch_online_exam_samples(max_arc: int = 20, max_gsm: int = 10) -> dict[str, list[tuple[str, str, str, Any]]]:
    """Optional helper (used on Kaggle/online) to append unseen ARC-Easy & GSM8K school exam items."""
    extra: dict[str, list[tuple[str, str, str, Any]]] = {"Class 4": [], "Class 5": []}
    try:
        from datasets import load_dataset

        arc = load_dataset("allenai/ai2_arc", "ARC-Easy", split="test[:50]")
        for row in arc:
            q = str(row.get("question") or "").strip()
            choices = row.get("choices") or {}
            labels = choices.get("label") or []
            texts = choices.get("text") or []
            ans_key = str(row.get("answerKey") or "").strip()
            if ans_key in labels and q:
                ans_txt = texts[labels.index(ans_key)]
                kws = tuple(w for w in re.findall(r"[a-zA-Z]{4,}", ans_txt.lower()))[:3]
                if len(kws) >= 1:
                    extra["Class 4"].append(("arc_science", q, "keywords_all", kws[:1]))
            if len(extra["Class 4"]) >= max_arc:
                break

        gsm = load_dataset("openai/gsm8k", "main", split="test[:25]")
        for row in gsm:
            q = str(row.get("question") or "").strip()
            raw_a = str(row.get("answer") or "")
            if "####" in raw_a and q:
                final_num = raw_a.split("####")[-1].strip().replace(",", "")
                if final_num.lstrip("-").isdigit():
                    extra["Class 5"].append(("gsm8k_math", q, "exact_num", final_num))
            if len(extra["Class 5"]) >= max_gsm:
                break
    except Exception as exc:
        print(f"[online exam] skipped HF benchmark pull ({exc})")
    return extra


if __name__ == "__main__":
    subjects = load_subject_rows()
    print("[Layer 3] Loaded clean subjects:", {k: len(v) for k, v in subjects.items()})
    for std in STANDARD_ORDER:
        pool = build_cumulative_pool(std, subjects)
        print(f"  {std:8s} -> cumulative 50/50 pool size={len(pool)} | strict exam items={len(STRICT_GRADE_EXAMS[std])}")
