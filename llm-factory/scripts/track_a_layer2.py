"""Track A Layer 2: Per-Subject K-5 + Computer Fundamentals Dataset Builder & Unified Mixer.

Builds clean, auditable per-subject JSONL files:
  1. communication   (greetings, introductions, polite etiquette, daily conversation)
  2. math_procedural (programmatic 1-4 digit +, -, *, / and multi-term chains with <think>)
  3. english_grammar (A-Z, vowels, parts of speech, tenses, plurals, sentence completion)
  4. science_evs     (plants, states of matter, water cycle, solar system, habits)
  5. gk_civics       (Mahatma Gandhi, India, time/calendar, colors, shapes)
  6. computer_basics (what is a computer, types, hardware parts, OS/software, internet, safety)

Then cleans, deduplicates, holds out unseen evaluation prompts, and mixes all subjects
into a unified SFT file so sequential subject training never causes catastrophic forgetting.
"""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

from track_a_layer1 import PromptProcessor, clean_text, validate_sft_record

ROOT = Path(__file__).resolve().parents[2]
PROCESSED_DIR = ROOT / "llm-factory" / "data" / "processed"
SUBJECT_DIR = PROCESSED_DIR / "track_a_subjects"

# Held-out unseen prompts (MUST NEVER appear in training mix; used strictly for Layer 4 Eval Gate)
HELD_OUT_PROMPTS = {
    "what is 12 + 10?",
    "120 + 15",
    "10+20+30-55+66",
    "what is internet?",
    "wassup",
    "what is your name",
    "who is mahatma gandhi?",
    "a,b,c,?, e complete the sentence",
}


def _row(rid: str, subject: str, prompt: str, answer: str, think: str = "") -> dict[str, Any]:
    body = f"<think>{think.strip()}</think>\n{answer.strip()}" if think.strip() else answer.strip()
    return {
        "id": rid,
        "subject": subject,
        "conversations": [
            {"from": "human", "value": clean_text(prompt)},
            {"from": "gpt", "value": clean_text(body)},
        ],
    }


def generate_procedural_math(n_samples: int = 4000, seed: int = 42) -> list[dict[str, Any]]:
    """Generate diverse arithmetic & sequence problems with exact step-by-step <think> traces."""
    rng = random.Random(seed)
    rows: list[dict[str, Any]] = []
    templates_add = [
        "What is {a} + {b}?",
        "Calculate {a} + {b}.",
        "Add {a} and {b}.",
        "{a} + {b}",
    ]
    templates_sub = [
        "What is {a} - {b}?",
        "Subtract {b} from {a}.",
        "{a} - {b}",
    ]
    templates_mul = [
        "What is {a} * {b}?",
        "Multiply {a} by {b}.",
    ]
    seen_q: set[str] = set()

    for i in range(n_samples):
        kind = i % 5
        if kind == 0:
            a, b = rng.randint(1, 500), rng.randint(1, 500)
            q = rng.choice(templates_add).format(a=a, b=b)
            if q.lower() in HELD_OUT_PROMPTS or {a, b} == {12, 10} or {a, b} == {120, 15}:
                continue
            ans = a + b
            think = f"Add {a} and {b}: {a} + {b} = {ans}."
            a_txt = f"{a} + {b} = {ans}."
        elif kind == 1:
            b = rng.randint(1, 200)
            a = b + rng.randint(0, 300)
            q = rng.choice(templates_sub).format(a=a, b=b)
            ans = a - b
            think = f"Subtract {b} from {a}: {a} - {b} = {ans}."
            a_txt = f"{a} - {b} = {ans}."
        elif kind == 2:
            a, b = rng.randint(2, 25), rng.randint(2, 20)
            q = rng.choice(templates_mul).format(a=a, b=b)
            ans = a * b
            think = f"Multiply {a} times {b}: {a} * {b} = {ans}."
            a_txt = f"{a} * {b} = {ans}."
        elif kind == 3:
            # 3 to 4 term left-to-right +/- chain (never identical to held-out 10+20+30-55+66)
            terms = [rng.randint(5, 80) for _ in range(4)]
            ops = [rng.choice(["+", "-"]) for _ in range(3)]
            expr = f"{terms[0]} {ops[0]} {terms[1]} {ops[1]} {terms[2]} {ops[2]} {terms[3]}"
            val = terms[0]
            steps = []
            for op, nxt in zip(ops, terms[1:]):
                prev = val
                val = val + nxt if op == "+" else val - nxt
                steps.append(f"{prev} {op} {nxt} = {val}")
            q = f"Solve step by step: {expr}"
            think = "Evaluate left to right: " + "; ".join(steps) + "."
            a_txt = f"{expr} = {val}."
        else:
            # Before / after number sense
            n = rng.randint(2, 500)
            if i % 2 == 0:
                q = f"Which number comes right before {n}?"
                think = f"Subtract 1 from {n}: {n} - 1 = {n - 1}."
                a_txt = f"{n - 1} comes right before {n}."
            else:
                q = f"Which number comes right after {n}?"
                think = f"Add 1 to {n}: {n} + 1 = {n + 1}."
                a_txt = f"{n + 1} comes right after {n}."

        qk = q.lower().strip()
        if qk in seen_q or qk in HELD_OUT_PROMPTS:
            continue
        seen_q.add(qk)
        rows.append(_row(f"math-{len(rows) + 1:05d}", "math_procedural", q, a_txt, think))
    return rows


