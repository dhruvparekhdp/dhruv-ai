"""Standard-by-Standard Refinement Curriculum & Promotion Trainer (Nursery -> Class 5).

Builds a rich English Fluency + Communication + ICSE/CBSE Class 1-5 dataset
(TinyStories, DailyDialog, CoEdIT Grammar, CBSE Class 1-5, and multi-phrasing
curriculum + procedural math/grammar generators), resumes from Track A v1
(dhruv_scratch_epoch_3.pt), and trains standard-by-standard with a >= 90%
Board Exam promotion gate at every grade before advancing.

Usage:
    # Build local refinement curriculum JSONL/corpora:
    python llm-factory/scripts/09_track_a_v2_refinement.py --build-only

    # Full Kaggle GPU standard-by-standard promotion training:
    python llm-factory/scripts/09_track_a_v2_refinement.py \
        --base-ckpt /path/to/dhruv_scratch_epoch_3.pt \
        --tokenizer /path/to/dhruv_scratch_tokenizer.json \
        --fetch-hf
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import random
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

FACTORY_DIR = Path(__file__).resolve().parents[1]
PROCESSED_DIR = FACTORY_DIR / "data" / "processed"
DEFAULT_REFINE_DIR = PROCESSED_DIR / "track_a_v2"
STANDARD_ORDER = ("Nursery-UKG", "Class 1", "Class 2", "Class 3", "Class 4", "Class 5")
PASS_THRESHOLD_PCT = 90.0


def _load_mod(script_name: str, mod_name: str) -> Any:
    path = FACTORY_DIR / "scripts" / script_name
    spec = importlib.util.spec_from_file_location(mod_name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not import {path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


def _format_block(prompt: str, think: str, answer: str) -> str:
    body = f"<think>{think}</think>\n{answer}" if think else answer
    return f"<|user|>{prompt.strip()}<|end|>\n<|assistant|>{body.strip()}<|end|>"


def _expand_templates(
    templates: list[str],
    subject: str,
    standard: str,
    think: str,
    answer: str,
    out: list[dict[str, str]],
) -> None:
    out.extend(
        {
            "standard": standard,
            "subject": subject,
            "prompt": tmpl,
            "think": think,
            "answer": answer,
        }
        for tmpl in templates
    )


def _add_v5_generalization_packs(packs: dict[str, list[dict[str, str]]]) -> None:
    """Add rule-based place-value, grammar polarity, number-word, and speed packs (held-out pairs excluded)."""
    n = packs["Nursery-UKG"]
    # Sequential 1..100 counting blocks in groups of 10 so decade transitions are fluent
    for start in range(1, 92, 10):
        seq = ", ".join(str(x) for x in range(start, start + 10))
        _expand_templates(
            [
                f"Count forward in order from {start} to {start + 9}.",
                f"Recite the numbers from {start} up to {start + 9}.",
            ],
            "Counting",
            "Nursery-UKG",
            f"Count up by 1 each step starting at {start}.",
            seq + ".",
            n,
        )

    # Round-tens borrow rule (skipping 50) + odd/multiple-of-5 predecessor practice
    for step_start in (10, 20, 30, 40, 60, 70, 80, 90):
        tens = step_start // 10
        _expand_templates(
            [
                f"Which number comes right before {step_start} when counting?",
                f"What whole number is one less than {step_start}?",
            ],
            "Counting",
            "Nursery-UKG",
            f"Subtract 1 from {step_start} ({tens} tens, 0 ones): tens drops to {tens - 1} and ones becomes 9, giving {step_start - 1}.",
            f"The number right before {step_start} is {step_start - 1}.",
            n,
        )
    for num in (15, 25, 35, 45, 55, 65, 75, 85, 95, 49, 51):
        _expand_templates(
            [
                f"Which number comes right before {num} when counting?",
                f"Count backward 1 step from {num}.",
            ],
            "Counting",
            "Nursery-UKG",
            f"Subtract 1 from {num}: {num} - 1 = {num - 1}.",
            f"The number right before {num} is {num - 1}.",
            n,
        )

    c1 = packs["Class 1"]
    # Exact "What is a + b?" template + place-value decomposition (hold out {12, 15})
    add_pairs = [
        (a, b)
        for a in range(10, 36)
        for b in (11, 12, 13, 14, 15, 16, 17, 18, 21, 24)
        if {a, b} != {12, 15} and a + b <= 65
    ]
    for idx, (a, b) in enumerate(add_pairs):
        if idx % 2 != 0 and a not in (11, 12, 13, 14, 15, 16):
            continue
        ta, oa = a // 10, a % 10
        tb, ob = b // 10, b % 10
        s = a + b
        _expand_templates(
            [
                f"What is {a} + {b}?",
                f"Add {a} and {b}.",
            ],
            "Math",
            "Class 1",
            f"Add tens: {ta * 10} + {tb * 10} = {(ta + tb) * 10}. Add ones: {oa} + {ob} = {oa + ob}. Total = {s}.",
            f"{a} + {b} = {s}.",
            c1,
        )

    # Positive singular subject-verb agreement ("Fix the grammar in this sentence:") contrasted against Class 4 negatives
    for bad, good, verb, fixed_verb in (
        ("'he eat lunch at noon'", "He eats lunch at noon.", "eat", "eats"),
        ("'ravi walk to work fast'", "Ravi walks to work fast.", "walk", "walks"),
        ("'meera watch birds outside'", "Meera watches birds outside.", "watch", "watches"),
        ("'the boy run very fast'", "The boy runs very fast.", "run", "runs"),
        ("'sister study math daily'", "Sister studies math daily.", "study", "studies"),
        ("'the bus reach on time'", "The bus reaches on time.", "reach", "reaches"),
        ("'maya wash her hands daily'", "Maya washes her hands daily.", "wash", "washes"),
        ("'neha read a book daily'", "Neha reads a book daily.", "read", "reads"),
        ("'kiran catch the ball cleanly'", "Kiran catches the ball cleanly.", "catch", "catches"),
        ("'anu go to market every morning'", "Anu goes to market every morning.", "go", "goes"),
        ("'the dog bark at strangers'", "The dog barks at strangers.", "bark", "barks"),
        ("'dev play cricket every evening'", "Dev plays cricket every evening.", "play", "plays"),
    ):
        _expand_templates(
            [
                f"Fix the grammar in this sentence: {bad}.",
                f"Correct the verb in this positive sentence: {bad}.",
            ],
            "Sentence Clarity",
            "Class 1",
            f"Positive present tense with a singular subject takes -s/-es ('{verb}' -> '{fixed_verb}', not 'does not').",
            good,
            c1,
        )

    c2 = packs["Class 2"]
    # Two-item INR currency total + change from 50 / 100 note (hold out {12, 15} at 50)
    shop_items = [
        ("notebook", "pen", 14, 16, 50),
        ("ruler", "crayon", 11, 14, 50),
        ("apple", "banana", 18, 12, 50),
        ("sticker", "badge", 13, 15, 50),
        ("brush", "paint", 16, 15, 50),
        ("balloon", "whistle", 10, 18, 50),
        ("scale", "marker", 15, 13, 50),
        ("folder", "clip", 19, 11, 50),
        ("toy", "card", 14, 15, 50),
        ("biscuit", "milk", 22, 15, 50),
        ("book", "chalk", 35, 25, 100),
        ("kite", "spool", 24, 16, 50),
        ("comb", "soap", 17, 13, 50),
        ("mango", "guava", 20, 17, 60),
        ("compass", "chart", 40, 37, 100),
    ]
    for item1, item2, p1, p2, note in shop_items:
        total = p1 + p2
        change = note - total
        _expand_templates(
            [
                f"If a {item1} costs {p1} INR and a {item2} costs {p2} INR, how much change do you get from a {note} INR note?",
                f"You buy a {item1} for {p1} INR and a {item2} for {p2} INR. How much change comes back from {note} INR?",
            ],
            "Currency Math",
            "Class 2",
            f"First add the two costs: {p1} + {p2} = {total} INR. Then subtract from {note}: {note} - {total} = {change} INR.",
            f"Total cost is {total} INR, so you get {change} INR change from a {note} INR note.",
            c2,
        )
    # Practice 50 - x subtraction decompositions (hold out 27 -> 23 and 23 -> 27)
    for total in range(18, 36):
        if total in (23, 27):
            continue
        change = 50 - total
        _expand_templates(
            [f"What is 50 - {total}?"],
            "Math",
            "Class 2",
            f"Subtract tens first: 50 - {(total // 10) * 10} = {50 - (total // 10) * 10}, then subtract {total % 10} to get {change}.",
            f"50 - {total} = {change}.",
            c2,
        )

    c3 = packs["Class 3"]
    # Reading comprehension with spelled-out number words (hold out Aarav / five / mango saplings)
    for name, num_word, digit, obj, place, verb in (
        ("Riya", "two", "2", "neem trees", "the backyard", "planted"),
        ("Kabir", "three", "3", "marigold flowers", "pots", "picked"),
        ("Diya", "four", "4", "rose bushes", "her courtyard", "watered"),
        ("Rohan", "six", "6", "lemon saplings", "his orchard", "planted"),
        ("Sana", "seven", "7", "tulsi plants", "clay pots", "grew"),
        ("Dev", "eight", "8", "sunflower seeds", "garden beds", "sowed"),
        ("Tara", "nine", "9", "papaya trees", "her farm", "planted"),
        ("Mihir", "ten", "10", "jasmine vines", "the veranda", "trimmed"),
        ("Kavya", "twelve", "12", "story books", "her shelf", "arranged"),
        ("Arjun", "fifteen", "15", "paper kites", "his room", "painted"),
    ):
        sent = f"{name} {verb} {num_word} {obj} in {place} every week."
        _expand_templates(
            [
                f"Read this sentence and answer carefully: '{sent}' How many {obj} did {name} handle?",
                f"Read carefully: '{sent}' How many {obj} are mentioned?",
            ],
            "Reading Comprehension",
            "Class 3",
            f"Find the number word directly in the sentence: '{num_word}' equals {digit}.",
            f"{name} had {num_word} ({digit}) {obj}.",
            c3,
        )

    c5 = packs["Class 5"]
    # Train / vehicle distance = speed * time across speeds & hours (hold out 60 * 3)
    for spd in (20, 30, 40, 50, 60, 70, 80, 90, 45, 55):
        tens = spd // 10
        ones = spd % 10
        for hrs in (2, 3, 4, 5, 6):
            if spd == 60 and hrs == 3:
                continue
            dist = spd * hrs
            think_line = (
                f"Distance = speed * time = {spd} * {hrs}. "
                f"Split {spd}: ({tens} * {hrs}) * 10 = {tens * hrs * 10}"
                + (f" plus {ones} * {hrs} = {ones * hrs}" if ones else "")
                + f" = {dist} km."
            )
            _expand_templates(
                [
                    f"A train travels {spd} km in 1 hour. How many km does it travel in {hrs} hours?",
                    f"If a train moves at {spd} km/h, what distance does it cover in {hrs} hours?",
                ],
                "Speed & Math",
                "Class 5",
                think_line,
                f"In {hrs} hours at {spd} km/h, the train travels {dist} km.",
                c5,
            )


def _add_v6_mastery_packs(packs: dict[str, list[dict[str, str]]]) -> None:
    """Add MiniMind-inspired anti-rote copy-attention, times tables, and own-words reasoning packs."""
    rng = random.Random(2026)  # noqa: S311

    # 1) Complete single-digit multiplication tables (weighted for crisp recall inside word problems)
    c5 = packs["Class 5"]
    for a in range(2, 13):
        for b in range(2, 10):
            if a == 60 and b == 3:
                continue
            _expand_templates(
                [
                    f"What is {a} * {b}?",
                    f"Multiply {a} by {b}.",
                    f"Calculate {a} times {b}.",
                ],
                "Multiplication",
                "Class 5",
                f"Compute {a} times {b}: {a} * {b} = {a * b}.",
                f"{a} * {b} = {a * b}.",
                c5,
            )

    # Extra number-line sequence + neighbor practice around 38..62 (still holding out exact 'before 50')
    n_pack = packs["Nursery-UKG"]
    _expand_templates(
        [
            "Count forward step by step from 45 to 55.",
            "Write the counting numbers in order from 45 up to 55.",
            "Say the counting sequence between 45 and 55.",
            "List whole numbers from 45 to 55 without skipping any.",
        ],
        "Counting",
        "Nursery-UKG",
        "Count up one at a time: 45, 46, 47, 48, 49, 50, 51, 52, 53, 54, 55.",
        "45, 46, 47, 48, 49, 50, 51, 52, 53, 54, 55.",
        n_pack,
    )
    for num in range(38, 63):
        if num == 50:
            continue
        n_pack.append(
            {
                "standard": "Nursery-UKG",
                "subject": "Counting",
                "prompt": f"Which number comes right before {num} when counting?",
                "think": f"Subtract 1 from {num}: {num} - 1 = {num - 1}.",
                "answer": f"The number right before {num} is {num - 1}.",
            }
        )

    # 2) Procedural combinatorial grammar copy-attention (prevents memorizing fixed names/phrases)
    c1 = packs["Class 1"]
    c4 = packs["Class 4"]
    pos_subjects = ["He", "She", "Rohan", "Diya", "Kabir", "Sana", "Mihir", "Tara", "Dev", "Neha"]
    pos_verbs = [
        ("go", "goes"),
        ("walk", "walks"),
        ("read", "reads"),
        ("paint", "paints"),
        ("clean", "cleans"),
        ("play", "plays"),
        ("wash", "washes"),
        ("watch", "watches"),
        ("carry", "carries"),
        ("teach", "teaches"),
        ("plant", "plants"),
    ]
    pos_tails = [
        "to the library every day",
        "in the park every evening",
        "story books after dinner",
        "colorful kites on Sunday",
        "the study table neatly",
        "fresh fruit at noon",
        "flowers in clay pots",
        "wooden toys after class",
    ]
    for _ in range(120):
        subj = rng.choice(pos_subjects)
        base_v, fixed_v = rng.choice(pos_verbs)
        tail = rng.choice(pos_tails)
        bad = f"'{subj.lower()} {base_v} {tail}'"
        good = f"{subj} {fixed_v} {tail}."
        c1.append(
            {
                "standard": "Class 1",
                "subject": "Sentence Clarity",
                "prompt": f"Fix the grammar in this sentence: {bad}.",
                "think": f"Positive sentence (no don't): keep '{subj}' and '{tail}', change '{base_v}' -> '{fixed_v}'.",
                "answer": good,
            }
        )

    neg_subjects = ["He", "She", "Riya", "Kabir", "Maya", "Arjun", "Meera", "Ravi", "Neha", "Sana"]
    neg_verbs = [
        ("likes", "like"),
        ("wants", "want"),
        ("plays", "play"),
        ("eats", "eat"),
        ("writes", "write"),
        ("reads", "read"),
        ("drinks", "drink"),
        ("watches", "watch"),
    ]
    neg_tails = [
        "eating boiled vegetables",
        "drinking bitter juice",
        "spicy snacks at night",
        "loud music during study",
        "cold soda in winter",
        "muddy shoes indoors",
        "video games before homework",
        "heavy bags up stairs",
    ]
    for _ in range(120):
        subj = rng.choice(neg_subjects)
        bad_v, base_v = rng.choice(neg_verbs)
        tail = rng.choice(neg_tails)
        bad = f"'{subj.lower()} don't {bad_v} {tail}'"
        good = f"{subj} does not {base_v} {tail}."
        c4.append(
            {
                "standard": "Class 4",
                "subject": "Sentence Clarity",
                "prompt": f"Rewrite correctly with proper grammar: {bad}.",
                "think": f"Negative sentence (has don't): keep '{subj}' and '{tail}', replace \"don't {bad_v}\" with \"does not {base_v}\".",
                "answer": good,
            }
        )

    # 3) Procedural 2-fact reading comprehension (holds out Aarav, five, mango saplings, every morning)
    c3 = packs["Class 3"]
    comp_names = ["Riya", "Kabir", "Diya", "Rohan", "Sana", "Dev", "Tara", "Mihir", "Kavya", "Arjun"]
    comp_nums = [
        ("two", "2"),
        ("three", "3"),
        ("four", "4"),
        ("six", "6"),
        ("seven", "7"),
        ("eight", "8"),
        ("nine", "9"),
        ("ten", "10"),
        ("twelve", "12"),
    ]
    comp_objs = [
        "neem trees",
        "marigold flowers",
        "rose bushes",
        "lemon trees",
        "tulsi plants",
        "sunflower stems",
        "papaya seedlings",
        "jasmine vines",
    ]
    comp_places = ["her backyard", "the courtyard", "his orchard", "clay pots", "wooden boxes"]
    comp_when = [
        "every afternoon",
        "each Sunday",
        "every evening",
        "after sunset",
        "at noon",
        "in the early morning",
        "each morning",
    ]
    for _ in range(96):
        name = rng.choice(comp_names)
        nword, ndig = rng.choice(comp_nums)
        obj = rng.choice(comp_objs)
        place = rng.choice(comp_places)
        when = rng.choice(comp_when)
        sent = f"{name} planted {nword} {obj} in {place} and watered them {when}."
        c3.append(
            {
                "standard": "Class 3",
                "subject": "Listening & Comprehension",
                "prompt": (
                    f"Read carefully and answer in your own sentence: '{sent}' "
                    f"How many {obj} did {name} plant, and when did they water them?"
                ),
                "think": f"Extract both facts from the quote: count = '{nword}' ({ndig}) {obj}; time = '{when}'.",
                "answer": f"{name} planted {nword} ({ndig}) {obj} and watered them {when}.",
            }
        )

    # 4) Extra time & irregular plurals (Class 2) + number words + own-words reasoning across N..C5
    c2 = packs["Class 2"]
    _expand_templates(
        [
            "Explain how 60 minutes in a full hour split into halves and quarters.",
            "How many minutes are in a quarter hour and in two hours?",
            "How many minutes equal 1 hour and 0.5 hours?",
            "State the minutes in one full hour and in half of one hour.",
            "Convert 1 hour and 30 minutes: how many minutes are in 1 hour vs half an hour?",
            "Fill in the blanks: 1 hour = ___ minutes, half hour = ___ minutes.",
        ],
        "Time",
        "Class 2",
        "One full hour equals 60 minutes; half of 60 equals 30 minutes, a quarter equals 15 minutes, and two hours equal 120 minutes.",
        "One hour has 60 minutes, and half of an hour has 30 minutes.",
        c2,
    )
    _expand_templates(
        [
            "What are the main parts of a plant and what do roots and leaves do?",
            "Name two plant parts and describe each part's job.",
            "Explain the function of roots and leaves in a green plant.",
            "List parts of a plant and state how roots and leaves help it live.",
        ],
        "EVS",
        "Class 1",
        "Plants have roots underground to absorb water and hold soil, plus stem, leaves (make food with sunlight), flowers, and fruits.",
        "Two main plant parts are roots, which absorb water from soil, and leaves, which make food using sunlight.",
        c1,
    )
    _expand_templates(
        [
            "Write the digits for number words one through ten.",
            "Convert spelled numbers one, two, three, four, five, six, seven, eight, nine, ten into digits.",
        ],
        "Number Words",
        "Class 1",
        "Match each number word cleanly to its digit: one=1, two=2, three=3, four=4, five=5, six=6, seven=7, eight=8, nine=9, ten=10.",
        "one=1, two=2, three=3, four=4, five=5, six=6, seven=7, eight=8, nine=9, ten=10.",
        c1,
    )
    _expand_templates(
        [
            "What is the plural form of tooth, foot, child, and book?",
            "What are the plural nouns for tooth, mouse, child, and book?",
            "Give the plural words for child, tooth, and book.",
        ],
        "English Grammar",
        "Class 2",
        "Irregular plurals change vowels or endings (tooth -> teeth, child -> children), while book adds -s -> books.",
        "The plurals are teeth, children, and books.",
        c2,
    )

    concept_cards = [
        (
            "Nursery-UKG",
            "Moral Science",
            packs["Nursery-UKG"],
            [
                "Explain why children wash hands before eating and brush teeth daily.",
                "Why is keeping teeth and hands clean important every day?",
                "In your own words, why should children brush teeth and wash hands every day?",
                "Why do parents remind children to brush their teeth and wash hands?",
                "How do brushing teeth and washing hands protect children from illness?",
                "Write in your own words why daily tooth brushing and hand washing matter.",
            ],
            "Soap and brushing remove tiny germs so children stay healthy and avoid falling sick.",
            "Washing hands and brushing teeth clean away harmful germs and keep our body healthy.",
        ),
        (
            "Nursery-UKG",
            "Kindness & Own Words",
            packs["Nursery-UKG"],
            [
                "What is the polite and helpful thing to do if a friend drops books or pencils?",
                "How do you help a classmate who drops things on the classroom floor?",
                "If a friend's pencils scatter on the floor, what should you say and do?",
                "Explain in your own words how to be kind when a student drops school supplies.",
                "What kind action and polite words help a classmate whose bag spilled?",
                "Think and answer politely: a friend drops their notebooks in class — what do you do?",
            ],
            "A kind friend helps pick up dropped items and hands them back politely.",
            "I will kindly help pick them up, hand them back to my classmate, and say here you go.",
        ),
        (
            "Class 1",
            "Science Own Words",
            c1,
            [
                "Explain why green plants need sunlight, water, and roots.",
                "How do roots, water, leaves, and sunlight work together to keep a plant alive?",
                "Why does a plant dry up without water or sunlight?",
                "In your own words, how do water and sunlight help a green plant grow?",
                "Think step by step: why can't a green plant live without both water and sunlight?",
                "Describe in your own words why plants depend on sunlight and water.",
            ],
            "Roots pull water from soil while leaves capture sunlight to make food so the plant can grow.",
            "Roots absorb water from the soil and hold the plant, while leaves use sunlight and water to make food and grow.",
        ),
        (
            "Class 2",
            "EVS Own Words",
            c2,
            [
                "Why is wasting clean drinking water harmful at home and in society?",
                "Give a practical reason why families must save drinking water every day.",
                "In your own words, why should everyone save clean drinking water instead of wasting it?",
                "Think and explain why children should close taps tightly and save drinking water.",
                "Why is fresh drinking water precious and never meant to be wasted?",
                "Explain in your own words one reason to conserve clean drinking water at home.",
            ],
            "Fresh drinking water is limited and every living being needs it to drink and survive.",
            "Clean drinking water is precious and limited, and everyone needs it to survive, so we should turn off taps and never waste it.",
        ),
        (
            "Class 3",
            "Science & Seasons",
            c3,
            [
                "Compare cotton and woollen clothes across summer and winter weather.",
                "Explain why light cotton is worn in hot weather and thick wool in cold weather.",
                "Why do people choose cotton fabric in summer heat and woollen sweaters in cold winters?",
                "Think and explain how cotton keeps us cool while wool keeps us warm.",
                "In your own words, contrast summer cotton clothing with winter wool clothing.",
                "Why is cotton comfortable in hot months whereas wool protects us in winter cold?",
            ],
            "Cotton lets air pass and absorbs sweat to keep cool in hot weather; wool traps body heat to protect from cold.",
            "We wear cotton in hot summer because it lets air pass and keeps us cool, while wool traps body heat to keep us warm in winter.",
        ),
        (
            "Class 4",
            "Civics Own Words",
            c4,
            [
                "Compare how a village Gram Panchayat differs from a city Municipal Corporation.",
                "Why do large urban cities have a Municipal Corporation instead of a village Gram Panchayat?",
                "Think and explain why big cities require a Municipal Corporation while villages use a Gram Panchayat.",
                "In your own words, how do city Municipal Corporations and village Gram Panchayats differ?",
                "Why can a Gram Panchayat run a small village whereas a large city needs a Municipal Corporation?",
                "Explain the difference in population and public services between a village Panchayat and a city Corporation.",
            ],
            "Big cities have huge populations needing larger water, road, and sanitation networks than a small rural village.",
            "A village Gram Panchayat manages local rural needs, whereas a large city has many more people and needs a Municipal Corporation for big roads, water, and sanitation services.",
        ),
        (
            "Class 5",
            "Computer Safety Own Words",
            c5,
            [
                "Why must students protect private addresses and passwords online?",
                "Explain the danger of sharing personal passwords or home details with strangers online.",
                "Think and explain why you should never tell strangers online your password or home address.",
                "In your own words, why is keeping passwords and home addresses private important on the internet?",
                "What safety risks happen if children share home addresses or passwords with internet strangers?",
                "Why does internet safety require hiding private passwords and home addresses from strangers?",
            ],
            "Strangers can steal accounts, misuse personal information, or put family safety in danger.",
            "You should keep your address and passwords private because strangers on the internet can misuse accounts and harm your safety.",
        ),
    ]
    for _ in range(2):
        for std, subj, target_pack, prompts, thk, ans in concept_cards:
            _expand_templates(prompts, subj, std, thk, ans, target_pack)


def build_curated_standard_packs() -> dict[str, list[dict[str, str]]]:
    """Generate multi-phrasing & procedural curriculum items per standard."""
    rng = random.Random(3407)  # noqa: S311
    packs: dict[str, list[dict[str, str]]] = {std: [] for std in STANDARD_ORDER}
    _add_v5_generalization_packs(packs)
    _add_v6_mastery_packs(packs)

    # --- NURSERY - UKG ---
    n = packs["Nursery-UKG"]
    _expand_templates(
        [
            "Complete the sentence: Red, Yellow, and ___ are the three primary colors.",
            "Fill in the blank: The three primary colors are Red, Yellow, and ___.",
            "Name the three primary colors in art.",
            "Which color completes Red, Yellow, and ___ as primary colors?",
            "State all three primary colors.",
        ],
        "Colors",
        "Nursery-UKG",
        "Primary colors cannot be made by mixing other colors: Red, Yellow, and Blue.",
        "Blue. The three primary colors are Red, Yellow, and Blue.",
        n,
    )
    _expand_templates(
        [
            "How many letters and vowels exist in the English alphabet? List the vowels.",
            "How many total letters are in English and which ones are vowels?",
            "Name the 5 English vowels and total alphabet count.",
            "Which letters are the vowels in the 26-letter English alphabet?",
        ],
        "English Phonics",
        "Nursery-UKG",
        "The English alphabet has 26 letters: 5 vowels (A, E, I, O, U) and 21 consonants.",
        "There are 26 letters in the English alphabet and 5 vowels: A, E, I, O, U.",
        n,
    )
    _expand_templates(
        [
            "Share two good daily habits every child should follow.",
            "List good daily manners and hygiene habits for children.",
            "Tell me two healthy daily habits for kids.",
            "What daily habits keep children healthy and polite?",
        ],
        "Moral Science",
        "Nursery-UKG",
        "Healthy habits include brushing teeth cleanly, washing hands, speaking the truth, and sharing.",
        "Children should brush their teeth twice daily, say please and thank you, speak the truth, and share toys.",
        n,
    )
    _expand_templates(
        [
            "Say good morning politely to a teacher and ask to borrow a pencil.",
            "How do you greet your teacher in the morning and politely ask for a pencil?",
            "Polite Speaking: Ask your teacher nicely for a pencil after greeting good morning.",
            "Practice polite classroom greeting and request a pencil.",
        ],
        "Communication Viva",
        "Nursery-UKG",
        "Use a friendly greeting ('Good morning') and a polite magic word ('please' / 'may I').",
        "Good morning teacher! May I please borrow a pencil?",
        n,
    )
    # Procedural counting before/after 2..99 (holding out 50 from exact test prompt)
    for num in range(10, 95, 2):
        if num == 50:
            continue
        n.append(
            {
                "standard": "Nursery-UKG",
                "subject": "Counting",
                "prompt": f"Which number comes right before {num} when counting?",
                "think": f"Subtract 1 from {num}: {num} - 1 = {num - 1}.",
                "answer": f"The number right before {num} is {num - 1}.",
            }
        )
        n.append(
            {
                "standard": "Nursery-UKG",
                "subject": "Counting",
                "prompt": f"Count before {num + 1}: what is the previous whole number?",
                "think": f"Counting backwards by 1 from {num + 1} gives {num}.",
                "answer": f"{num} comes right before {num + 1}.",
            }
        )
    # Clean counting-by-tens list without cross-polluting individual before-X associations

    # --- CLASS 1 ---
    c1 = packs["Class 1"]
    _expand_templates(
        [
            "Complete the definition: A noun is a naming word for a person, place, animal, or ___.",
            "Fill in the blank: A noun names a person, place, animal, or ___.",
            "What four categories does a noun name?",
            "Define a noun with examples of person, place, and thing.",
        ],
        "English Grammar",
        "Class 1",
        "A noun names any person, place, animal, or thing (e.g., teacher, school, lion, book).",
        "A noun is a naming word for a person, place, animal, or thing.",
        c1,
    )
    _expand_templates(
        [
            "List the main parts of a plant.",
            "Name any two or three parts of a green plant.",
            "What parts make up a flowering plant?",
            "Which parts of a plant grow above and below soil?",
        ],
        "EVS",
        "Class 1",
        "Plants have roots underground and stem, leaves, flowers, and fruits above ground.",
        "Main parts of a plant are roots, stem, leaves, flowers, and fruits.",
        c1,
    )
    _expand_templates(
        [
            "Compare the sides of a triangle and a square.",
            "How is a triangle different from a square?",
            "Explain how a triangle differs from a square in sides and corners.",
        ],
        "Shapes",
        "Class 1",
        "Count sides: triangle = 3 sides and 3 corners; square = 4 equal sides and 4 corners.",
        "A triangle has 3 sides and 3 corners, while a square has 4 equal sides and 4 corners.",
        c1,
    )
    for bad, good in (
        ("'he play cricket on sunday'", "He plays cricket on Sunday."),
        ("'my sister read a story book'", "My sister reads a story book."),
        ("'the boy run fast'", "The boy runs fast."),
        ("'neha write neatly in class'", "Neha writes neatly in class."),
    ):
        _expand_templates(
            [
                f"Fix the grammar error in: {bad}.",
                f"Correct this sentence: {bad}.",
                f"Rewrite cleanly with proper subject-verb agreement: {bad}.",
            ],
            "Communication Grammar",
            "Class 1",
            "Singular third-person subjects (he, she, it) take an -s/-es verb in simple present tense.",
            good,
            c1,
        )
    for _ in range(110):
        a, b = rng.randint(2, 45), rng.randint(2, 45)
        if a + b == 27 and {a, b} == {12, 15}:
            continue
        t_sum = (a // 10) * 10 + (b // 10) * 10
        o_sum = (a % 10) + (b % 10)
        c1.append(
            {
                "standard": "Class 1",
                "subject": "Math Addition",
                "prompt": f"Calculate {a} + {b}.",
                "think": (
                    f"Tens: {(a // 10) * 10} + {(b // 10) * 10} = {t_sum}; "
                    f"ones: {a % 10} + {b % 10} = {o_sum}; total = {a + b}."
                ),
                "answer": f"{a} + {b} = {a + b}.",
            }
        )

    # --- CLASS 2 ---
    c2 = packs["Class 2"]
    _expand_templates(
        [
            "Fill in the blank: One hour has ___ minutes.",
            "How many minutes are in one hour on a clock?",
            "How many minutes make 1 hour?",
            "Clock Viva: State the number of minutes in an hour.",
        ],
        "Time & Clock",
        "Class 2",
        "An hour is divided into 60 minutes, and each minute has 60 seconds.",
        "One hour has 60 minutes.",
        c2,
    )
    for sing, plur in (
        ("child and book", "children and books"),
        ("foot and pencil", "feet and pencils"),
        ("mouse and leaf", "mice and leaves"),
        ("tooth and apple", "teeth and apples"),
        ("man and chair", "men and chairs"),
    ):
        _expand_templates(
            [
                f"Write the plural forms of {sing}.",
                f"What is the plural of {sing}?",
            ],
            "English Plurals",
            "Class 2",
            f"Identify regular (-s/-es) and irregular noun plurals for {sing}.",
            f"The plural forms are {plur}.",
            c2,
        )
    _expand_templates(
        [
            "Explain why green leaves are important for a plant.",
            "Why are leaves called the food factory of a plant?",
            "Why do plants need green leaves?",
        ],
        "EVS",
        "Class 2",
        "Green leaves use chlorophyll, sunlight, air, and water to make food (photosynthesis) and release O2.",
        "Leaves make food for the plant using sunlight, water, and air, and give off fresh oxygen.",
        c2,
    )
    _expand_templates(
        [
            "How do you reply politely when a friend says: 'Thank you for sharing your book!'?",
            "What is a polite response when someone thanks you?",
            "Respond politely to: 'Thank you for helping me!'",
        ],
        "Polite Dialogue",
        "Class 2",
        "Acknowledge gratitude warmly with 'You are welcome' or 'My pleasure'.",
        "You are welcome! I am happy to help.",
        c2,
    )
    for _ in range(70):
        item1, item2 = rng.choice([("eraser", "pencil"), ("pen", "notebook"), ("apple", "banana")])
        p1, p2 = rng.randint(5, 25), rng.randint(5, 25)
        note = rng.choice([50, 100])
        if ({p1, p2} == {12, 15} or p1 + p2 == 27) and note == 50:
            continue
        if p1 + p2 < note:
            total = p1 + p2
            chg = note - total
            c2.append(
                {
                    "standard": "Class 2",
                    "subject": "Math Currency",
                    "prompt": (
                        f"If a {item1} costs {p1} INR and a {item2} costs {p2} INR, "
                        f"how much change do you get from a {note} INR note?"
                    ),
                    "think": (
                        f"Add costs: {p1} + {p2} = {total} INR. Subtract from {note}: "
                        f"{note} - {total} = {chg} INR."
                    ),
                    "answer": f"Total cost is {total} INR, so you get {chg} INR in change.",
                }
            )

    # --- CLASS 3 ---
    c3 = packs["Class 3"]
    _expand_templates(
        [
            "Complete: The three states of matter are solid, liquid, and ___.",
            "Fill in the blank: Matter has three common states: solid, liquid, and ___.",
            "Name the three common states of matter.",
            "What are the three physical states of matter?",
            "List the three states of matter with examples.",
            "Science Viva: Solid, liquid, and what is the third state of matter?",
            "Which three forms can matter exist in around us?",
            "State the three physical states in which water and other matter exist.",
        ],
        "Science",
        "Class 3",
        "Matter exists commonly as solid (fixed shape), liquid (flows, fixed volume), and gas (fills space).",
        (
            "The three states of matter are solid, liquid, and gas "
            "(for example: ice is solid, water is liquid, steam is gas)."
        ),
        c3,
    )
    _expand_templates(
        [
            "Name the planet closest to the Sun and the planet where humans live.",
            "Which planet is nearest to the Sun, and which planet supports life?",
            "Solar System Viva: Which planet is closest to the Sun and where do people live?",
            "Which planet orbits nearest the Sun, and which planet do humans inhabit?",
            "Identify the first planet from the Sun and our home planet.",
            "List the planets of the Solar System in order from the Sun and point out Earth and the closest planet.",
            "Compare Mercury and Earth's positions in the Solar System.",
            "Name the inner planet closest to the Sun and the third planet where life lives.",
        ],
        "Solar System",
        "Class 3",
        "Order from Sun: 1st Mercury, 2nd Venus, 3rd Earth, 4th Mars, Jupiter, Saturn, Uranus, Neptune.",
        "Mercury is the planet closest to the Sun, and humans live on Earth (the third planet from the Sun).",
        c3,
    )
    _expand_templates(
        [
            "How did early humans use fire and stone tools?",
            "Explain how stone tools and the discovery of fire helped early humans survive.",
            "History Viva: What uses did early humans have for fire and sharp stones?",
            "How did fire and stone tools help prehistoric people stay safe and get food?",
            "Why were fire and stone tools turning points for early humans?",
            "Give two uses of fire and two uses of stone tools by early humans.",
        ],
        "History",
        "Class 3",
        "Early humans used fire for warmth, light, cooking food, and protection; stone tools helped hunt and cut.",
        (
            "Early humans used fire for warmth, light, cooking food, and protection from wild animals, "
            "and shaped stone tools to hunt, dig, and cut."
        ),
        c3,
    )
    _expand_templates(
        [
            "Name two major rivers in India or Maharashtra.",
            "List important rivers flowing through Maharashtra and India.",
            "Geography Viva: Name two famous Indian rivers or rivers of Maharashtra.",
            "Which major rivers flow across India and Maharashtra?",
            "Give the names of any two rivers in Maharashtra or northern India.",
            "State two prominent rivers of India used for drinking water and farming.",
        ],
        "Geography",
        "Class 3",
        "Major Indian rivers include Ganga, Yamuna, Godavari, Krishna, Narmada, Tapi, and Kaveri.",
        "Two major rivers are the Godavari and Krishna in Maharashtra, as well as the Ganga and Yamuna in India.",
        c3,
    )
    for person, count, fruit in (
        ("Riya", 4, "rose bushes"),
        ("Kabir", 7, "neem trees"),
        ("Meera", 3, "guava plants"),
        ("Ananya", 6, "tulsi plants"),
        ("Rohan", 8, "banana plants"),
        ("Diya", 2, "hibiscus flowers"),
        ("Vikram", 9, "coconut saplings"),
        ("Sana", 10, "jasmine shrubs"),
    ):
        _expand_templates(
            [
                (
                    f"Read carefully and answer in one sentence: '{person} planted {count} {fruit} "
                    f"in the garden and watered them every morning.' How many {fruit} did {person} plant?"
                ),
                (
                    f"Passage: '{person} planted {count} {fruit} in the backyard and took good care of them.' "
                    f"State how many {fruit} were planted by {person}."
                ),
            ],
            "Listening Comprehension",
            "Class 3",
            f"Read the sentence carefully: {person} planted {count} {fruit}.",
            f"{person} planted {count} {fruit}.",
            c3,
        )

    # --- CLASS 4 ---
    c4 = packs["Class 4"]
    _expand_templates(
        [
            "Complete: A ___ Panchayat governs a village while a Municipal Corporation governs a city.",
            "Fill in the blank: Village self-government in India is called a ___ Panchayat.",
            "What local body governs a village in India vs a big city?",
            "Explain the role of a Gram Panchayat vs a Municipal Corporation.",
            "Civics Viva: Which elected body runs local administration in an Indian village?",
            "Contrast a Gram Panchayat in rural India with an urban Municipal Corporation.",
        ],
        "Civics",
        "Class 4",
        "Village self-government is a Gram Panchayat; large urban cities have a Municipal Corporation.",
        "A Gram Panchayat is the local self-government for a village, while a Municipal Corporation governs a city.",
        c4,
    )
    _expand_templates(
        [
            "Explain the Input-Process-Output (IPO) cycle of a computer.",
            "What are the three stages of the IPO cycle in Computer Studies?",
            "How does a computer work using Input, Process, and Output?",
            "Computer Viva: Describe Input, CPU Processing, and Output with one example each.",
            "Define the IPO cycle of a computer clearly.",
            "In computers, what happens during Input, Process, and Output?",
        ],
        "Computer Studies",
        "Class 4",
        "Input (keyboard/mouse sends data) -> Process (CPU calculates) -> Output (monitor/printer shows result).",
        "In the IPO cycle, Input devices enter data, the CPU processes it, and Output devices display results.",
        c4,
    )
    _expand_templates(
        [
            "Who founded the Maratha Empire and made Raigad Fort his capital?",
            "Which warrior king established Swarajya and the Maratha Empire from Raigad Fort?",
            "History Viva: Who built Swarajya and chose Raigad Fort as capital of the Maratha Empire?",
            "Name the great Maratha ruler crowned at Raigad Fort.",
            "Who led the Marathas to establish Swarajya with Raigad as capital?",
        ],
        "History",
        "Class 4",
        "Chhatrapati Shivaji Maharaj founded the Maratha Empire and held his coronation at Raigad Fort.",
        "Chhatrapati Shivaji Maharaj founded the Maratha Empire and made Raigad Fort his capital.",
        c4,
    )
    _expand_templates(
        [
            "Name the seven Hindustani classical Swar in order.",
            "List all seven musical notes (Swar) of Hindustani classical music.",
            "Music Viva: Recite the seven Swar from first to seventh in sequence.",
            "What are the 7 basic Swar notes of Indian classical music in order?",
            "State the seven sargam Swar of Hindustani music sequentially.",
        ],
        "Music",
        "Class 4",
        "The seven Swar in order are Sa, Re, Ga, Ma, Pa, Dha, and Ni.",
        "The seven Hindustani classical Swar in order are Sa, Re, Ga, Ma, Pa, Dha, and Ni.",
        c4,
    )
    for bad, good, verb in (
        ("'she don't wants to miss class'", "She does not want to miss class.", "want"),
        ("'it don't needs more water'", "It does not need more water.", "need"),
        ("'rahul don't likes bitter medicine'", "Rahul does not like bitter medicine.", "like"),
        ("'he don't plays football daily'", "He does not play football daily.", "play"),
        ("'ravi don't eats spicy food'", "Ravi does not eat spicy food.", "eat"),
        ("'meera don't writes fast'", "Meera does not write fast.", "write"),
    ):
        _expand_templates(
            [
                f"Rewrite cleanly with proper grammar: {bad}.",
                f"Fix the negative verb agreement in: {bad}.",
                f"Grammar Viva: Correct {bad} using 'does not'.",
            ],
            "Sentence Clarity",
            "Class 4",
            f"Use 'does not' (doesn't) + base verb '{verb}' (no -s on the main verb) with singular subjects.",
            good,
            c4,
        )

    # --- CLASS 5 ---
    c5 = packs["Class 5"]
    _expand_templates(
        [
            "Fill in the blank: India achieved independence from British rule in the year ___.",
            "In what year did India win independence?",
            "When did India become independent?",
        ],
        "History",
        "Class 5",
        "India won independence on 15 August 1947 after the Indian Freedom Struggle.",
        "India won independence in the year 1947.",
        c5,
    )
    _expand_templates(
        [
            "Contrast Fundamental Rights and Fundamental Duties under the Constitution of India.",
            "What is the difference between Fundamental Rights and Fundamental Duties?",
        ],
        "Civics",
        "Class 5",
        "Fundamental Rights protect equality and freedom; Fundamental Duties are citizens' obligations to India.",
        (
            "Fundamental Rights guarantee equality and freedom to citizens, while Fundamental Duties "
            "remind citizens to respect the Constitution and protect the nation."
        ),
        c5,
    )
    _expand_templates(
        [
            "Why do we write an algorithm before coding blocks in Scratch?",
            "Why is planning an algorithm or flowchart useful before creating Scratch programs?",
        ],
        "Computer Studies",
        "Class 5",
        "An algorithm breaks a problem into clear ordered steps before assembling Scratch code blocks.",
        "We write an algorithm first to plan clear step-by-step logic before building program blocks in Scratch.",
        c5,
    )
    _expand_templates(
        [
            "Give a clean two-sentence polite self-introduction for a school science viva.",
            "How should a Class 5 student introduce themselves politely for a science oral viva?",
        ],
        "Communication Viva",
        "Class 5",
        "Greet warmly, state your name and class, mention your science topic, and thank the teacher.",
        "Good morning teacher! I am a Class 5 student excited to share my science project and learn today, thank you.",
        c5,
    )
    for _ in range(60):
        spd = rng.choice([40, 50, 60, 70, 80, 90])
        hrs = rng.choice([2, 3, 4, 5])
        if spd == 60 and hrs == 3:
            continue
        dist = spd * hrs
        c5.append(
            {
                "standard": "Class 5",
                "subject": "Math Speed",
                "prompt": f"A train moves at {spd} km in 1 hour. How far does it travel in {hrs} hours?",
                "think": f"Multiply speed by time: {spd} * {hrs} = {dist} km.",
                "answer": f"The train travels {spd} * {hrs} = {dist} km.",
            }
        )

    return packs


def fetch_hf_communication_and_cbse(
    *,
    max_tinystories: int = 4500,
    max_dialogs: int = 1200,
    max_coedit: int = 1500,
    max_cbse_k5: int = 600,
    max_arc_easy: int = 800,
    max_openbookqa: int = 800,
    max_gsm8k: int = 500,
    max_simple_wiki: int = 1200,
) -> tuple[list[str], list[dict[str, str]]]:
    """Stream TinyStories, DailyDialog, CoEdIT, CBSE K-5, ARC-Easy, OpenBookQA, GSM8K, and Simple Wiki."""
    from datasets import load_dataset

    prose_chunks: list[str] = []
    comm_qa: list[dict[str, str]] = []
    holdout_guard = ("before 50", "12 + 15", "50 - 27", "60 * 3", "aarav", "mango saplings", "she go to school")

    def _is_safe_k5(text: str) -> bool:
        low = text.lower()
        return not any(h in low for h in holdout_guard) and not re.search(r"[\u0600-\u06FF]", text)

    print(f"[hf] streaming roneneldan/TinyStories (limit={max_tinystories})...")
    for idx, row in enumerate(load_dataset("roneneldan/TinyStories", split="train", streaming=True)):
        txt = str(row.get("text") or "").strip()
        if len(txt) >= 100:
            prose_chunks.append(txt[:2000])
        if idx + 1 >= max_tinystories:
            break

    print(f"[hf] streaming OpenRL/daily_dialog (limit={max_dialogs})...")
    adult_words = ("boss", "salary", "alcohol", "wine", "beer", "cigarette", "divorce", "dating", "wife", "husband")
    for idx, row in enumerate(load_dataset("OpenRL/daily_dialog", split="train", streaming=True)):
        turns = list(row.get("dialog") or [])
        if len(turns) >= 2:
            q0, a0 = str(turns[0]).strip(), str(turns[1]).strip()
            combined_low = (q0 + " " + a0).lower()
            if (
                len(q0) <= 140
                and len(a0) <= 140
                and not any(w in combined_low for w in adult_words)
            ):
                comm_qa.append(
                    {
                        "standard": "Class 1",
                        "subject": "Communication Dialogue",
                        "prompt": q0,
                        "think": "Respond politely and clearly.",
                        "answer": a0,
                    }
                )
        if idx + 1 >= max_dialogs:
            break

    print(f"[hf] streaming grammarly/coedit (limit={max_coedit})...")
    for idx, row in enumerate(load_dataset("grammarly/coedit", split="train", streaming=True)):
        src = str(row.get("src") or "").strip()
        tgt = str(row.get("tgt") or "").strip()
        if src and tgt and len(src) <= 140 and len(tgt) <= 140:
            comm_qa.append(
                {
                    "standard": "Class 3",
                    "subject": "Grammar & Clarity",
                    "prompt": src,
                    "think": "Check grammar and clarity.",
                    "answer": tgt,
                }
            )
        if idx + 1 >= max_coedit:
            break

    if max_cbse_k5 <= 0:
        print(f"[ok] fetched {len(prose_chunks)} prose passages & {len(comm_qa)} fluency Q&As (CBSE SFT skipped)")
        return prose_chunks, comm_qa

    print(f"[hf] streaming ayush7/CBSE_ALL_DATA_all_sub_all_class_v0.4 (Class1-Class5, limit={max_cbse_k5})...")
    class_map = {
        "Class1": "Class 1",
        "Class2": "Class 2",
        "Class3": "Class 3",
        "Class4": "Class 4",
        "Class5": "Class 5",
    }
    visual_noise = ("look at the picture", "with your partner", "discuss in class", "in the box below")
    per_cls_cap = max(200, max_cbse_k5 // len(class_map))
    per_cls_counts: Counter[str] = Counter()
    cbse_count = 0
    for row in load_dataset("ayush7/CBSE_ALL_DATA_all_sub_all_class_v0.4", split="train", streaming=True):
        cls_raw = str(row.get("Classroom") or "")
        if cls_raw not in class_map or per_cls_counts[cls_raw] >= per_cls_cap:
            continue
        q = str(row.get("Question") or "").strip()
        a = str(row.get("Answer") or "").strip()
        chunk = str(row.get("Chunk_Data") or "").strip()
        subj = str(row.get("Subject") or "General").replace("_", " ")
        # Exclude Urdu script right now (Hindi + Sanskrit Devanagari are kept)
        if re.search(r"[\u0600-\u06FF]", f"{q} {a} {chunk}") or any(p in q.lower() for p in visual_noise):
            continue
        if chunk and len(prose_chunks) < max_tinystories + 4000:
            prose_chunks.append(f"[{class_map[cls_raw]} {subj}]\n{chunk[:2500]}")
        if q and a and len(a) <= 1000:
            comm_qa.append(
                {
                    "standard": class_map[cls_raw],
                    "subject": subj,
                    "prompt": q,
                    "think": f"Apply {class_map[cls_raw]} {subj} concepts clearly.",
                    "answer": a,
                }
            )
            per_cls_counts[cls_raw] += 1
            cbse_count += 1
        if cbse_count >= max_cbse_k5:
            break

    # Grade 3-5 Elementary Science (ARC-Easy)
    try:
        print(f"[hf] streaming allenai/ai2_arc ARC-Easy (limit={max_arc_easy})...")
        arc_added = 0
        for row in load_dataset("allenai/ai2_arc", "ARC-Easy", split="train", streaming=True):
            q = str(row.get("question") or "").strip()
            ans_key = str(row.get("answerKey") or "").strip()
            choices = row.get("choices") or {}
            labels = list(choices.get("label") or [])
            texts = list(choices.get("text") or [])
            if ans_key in labels:
                ans_text = str(texts[labels.index(ans_key)]).strip()
                if q and ans_text and len(q) <= 220 and _is_safe_k5(q + " " + ans_text):
                    comm_qa.append(
                        {
                            "standard": "Class 4",
                            "subject": "Elementary Science",
                            "prompt": f"Science Question: {q}",
                            "think": f"Recall elementary science principles to answer: {ans_text}.",
                            "answer": f"The answer is: {ans_text}.",
                        }
                    )
                    arc_added += 1
                    if arc_added >= max_arc_easy:
                        break
    except Exception as exc:  # noqa: BLE001
        print(f"[warn] ARC-Easy skipped ({exc})")

    # Elementary Science Facts + Reasoning (OpenBookQA)
    try:
        print(f"[hf] streaming allenai/openbookqa (limit={max_openbookqa})...")
        ob_added = 0
        for row in load_dataset("allenai/openbookqa", "main", split="train", streaming=True):
            q = str(row.get("question_stem") or "").strip()
            fact = str(row.get("fact1") or "").strip()
            ans_key = str(row.get("answerKey") or "").strip()
            choices = row.get("choices") or {}
            labels = list(choices.get("label") or [])
            texts = list(choices.get("text") or [])
            if ans_key in labels:
                ans_text = str(texts[labels.index(ans_key)]).strip()
                if q and ans_text and len(q) <= 200 and _is_safe_k5(f"{q} {fact} {ans_text}"):
                    comm_qa.append(
                        {
                            "standard": "Class 5",
                            "subject": "Science Facts",
                            "prompt": f"Think and explain: {q}",
                            "think": fact or f"Apply science concepts to find {ans_text}.",
                            "answer": f"{ans_text}.",
                        }
                    )
                    ob_added += 1
                    if ob_added >= max_openbookqa:
                        break
    except Exception as exc:  # noqa: BLE001
        print(f"[warn] OpenBookQA skipped ({exc})")

    # Grade-School Arithmetic Word Problems (GSM8K filtered to concise K-5 scale)
    try:
        print(f"[hf] streaming openai/gsm8k (limit={max_gsm8k})...")
        gsm_added = 0
        for row in load_dataset("openai/gsm8k", "main", split="train", streaming=True):
            q = str(row.get("question") or "").strip()
            raw_a = str(row.get("answer") or "").strip()
            if "####" not in raw_a or len(q) > 220 or len(raw_a) > 320:
                continue
            steps_part, final_ans = raw_a.split("####", 1)
            steps_clean = re.sub(r"<<[^>]+>>", "", steps_part).strip().replace("\n", " ")
            final_clean = final_ans.strip()
            if q and steps_clean and final_clean and _is_safe_k5(f"{q} {steps_clean} {final_clean}"):
                comm_qa.append(
                    {
                        "standard": "Class 5",
                        "subject": "Math Word Problem",
                        "prompt": q,
                        "think": steps_clean,
                        "answer": f"The final answer is {final_clean}.",
                    }
                )
                gsm_added += 1
                if gsm_added >= max_gsm8k:
                    break
    except Exception as exc:  # noqa: BLE001
        print(f"[warn] GSM8K skipped ({exc})")

    # Simple English Wikipedia Encyclopedia Passages
    try:
        print(f"[hf] streaming wikimedia/wikipedia 20231101.simple (limit={max_simple_wiki})...")
        wiki_added = 0
        for row in load_dataset("wikimedia/wikipedia", "20231101.simple", split="train", streaming=True):
            title = str(row.get("title") or "").strip()
            txt = str(row.get("text") or "").strip()
            if title and 150 <= len(txt) <= 1200 and _is_safe_k5(title + " " + txt):
                prose_chunks.append(f"[Encyclopedia: {title}]\n{txt}")
                wiki_added += 1
                if wiki_added >= max_simple_wiki:
                    break
    except Exception as exc:  # noqa: BLE001
        print(f"[warn] Simple Wikipedia skipped ({exc})")

    print(f"[ok] fetched {len(prose_chunks)} prose passages & {len(comm_qa)} communication/CBSE/STEM pairs")
    return prose_chunks, comm_qa


def run_promotion_refinement(
    *,
    base_ckpt: Path,
    tokenizer_path: Path,
    out_dir: Path,
    packs: dict[str, list[dict[str, str]]],
    extra_prose: list[str],
    comm_qa: list[dict[str, str]],
    epochs_per_round: int = 4,
    max_rounds_per_std: int = 4,
    batch_size: int = 16,
    seq_len: int = 256,
    lr: float = 2e-4,
) -> dict[str, Any]:
    """Train from v1 checkpoint step-by-step and enforce >= 90% per standard."""
    import torch
    from tokenizers import Tokenizer

    scratch_mod = _load_mod("04_scratch_transformer.py", "scratch_transformer")
    exam_mod = _load_mod("08_track_a_school_exam.py", "track_a_exam")

    device = "cuda" if torch.cuda.is_available() else ("mps" if torch.backends.mps.is_available() else "cpu")
    state = torch.load(base_ckpt, map_location="cpu", weights_only=True)
    vocab_size, dim, n_layers, n_heads, hidden_dim = exam_mod._infer_ckpt_dims(state)

    model = scratch_mod.DhruvScratchLLM(
        vocab_size=vocab_size,
        dim=dim,
        n_layers=n_layers,
        n_heads=n_heads,
        hidden_dim=hidden_dim,
        max_seq_len=1024,
    ).to(device)
    model.load_state_dict(state, strict=True)
    tok = Tokenizer.from_file(str(tokenizer_path))

    rng = random.Random(3407)  # noqa: S311
    ckpt_dir = out_dir / "checkpoints"
    ckpt_dir.mkdir(parents=True, exist_ok=True)

    pad_id = tok.token_to_id("<|pad|>") or 0

    def _run_optimizer(loader: torch.utils.data.DataLoader, epochs: int, phase_lr: float, tag: str) -> None:
        opt = torch.optim.AdamW(model.parameters(), lr=phase_lr, betas=(0.9, 0.95), weight_decay=0.05)
        use_amp = device == "cuda"
        scaler = torch.amp.GradScaler("cuda", enabled=use_amp)
        total_steps = max(1, len(loader) * epochs)
        g_step = 0
        for ep in range(epochs):
            model.train()
            tot_loss = 0.0
            for x, y in loader:
                x, y = x.to(device), y.to(device)
                cur_lr = scratch_mod._cosine_lr(g_step, total_steps, phase_lr, min(20, total_steps // 10))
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
            print(f"[{tag}] Epoch {ep + 1}/{epochs} | Avg Loss: {tot_loss / max(len(loader), 1):.4f}")

    def _train_text_blocks(blocks: list[str], epochs: int, phase_lr: float, tag: str) -> None:
        rng.shuffle(blocks)
        ids: list[int] = []
        for blk in blocks:
            ids.extend(tok.encode(blk + "\n").ids)
        ds = scratch_mod.PackedTokenDataset(ids, seq_len=seq_len)
        if len(ds) < batch_size:
            rep = max(2, math.ceil((batch_size * 4 * seq_len) / max(len(ids), 1)))
            ds = scratch_mod.PackedTokenDataset(ids * rep, seq_len=seq_len)
        loader = torch.utils.data.DataLoader(ds, batch_size=batch_size, shuffle=True, drop_last=True)
        _run_optimizer(loader, epochs, phase_lr, tag)

    def _train_sft_masked(rows: list[dict[str, str]], epochs: int, phase_lr: float, tag: str) -> None:
        """Train SFT pairs with MiniMind-style prompt loss_mask (-100 on prompt and padding)."""
        xs: list[torch.Tensor] = []
        ys: list[torch.Tensor] = []
        shuffled = list(rows)
        rng.shuffle(shuffled)
        for row in shuffled:
            prefix = f"<|user|>{row['prompt'].strip()}<|end|>\n<|assistant|>"
            thk = str(row.get("think") or "").strip()
            ans = str(row.get("answer") or "").strip()
            body = f"<think>{thk}</think>\n{ans}" if thk else ans
            full = f"{prefix}{body.strip()}<|end|>"
            p_ids = tok.encode(prefix).ids
            f_ids = tok.encode(full).ids[: seq_len + 1]
            if len(f_ids) < 2:
                continue
            valid_len = len(f_ids) - 1
            padded = f_ids + [pad_id] * max(0, (seq_len + 1) - len(f_ids))
            x_seq = torch.tensor(padded[:seq_len], dtype=torch.long)
            y_seq = torch.tensor(padded[1 : seq_len + 1], dtype=torch.long)
            mask_until = min(max(0, len(p_ids) - 1), valid_len)
            y_seq[:mask_until] = -100
            y_seq[valid_len:] = -100
            xs.append(x_seq)
            ys.append(y_seq)
        if not xs:
            return
        ds = torch.utils.data.TensorDataset(torch.stack(xs), torch.stack(ys))
        loader = torch.utils.data.DataLoader(ds, batch_size=batch_size, shuffle=True, drop_last=(len(ds) >= batch_size))
        _run_optimizer(loader, epochs, phase_lr, tag)

    # Phase 0: English fluency prose + polite dialogue/grammar cooldown
    if extra_prose:
        print(f"[phase 0a] Fluency prose cooldown: {len(extra_prose)} stories...")
        _train_text_blocks(list(extra_prose), epochs=1, phase_lr=lr, tag="fluency-prose")
    if comm_qa:
        print(f"[phase 0b] Masked dialogue/grammar SFT: {len(comm_qa)} pairs...")
        _train_sft_masked(list(comm_qa) * 2, epochs=1, phase_lr=lr, tag="fluency-sft")

    passed_standards: list[str] = []
    history: list[dict[str, Any]] = []

    for idx, std in enumerate(STANDARD_ORDER):
        cur_rows = packs[std]
        replay_rows: list[dict[str, str]] = []
        for prev in STANDARD_ORDER[:idx]:
            replay_rows.extend(packs[prev])

        train_pool = (cur_rows * 3) + replay_rows
        eval_scope = STANDARD_ORDER[: idx + 1]

        for rnd in range(1, max_rounds_per_std + 1):
            round_lr = lr if rnd == 1 else lr * 0.6
            _train_sft_masked(
                train_pool,
                epochs=epochs_per_round,
                phase_lr=round_lr,
                tag=f"{std}-r{rnd}",
            )
            summaries, failed_std = exam_mod.evaluate_standards(
                model,
                tok,
                device,
                standards=eval_scope,
                temperature=0.05,
                max_new_tokens=96,
            )
            history.append({"target_standard": std, "round": rnd, "summaries": summaries})
            if failed_std is None:
                passed_standards.append(std)
                torch.save(model.state_dict(), ckpt_dir / f"passed_{std.lower().replace('-', '_')}.pt")
                print(f"[PROMOTED] {std} passed >= {PASS_THRESHOLD_PCT}% (with full prior replay)!")
                break
            print(f"[retry] Remediation needed for {failed_std} (round {rnd}/{max_rounds_per_std})")
        else:
            print(f"[warn] {std} < {PASS_THRESHOLD_PCT}% after {max_rounds_per_std} rounds; advancing to joint polish.")

    # Phase 2: Joint All-Grades Mastery Loop (targeted 3x remediation on any grade < 90%)
    weak_stds: list[str] = list(STANDARD_ORDER)
    for j_rnd in range(1, 7):
        joint_pool: list[dict[str, str]] = []
        for std in STANDARD_ORDER:
            weight = 3 if std in weak_stds else 1
            joint_pool.extend(packs[std] * weight)
        _train_sft_masked(
            joint_pool,
            epochs=max(2, epochs_per_round - 1),
            phase_lr=lr * (0.7 ** (j_rnd - 1)),
            tag=f"joint-r{j_rnd}",
        )
        summaries, failed_std = exam_mod.evaluate_standards(
            model,
            tok,
            device,
            standards=STANDARD_ORDER,
            temperature=0.05,
            max_new_tokens=96,
        )
        history.append({"target_standard": "ALL_JOINT", "round": j_rnd, "summaries": summaries})
        weak_stds = [s["standard"] for s in summaries if not s["promoted"]]
        if not weak_stds:
            print(f"[GRADUATED] All {len(STANDARD_ORDER)} standards >= {PASS_THRESHOLD_PCT}% simultaneously!")
            break
        print(f"[joint retry] Weak standards needing boost: {weak_stds}")

    final_ckpt = out_dir / "dhruv_scratch_v2_graduated.pt"
    torch.save(model.state_dict(), final_ckpt)
    print(f"[done] Saved refined Track A model -> {final_ckpt}")

    # Emit final full 6-standard Board Exam Report Card
    report = exam_mod.run_school_exam(
        ckpt_path=final_ckpt,
        tokenizer_path=tokenizer_path,
        out_dir=out_dir,
        temperature=0.05,
        max_new_tokens=96,
    )
    (out_dir / "promotion_history.json").write_text(json.dumps(history, indent=2), encoding="utf-8")
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_REFINE_DIR)
    parser.add_argument(
        "--base-ckpt",
        type=Path,
        default=PROCESSED_DIR / "kaggle_outputs" / "track_a" / "track_a_ckpts" / "dhruv_scratch_epoch_3.pt",
    )
    parser.add_argument(
        "--tokenizer",
        type=Path,
        default=PROCESSED_DIR / "kaggle_outputs" / "track_a" / "track_a" / "dhruv_scratch_tokenizer.json",
    )
    parser.add_argument("--fetch-hf", action="store_true")
    parser.add_argument("--build-only", action="store_true", help="Write standard packs cleanly without GPU training")
    parser.add_argument("--epochs-per-round", type=int, default=4)
    parser.add_argument("--max-rounds", type=int, default=4)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--seq-len", type=int, default=256)
    parser.add_argument("--lr", type=float, default=2e-4)
    args = parser.parse_args(argv)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    if not args.build_only:
        # Fail fast on module imports & checkpoint paths before streaming HF datasets
        if not args.base_ckpt.exists():
            raise FileNotFoundError(f"Base checkpoint not found: {args.base_ckpt}")
        if not args.tokenizer.exists():
            raise FileNotFoundError(f"Tokenizer not found: {args.tokenizer}")
        _load_mod("04_scratch_transformer.py", "scratch_transformer")
        _load_mod("08_track_a_school_exam.py", "track_a_exam")

    packs = build_curated_standard_packs()
    extra_prose: list[str] = []
    comm_qa: list[dict[str, str]] = []
    if args.fetch_hf:
        extra_prose, comm_qa = fetch_hf_communication_and_cbse()

    manifest: dict[str, Any] = {"standards": {k: len(v) for k, v in packs.items()}, "extra_comm_qa": len(comm_qa)}
    jsonl_path = args.out_dir / "nursery_to_class5_packs.jsonl"
    with jsonl_path.open("w", encoding="utf-8") as fh:
        for std in STANDARD_ORDER:
            for row in packs[std]:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    (args.out_dir / "v2_manifest.json").write_text(
        json.dumps(manifest | {"subjects": dict(Counter(r["subject"] for s in packs.values() for r in s))}, indent=2),
        encoding="utf-8",
    )
    print(f"[ok] Built refinement packs: {manifest}")

    if args.build_only:
        return 0

    run_promotion_refinement(
        base_ckpt=args.base_ckpt,
        tokenizer_path=args.tokenizer,
        out_dir=args.out_dir,
        packs=packs,
        extra_prose=extra_prose,
        comm_qa=comm_qa,
        epochs_per_round=args.epochs_per_round,
        max_rounds_per_std=args.max_rounds,
        batch_size=args.batch_size,
        seq_len=args.seq_len,
        lr=args.lr,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