def build_curated_subjects() -> dict[str, list[dict[str, Any]]]:
    """Return structured, clean Nursery-Class 5 + Computer Fundamentals subject packs."""
    subjects: dict[str, list[dict[str, Any]]] = {
        "english_grammar": [
            _row("eng-001", "english_grammar", "What are the English vowels and how many letters are in the alphabet?",
                 "The English alphabet has 26 letters: 5 vowels (A, E, I, O, U) and 21 consonants.",
                 "Count total English letters (26) and separate vowels (A, E, I, O, U)."),
            _row("eng-002", "english_grammar", "Tell me A to Z in order.",
                 "A, B, C, D, E, F, G, H, I, J, K, L, M, N, O, P, Q, R, S, T, U, V, W, X, Y, Z.", ""),
            _row("eng-003", "english_grammar", "What is a noun? Give examples.",
                 "A noun is a naming word for a person, place, animal, or thing (e.g., teacher, school, lion, book).",
                 "Identify the role of a noun as a naming word."),
            _row("eng-004", "english_grammar", "What is a verb? Give two examples.",
                 "A verb is an action word that tells what someone or something does, such as 'run' and 'read'.",
                 "Verbs express actions or states of being."),
            _row("eng-005", "english_grammar", "Fix the grammar: 'She go to school every day.'",
                 "She goes to school every day.",
                 "With a singular third-person subject ('She'), present-tense 'go' takes -es to become 'goes'."),
            _row("eng-006", "english_grammar", "What is the plural of child, tooth, and book?",
                 "The plurals are children, teeth, and books.",
                 "'child' and 'tooth' are irregular plurals ('children', 'teeth'), while 'book' takes -s ('books')."),
            _row("eng-007", "english_grammar", "Complete the letter pattern: m, n, ?, p, q",
                 "The missing letter is o (m, n, o, p, q).",
                 "Follow alphabetical order: after m and n comes o, before p."),
        ],
        "science_evs": [
            _row("sci-001", "science_evs", "Why do plants need sunlight, water, and air?",
                 "Plants use sunlight, water, and carbon dioxide from the air to make their own food through photosynthesis and release oxygen.",
                 "Leaves make food via photosynthesis using sunlight, water from roots, and CO2 from air."),
            _row("sci-002", "science_evs", "What are the three states of matter?",
                 "The three states of matter are solid (fixed shape, like ice), liquid (flows, like water), and gas (fills space, like steam).",
                 "Recall solid, liquid, and gas with everyday examples."),
            _row("sci-003", "science_evs", "Why do we wear cotton clothes in summer and woollen clothes in winter?",
                 "Cotton lets air pass and absorbs sweat to keep us cool in summer; wool traps body heat to keep us warm in winter.",
                 "Compare heat conduction and airflow in cotton vs wool."),
            _row("sci-004", "science_evs", "Explain the water cycle in simple steps.",
                 "The sun heats water so it evaporates into vapor, cools in the sky to form clouds (condensation), and falls back as rain (precipitation).",
                 "Follow evaporation -> condensation -> precipitation."),
            _row("sci-005", "science_evs", "Name the eight planets in our solar system.",
                 "Mercury, Venus, Earth, Mars, Jupiter, Saturn, Uranus, and Neptune.",
                 "List the 8 planets in order from the Sun."),
        ],
        "gk_civics": [
            _row("gk-001", "gk_civics", "Tell me about Mahatma Gandhi.",
                 "Mahatma Gandhi (Mohandas Karamchand Gandhi) was a leader of India's freedom movement who taught truth and non-violence (Ahimsa).",
                 "Recall Mahatma Gandhi's key role in Indian independence and Ahimsa."),
            _row("gk-002", "gk_civics", "Who wrote India's National Anthem 'Jana Gana Mana'?",
                 "Rabindranath Tagore wrote India's National Anthem 'Jana Gana Mana'.", ""),
            _row("gk-003", "gk_civics", "How many minutes are in an hour and how many hours in a day?",
                 "There are 60 minutes in 1 hour and 24 hours in 1 day.", ""),
            _row("gk-004", "gk_civics", "What are the three primary colors?",
                 "The three primary colors are Red, Yellow, and Blue.", ""),
            _row("gk-005", "gk_civics", "Who founded the Maratha Empire?",
                 "Chhatrapati Shivaji Maharaj founded the Maratha Empire and was crowned at Raigad Fort in 1674.", ""),
        ],
        "computer_basics": [
            _row("comp-001", "computer_basics", "What is a computer?",
                 "A computer is an electronic machine that takes input (data), processes it using a CPU, stores it in memory, and gives useful output.",
                 "Explain the Input -> Process -> Storage -> Output cycle simply."),
            _row("comp-002", "computer_basics", "What are the main types of computers?",
                 "Common types of computers are Desktops, Laptops, Tablets, Smartphones, Servers (which power websites), and Supercomputers (for heavy scientific math).",
                 "Group computers by size and purpose from personal devices to servers."),
            _row("comp-003", "computer_basics", "What are the main hardware parts of a computer?",
                 "Key hardware parts are the CPU (the brain), RAM (short-term working memory), SSD/HDD (permanent storage), Motherboard (connects everything), Monitor, Keyboard, and Mouse.",
                 "List processing, memory, storage, and input/output parts."),
            _row("comp-004", "computer_basics", "What is the difference between Input and Output devices?",
                 "Input devices send data into the computer (keyboard, mouse, microphone), while Output devices show or play results (monitor, printer, speakers).",
                 "Input goes into the computer; output comes out to the user."),
            _row("comp-005", "computer_basics", "What is the difference between RAM and Storage (SSD/HDD)?",
                 "RAM is fast temporary memory cleared when power turns off, whereas SSD/HDD is permanent storage that keeps your files and apps saved.",
                 "Contrast volatile short-term RAM with non-volatile long-term storage."),
            _row("comp-006", "computer_basics", "What is an Operating System (OS)? Give examples.",
                 "An Operating System is the main software that manages computer hardware and runs apps. Examples include Windows, macOS, Linux, Android, and iOS.",
                 "OS sits between hardware and applications."),
            _row("comp-007", "computer_basics", "What is the Internet and how does it work?",
                 "The Internet is a global network connecting millions of computers and servers so people can share information, open websites, send messages, and learn online.",
                 "Explain the internet as a worldwide network of connected computers and servers."),
            _row("comp-008", "computer_basics", "What is a web browser and a URL?",
                 "A web browser (like Chrome or Safari) is an app used to open websites, and a URL is the web address of a specific page.",
                 "Browser = app to view pages; URL = address."),
            _row("comp-009", "computer_basics", "What is the difference between hardware and software?",
                 "Hardware is the physical parts you can touch (screen, keyboard, CPU), while software is the programs and instructions running on the hardware.",
                 "Physical components vs digital programs."),
            _row("comp-010", "computer_basics", "List three basic internet safety rules for students.",
                 "Never share passwords or personal details online, do not click unknown links, and ask a parent or teacher before downloading files.",
                 "Focus on password privacy, safe links, and adult guidance."),
        ],
    }
    return subjects


def build_unified_mix(math_samples: int = 3000) -> dict[str, Any]:
    """Build per-subject JSONLs, clean/validate all rows, and create unified shuffled SFT mix."""
    SUBJECT_DIR.mkdir(parents=True, exist_ok=True)
    proc = PromptProcessor()
    all_rows: list[dict[str, Any]] = []
    counts: dict[str, int] = {}

    # 1. Communication skills from Layer 1 clean output
    comm_path = PROCESSED_DIR / "track_a_comm_clean.jsonl"
    comm_rows: list[dict[str, Any]] = []
    if comm_path.exists():
        with comm_path.open(encoding="utf-8") as f:
            for line in f:
                d = json.loads(line)
                q = d["conversations"][0]["value"]
                if q.lower().strip() in HELD_OUT_PROMPTS:
                    continue
                d["subject"] = "communication"
                comm_rows.append(d)

    subjects = build_curated_subjects()
    subjects["communication"] = comm_rows
    subjects["math_procedural"] = generate_procedural_math(n_samples=math_samples)

    for subj, rows in subjects.items():
        clean_rows: list[dict[str, Any]] = []
        for r in rows:
            q = proc.normalize_input(r["conversations"][0]["value"])
            if q.lower() in HELD_OUT_PROMPTS:
                continue
            raw_a = r["conversations"][1]["value"]
            think, ans = "", raw_a
            if "<think>" in raw_a and "</think>" in raw_a:
                think = raw_a.split("<think>", 1)[1].split("</think>", 1)[0].strip()
                ans = raw_a.split("</think>", 1)[1].strip()
            ok, _ = validate_sft_record(q, ans, think)
            if ok:
                clean_rows.append(r)

        out_subj = SUBJECT_DIR / f"{subj}.jsonl"
        with out_subj.open("w", encoding="utf-8") as f:
            for r in clean_rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        counts[subj] = len(clean_rows)
        # Upsample smaller curated subjects moderately so math doesn't drown them out
        rep = 6 if subj != "math_procedural" else 1
        all_rows.extend(clean_rows * rep)

    rng = random.Random(3407)
    rng.shuffle(all_rows)
    mix_path = PROCESSED_DIR / "track_a_v8_sft_mix.jsonl"
    with mix_path.open("w", encoding="utf-8") as f:
        for r in all_rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    return {"subjects": counts, "total_mixed_rows": len(all_rows), "mix_path": str(mix_path)}


if __name__ == "__main__":
    summary = build_unified_mix(math_samples=3000)
    print("[Layer 2 Unified Subject Mix]", json.dumps(summary, indent=2))
