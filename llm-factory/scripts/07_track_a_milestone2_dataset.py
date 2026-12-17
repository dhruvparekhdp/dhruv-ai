"""Build Track A Milestone 2 dataset: Class 6-12 All-Subjects + JEE/NEET + Logical Reasoning.

Generates:
- data/processed/milestone2/type3_m2_sft_reasoning.jsonl (ShareGPT <think> reasoning records)
- data/processed/milestone2/m2_pretrain_corpus.txt (Class 6-12 NCERT/CBSE + educational prose)
- data/processed/milestone2/m2_sft_corpus.txt (formatted <|user|>...<|assistant|><think>... SFT text)
- data/processed/milestone2/dhruv_m2_tokenizer.json (32,768-vocab ByteLevel BPE tokenizer)
- data/processed/milestone2/m2_manifest.json (counts and byte sizes per source)

Usage:
    # Fast local seed + tokenizer build:
    python llm-factory/scripts/07_track_a_milestone2_dataset.py

    # Full Milestone 2 HF + Milestone 1 merge build (run on Kaggle or cloud):
    python llm-factory/scripts/07_track_a_milestone2_dataset.py --fetch-hf --vocab-size 32768
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

FACTORY_DIR = Path(__file__).resolve().parents[1]
PROCESSED_DIR = FACTORY_DIR / "data" / "processed"
DEFAULT_M2_DIR = PROCESSED_DIR / "milestone2"

SPECIAL_TOKENS = [
    "<|pad|>",
    "<|bos|>",
    "<|eos|>",
    "<|user|>",
    "<|assistant|>",
    "<|end|>",
    "<think>",
    "</think>",
]

CLASS_6_TO_12 = {"Class6", "Class7", "Class8", "Class9", "Class10", "Class11", "Class12"}

# (exam_track, stage, subject, prompt, think_trace, answer)
MILESTONE2_SEED_LESSONS: list[tuple[str, str, str, str, str, str]] = [
    (
        "school_stem",
        "Class 6-8",
        "Science (Photosynthesis & Respiration)",
        "Distinguish between photosynthesis and cellular respiration with balanced word equations.",
        "Photosynthesis occurs in chloroplasts using sunlight, CO2, and water to store energy as glucose "
        "and release O2. Respiration breaks glucose with O2 in mitochondria into ATP, CO2, and H2O.",
        "Photosynthesis: Carbon dioxide + Water --(Sunlight, Chlorophyll)--> Glucose + Oxygen. "
        "Cellular Respiration: Glucose + Oxygen --> Carbon dioxide + Water + Energy (ATP).",
    ),
    (
        "school_stem",
        "Class 6-8",
        "Mathematics (Linear Equations)",
        "Solve 3(x - 4) + 5 = 2x + 7 and check your solution.",
        "Expand LHS: 3x - 12 + 5 = 3x - 7. Equate to RHS: 3x - 7 = 2x + 7. "
        "Subtract 2x: x - 7 = 7, so x = 14. Check LHS: 3(10)+5 = 35; RHS: 2(14)+7 = 35.",
        "x = 14. Substituting back gives 35 = 35, verifying the solution.",
    ),
    (
        "school_humanities",
        "Class 6-8",
        "History & Civics (Indian Constitution)",
        "Why does the Indian Constitution establish a federal system with a strong Centre and independent Judiciary?",
        "India has immense regional diversity requiring state autonomy (Federalism), "
        "national unity and defense stability (strong Union list), and judicial review to protect Fundamental Rights.",
        "India uses quasi-federal governance: State Lists let states manage local affairs, Union Powers "
        "maintain national unity and defense, and an independent Supreme Court guards constitutional rights.",
    ),
    (
        "school_humanities",
        "Class 9-10",
        "Economics (Nominal vs Real GDP)",
        "Why do economists compare Real GDP rather than Nominal GDP across years?",
        "Nominal GDP uses current-year prices, so inflation alone inflates it even if output is unchanged. "
        "Real GDP uses constant base-year prices to isolate physical output growth.",
        "Real GDP adjusts output for inflation using constant base-year prices, whereas Nominal GDP "
        "mixes real output changes with price-level inflation.",
    ),
    (
        "school_cs",
        "Class 11-12",
        "Computer Science (Time Complexity & Binary Search)",
        "Explain why Binary Search takes O(log n) worst-case time and state its required precondition.",
        "Binary search compares the target with the middle element and halves the remaining search interval "
        "each step: n -> n/2 -> n/4 -> ... -> 1 takes log2(n) steps. Halving only works if elements are ordered.",
        "Precondition: The array/list must be sorted in monotonic order. Because each comparison eliminates half "
        "of the active search space, worst-case comparisons grow as O(log2 n).",
    ),
    (
        "school_cs",
        "Class 11-12",
        "Computer Science (SQL Normalization)",
        "What problem does Third Normal Form (3NF) eliminate compared to 2NF in relational databases?",
        "1NF removes repeating groups; 2NF removes partial dependencies on a composite key; "
        "3NF removes transitive dependencies where a non-key attribute determines another non-key attribute.",
        "3NF eliminates transitive functional dependencies (A -> B -> C where A is the primary key and B, C are "
        "non-key attributes), preventing update, insert, and delete anomalies.",
    ),
    (
        "jee_main_adv",
        "Class 11-12 / JEE",
        "Physics (Work-Energy & Rotational Motion)",
        "A solid sphere of mass M and radius R rolls without slipping down an incline of height h. "
        "Find its translational speed at the bottom.",
        "By energy conservation without slip friction loss: Mgh = (1/2)Mv^2 + (1/2)I*omega^2. "
        "For a solid sphere I = (2/5)MR^2 and rolling gives omega = v/R. "
        "Total KE = (1/2 + 1/5)Mv^2 = (7/10)Mv^2. Equate to Mgh: v^2 = (10/7)gh.",
        "Using conservation of mechanical energy with I = (2/5)MR^2 and omega = v/R: "
        "v = sqrt(10gh / 7).",
    ),
    (
        "jee_main_adv",
        "Class 11-12 / JEE",
        "Chemistry (Chemical Equilibrium)",
        "According to Le Chatelier's principle, how do high pressure and low temperature affect ammonia yield "
        "in N2(g) + 3H2(g) <=> 2NH3(g), dH = -92.4 kJ/mol?",
        "Forward reaction reduces gas moles from 4 (1+3) to 2, so higher pressure shifts equilibrium right. "
        "Because dH < 0 (exothermic forward), lower temperature favors forward reaction thermodynamically.",
        "Both high pressure (4 moles gas -> 2 moles gas) and lower temperature (exothermic forward direction) "
        "increase equilibrium NH3 yield (Haber process balances kinetics around 700 K with an iron catalyst).",
    ),
    (
        "jee_main_adv",
        "Class 11-12 / JEE",
        "Mathematics (Definite Integration Symmetry)",
        "Evaluate I = integral from 0 to pi/2 of sin^2(x) / (sin^2(x) + cos^2(x)) dx or general f(sin x) King's rule.",
        "Apply King's property: I = integral_0^a f(x) dx = integral_0^a f(a - x) dx. "
        "Since sin(pi/2 - x) = cos(x), substituting swaps sin^2 and cos^2 in the numerator while the denominator "
        "remains identical (and equals 1 here). Adding both gives 2I = integral_0^(pi/2) 1 dx = pi/2.",
        "I = pi/4. Note sin^2(x) + cos^2(x) = 1 simplifies immediately, and for general symmetric forms "
        "f(sin x)/(f(sin x)+f(cos x)), King's property directly yields (upper - lower)/2 = pi/4.",
    ),
    (
        "neet_bio",
        "Class 11-12 / NEET",
        "Biology (Lac Operon Gene Regulation)",
        "In E. coli, what happens to the lac operon when both glucose and lactose are absent vs when lactose is added "
        "with glucose absent?",
        "1. When lactose is absent, the repressor protein binds the operator blocking RNA polymerase (switched OFF). "
        "2. When lactose is added without glucose, allolactose binds the repressor causing conformational change so it "
        "cannot bind operator, while low glucose raises cAMP activating CAP-RNA polymerase strongly (switched ON).",
        "Without lactose, the repressor binds the operator (operon OFF). When lactose is present and glucose is "
        "absent, allolactose inactivates the repressor and cAMP-CAP maximizes transcription of lacZ, lacY, and lacA.",
    ),
    (
        "neet_bio",
        "Class 11-12 / NEET",
        "Biology (Assertion-Reason / Genetics)",
        "Assertion (A): Haemophilia rarely manifests in females compared to males. "
        "Reason (R): It is an X-linked recessive disorder requiring two defective alleles in females.",
        "Check truth of A: Males have XY (single X), so one defective X causes disease; true. "
        "Check truth of R: Females are XX and unaffected carriers unless both X alleles are defective; true. "
        "Does R directly explain A? Yes.",
        "Both Assertion (A) and Reason (R) are true, and (R) is the correct explanation of (A) because "
        "haemophilia is X-linked recessive (criss-cross inheritance).",
    ),
    (
        "logical_reasoning",
        "Class 6-12 / Aptitude",
        "Formal Deductive Logic",
        "Premise 1: All metals conduct electricity. Premise 2: Some crystalline solids are not metals. "
        "Does it logically follow that some crystalline solids do not conduct electricity?",
        "Check validity via counterexample: Suppose ALL crystalline solids conduct electricity (e.g., graphite is "
        "non-metallic yet conducts!). Premise 1 says Metals => Conductors, NOT Non-metals => Non-conductors "
        "(avoiding the inverse fallacy).",
        "No, it does NOT logically follow. Knowing 'All A are B' never implies 'Non-A are not B' "
        "(counterexample: graphite is a non-metal crystal that conducts electricity).",
    ),
]


def _make_record(
    *,
    record_id: str,
    exam_track: str,
    stage: str,
    subject: str,
    source: str,
    prompt: str,
    think: str,
    answer: str,
) -> dict[str, Any]:
    think_clean = " ".join(think.split())[:3200]
    ans_clean = answer.strip()[:3000]
    assistant_value = f"<think>{think_clean}</think>\n{ans_clean}" if think_clean else ans_clean
    return {
        "id": record_id,
        "data_type": "track_a_milestone2",
        "exam_track": exam_track,
        "stage": stage,
        "subject": subject,
        "source": source,
        "title": f"[{exam_track}] {subject}: {prompt[:65]}",
        "conversations": [
            {"from": "human", "value": prompt.strip()},
            {"from": "gpt", "value": assistant_value},
        ],
    }


def build_seed_records() -> list[dict[str, Any]]:
    """Build curated Class 6-12 + JEE + NEET + Logic seed records."""
    rows: list[dict[str, Any]] = []
    for idx, (track, stage, subj, prompt, think, answer) in enumerate(MILESTONE2_SEED_LESSONS, 1):
        rows.append(
            _make_record(
                record_id=f"m2-seed-{idx:04d}",
                exam_track=track,
                stage=stage,
                subject=subj,
                source="milestone2_curated_seed",
                prompt=prompt,
                think=think,
                answer=answer,
            )
        )
    return rows


def render_sft_block(row: dict[str, Any]) -> str:
    """Format a ShareGPT row cleanly into Scratch LLM turn tokens."""
    convs = row["conversations"]
    return f"<|user|>{convs[0]['value']}<|end|>\n<|assistant|>{convs[1]['value']}<|end|>"


def _norm_choice_letter(ans: Any, choices: list[str]) -> str:
    txt = str(ans or "").strip()
    if txt.isdigit():
        idx = int(txt)
        if 0 <= idx < len(choices):
            return f"{chr(65 + idx)} ({choices[idx]})"
    if len(txt) == 1 and "A" <= txt.upper() <= "Z":
        idx = ord(txt.upper()) - 65
        if 0 <= idx < len(choices):
            return f"{txt.upper()} ({choices[idx]})"
    return txt


def fetch_hf_milestone2(
    *,
    max_cbse_rows: int = 35000,
    max_cbse_chunks: int = 12000,
    max_math_think: int = 12000,
    max_megascience: int = 20000,
    max_pretrain_docs: int = 40000,
    include_indian_langs: bool = True,
) -> tuple[list[dict[str, Any]], list[str]]:
    """Stream verified open HF Class 6-12, JEE, NEET, Reasoning, and educational datasets."""
    from datasets import get_dataset_config_names, load_dataset

    sft_rows: list[dict[str, Any]] = []
    pretrain_chunks: list[str] = []
    seen_prompts: set[str] = set()

    def _add_sft(
        *,
        exam_track: str,
        stage: str,
        subject: str,
        source: str,
        prompt: str,
        think: str,
        answer: str,
    ) -> None:
        p_norm = " ".join(prompt.lower().split())
        if len(p_norm) < 15 or len(answer.strip()) < 1:
            return
        digest = hashlib.sha256(p_norm.encode("utf-8")).hexdigest()[:16]
        if digest in seen_prompts:
            return
        seen_prompts.add(digest)
        sft_rows.append(
            _make_record(
                record_id=f"m2-{len(sft_rows) + 1:06d}",
                exam_track=exam_track,
                stage=stage,
                subject=subject,
                source=source,
                prompt=prompt,
                think=think,
                answer=answer,
            )
        )

    # 1. Indian CBSE/NCERT All-Subjects Class 6-12 (Chunks + Grounded Q&A)
    print("[hf] streaming ayush7/CBSE_ALL_DATA_all_sub_all_class_v0.4 (Class6-12)...")
    cbse_ds = load_dataset("ayush7/CBSE_ALL_DATA_all_sub_all_class_v0.4", split="train", streaming=True)
    seen_book_chunks: set[tuple[str, str]] = set()
    cbse_qa_count = 0
    visual_noise = ("look at the picture", "with your partner", "discuss in class", "in the box below")
    for row in cbse_ds:
        cls_name = str(row.get("Classroom") or "")
        if cls_name not in CLASS_6_TO_12:
            continue
        subj = str(row.get("Subject") or "General").replace("_", " ")
        book = str(row.get("Book") or "")
        chunk_num = str(row.get("Chunk_Number") or "")
        chunk_txt = str(row.get("Chunk_Data") or "").strip()
        q = str(row.get("Question") or "").strip()
        a = str(row.get("Answer") or "").strip()
        # Keep English, Hindi, and Sanskrit; exclude Urdu right now and picture-only classroom prompts
        if re.search(r"[\u0600-\u06FF]", f"{q} {a} {chunk_txt}") or any(p in q.lower() for p in visual_noise):
            continue
        if chunk_txt and (book, chunk_num) not in seen_book_chunks and len(seen_book_chunks) < max_cbse_chunks:
            seen_book_chunks.add((book, chunk_num))
            pretrain_chunks.append(f"[{cls_name} {subj}]\n{chunk_txt[:4000]}")
        if q and a and cbse_qa_count < max_cbse_rows:
            think = (
                f"Ground the {cls_name} {subj} question in the textbook passage: {chunk_txt[:700]}"
                if chunk_txt
                else f"Recall key NCERT {cls_name} {subj} concepts."
            )
            _add_sft(
                exam_track="school_all_subjects",
                stage=cls_name,
                subject=subj,
                source="ayush7/CBSE_ALL_DATA_all_sub_all_class_v0.4",
                prompt=f"[{cls_name} - {subj}] {q}",
                think=think,
                answer=a,
            )
            cbse_qa_count += 1
        if cbse_qa_count >= max_cbse_rows and len(seen_book_chunks) >= max_cbse_chunks:
            break
    print(f"[ok] CBSE Class 6-12: {cbse_qa_count} Q&As + {len(seen_book_chunks)} textbook chunks")

    # 2. Full NCERT Class 6-12 Raw Chapters
    print("[hf] loading vibhuiitj/ncert_chapters_raw_data_class6_class12_with_all-MiniLM...")
    ncert_raw = load_dataset("vibhuiitj/ncert_chapters_raw_data_class6_class12_with_all-MiniLM", split="train")
    for row in ncert_raw:
        text = str(row.get("data") or "").strip()
        if len(text) > 100:
            header = f"{row.get('standard', '')} - {row.get('chapter_name', '')}".strip(" -")
            pretrain_chunks.append(f"{header}\n{text[:12000]}")

    # 3. JEE Main Physics, Chemistry, Mathematics (text-only: exclude has_image / [IMAGE])
    for cfg in ("physics", "chemistry", "mathematics"):
        print(f"[hf] loading soughed/jee-main-questions ({cfg})...")
        jee_ds = load_dataset("soughed/jee-main-questions", cfg, split="train")
        for row in jee_ds:
            if row.get("has_image"):
                continue
            q = str(row.get("question") or "").strip()
            sol = str(row.get("solution") or "").strip()
            if not q or not sol or "[IMAGE]" in q or "[IMAGE]" in sol:
                continue
            opts = [str(row.get(f"option_{i}") or "").strip() for i in range(1, 5)]
            has_opts = any(opts)
            prompt = q
            if has_opts:
                formatted_opts = "\n".join(f"({chr(65 + i)}) {opt}" for i, opt in enumerate(opts) if opt)
                prompt = f"{q}\n{formatted_opts}"
            corr = row.get("correct_option")
            if has_opts and corr is not None and str(corr).strip().isdigit() and int(str(corr).strip()) >= 1:
                ans_str = _norm_choice_letter(int(str(corr).strip()) - 1, opts)
            else:
                ans_raw = corr if corr is not None else row.get("numerical_answer")
                ans_str = str(ans_raw or "").strip()
            _add_sft(
                exam_track="jee_main",
                stage="Class 11-12 / JEE",
                subject=str(row.get("subject") or cfg.title()),
                source="soughed/jee-main-questions",
                prompt=f"[JEE Main {cfg.title()} - {row.get('topic', '')}] {prompt}",
                think=sol,
                answer=f"Answer: {ans_str}" if ans_str else sol,
            )

    # 4. NCERT Class 11-12 Mathematics with Reasoning (all configs)
    print("[hf] loading AshwinKM2005/NcertK12Math-LBT...")
    for cfg in get_dataset_config_names("AshwinKM2005/NcertK12Math-LBT"):
        ds = load_dataset("AshwinKM2005/NcertK12Math-LBT", cfg, split="train")
        for row in ds:
            q = str(row.get("question") or "").strip()
            reasoning = str(row.get("answer_reasoning") or "").strip()
            final = str(row.get("final_answer") or "").strip()
            if q and final:
                _add_sft(
                    exam_track="school_stem",
                    stage="Class 11-12",
                    subject=f"Mathematics ({cfg})",
                    source="AshwinKM2005/NcertK12Math-LBT",
                    prompt=q,
                    think=reasoning,
                    answer=final,
                )

    # 5. JEE Advanced Bench (text problems)
    print("[hf] loading daman1209arora/jeebench...")
    for row in load_dataset("daman1209arora/jeebench", split="test"):
        q = str(row.get("question") or "").strip()
        gold = str(row.get("gold") or "").strip()
        subj = str(row.get("subject") or "STEM")
        if q and gold:
            _add_sft(
                exam_track="jee_advanced",
                stage="Class 11-12 / JEE Adv",
                subject=subj,
                source="daman1209arora/jeebench",
                prompt=f"[{row.get('description', 'JEE Adv')} | {subj}] {q}",
                think=f"Break down the {row.get('type', '')} problem under JEE Advanced {subj} principles.",
                answer=f"Correct Answer: {gold}",
            )

    # 6. NEET Biology MCQs
    print("[hf] loading sweatSmile/neet-biology-qa...")
    for row in load_dataset("sweatSmile/neet-biology-qa", split="train"):
        q = str(row.get("question") or "").strip()
        choices = list(row.get("choices") or [])
        ans = _norm_choice_letter(row.get("answer"), choices)
        formatted = "\n".join(f"({chr(65 + i)}) {c}" for i, c in enumerate(choices))
        if q and ans:
            _add_sft(
                exam_track="neet_bio",
                stage="Class 11-12 / NEET",
                subject="Biology",
                source="sweatSmile/neet-biology-qa",
                prompt=f"[NEET Biology] {q}\n{formatted}",
                think="Evaluate biological mechanism and NCERT Class 11-12 definitions across choices.",
                answer=f"Correct Option: {ans}",
            )

    # 7. DeepSeek-R1 GSM8K <think> Math + OpenThoughts-114k-math (correct & length-bounded)
    print("[hf] loading LazyAGI/GSM8K_Deepseek_R1_Distill-Data-7148...")
    for row in load_dataset("LazyAGI/GSM8K_Deepseek_R1_Distill-Data-7148", split="train"):
        q = str(row.get("instruction") or "").strip()
        out = str(row.get("output") or "").strip()
        if not q or not out:
            continue
        if "<think>" in out and "</think>" in out:
            think = out.split("<think>", 1)[1].split("</think>", 1)[0].strip()
            ans = out.split("</think>", 1)[1].strip() or think
        else:
            think, ans = out, out
        _add_sft(
            exam_track="logical_math",
            stage="Class 6-10",
            subject="Word Problem Reasoning",
            source="LazyAGI/GSM8K_Deepseek_R1_Distill-Data-7148",
            prompt=q,
            think=think,
            answer=ans,
        )

    print(f"[hf] streaming open-r1/OpenThoughts-114k-math (limit={max_math_think})...")
    ot_count = 0
    for row in load_dataset("open-r1/OpenThoughts-114k-math", split="train", streaming=True):
        if row.get("correct") is False:
            continue
        prob = str(row.get("problem") or "").strip()
        sol = str(row.get("solution") or "").strip()
        if not prob or not sol or len(sol) > 3600:
            continue
        _add_sft(
            exam_track="jee_olympiad_math",
            stage="Class 11-12 / Olympiad",
            subject="Mathematics",
            source="open-r1/OpenThoughts-114k-math",
            prompt=prob,
            think=sol,
            answer=sol[-800:],
        )
        ot_count += 1
        if ot_count >= max_math_think:
            break

    # 8. MegaScience TextbookReasoning + SciQ + ARC-Challenge + LogiQA + Indian History
    print(f"[hf] streaming MegaScience/TextbookReasoning (STEM/CS only, limit={max_megascience})...")
    allowed_ms = {"physics", "chemistry", "biology", "mathematics", "math", "computer science"}
    ms_count = 0
    for row in load_dataset("MegaScience/TextbookReasoning", split="train", streaming=True):
        subj_low = str(row.get("subject") or "").strip().lower()
        if subj_low not in allowed_ms:
            continue
        q = str(row.get("question") or "").strip()
        ans = str(row.get("answer") or "").strip()
        ref = str(row.get("reference_answer") or "").strip()
        subj = subj_low.title()
        if q and ans and len(ans) <= 2200:
            _add_sft(
                exam_track="stem_textbook",
                stage="Class 9-12 / UG",
                subject=subj,
                source="MegaScience/TextbookReasoning",
                prompt=q,
                think=ans,
                answer=ref or ans[-600:],
            )
            ms_count += 1
        if ms_count >= max_megascience:
            break

    print("[hf] loading allenai/sciq & allenai/ai2_arc & hails/agieval-logiqa-en & supplementary NCERT/History...")
    for row in load_dataset("allenai/sciq", split="train"):
        q = str(row.get("question") or "").strip()
        ans = str(row.get("correct_answer") or "").strip()
        sup = str(row.get("support") or "").strip()
        if q and ans:
            _add_sft(
                exam_track="school_stem",
                stage="Class 6-12",
                subject="Science",
                source="allenai/sciq",
                prompt=q,
                think=sup or "Recall core scientific concept and verify mechanism.",
                answer=ans,
            )

    for row in load_dataset("allenai/ai2_arc", "ARC-Challenge", split="train"):
        q = str(row.get("question") or "").strip()
        ch = row.get("choices") or {}
        labels = list(ch.get("label") or [])
        texts = list(ch.get("text") or [])
        key = str(row.get("answerKey") or "").strip()
        ans_text = next((t for lbl, t in zip(labels, texts, strict=False) if str(lbl) == key), key)
        opts_fmt = "\n".join(f"({lbl}) {t}" for lbl, t in zip(labels, texts, strict=False))
        if q and ans_text:
            _add_sft(
                exam_track="school_stem",
                stage="Class 6-10",
                subject="Science Reasoning",
                source="allenai/ai2_arc",
                prompt=f"{q}\n{opts_fmt}",
                think="Analyze the scientific cause-and-effect relationship across the choices.",
                answer=f"Answer: ({key}) {ans_text}",
            )

    for row in load_dataset("hails/agieval-logiqa-en", split="test"):
        q = str(row.get("query") or "").strip()
        choices = list(row.get("choices") or [])
        gold = list(row.get("gold") or [])
        if q and choices and gold:
            ans = _norm_choice_letter(gold[0], choices)
            _add_sft(
                exam_track="logical_reasoning",
                stage="Aptitude / Reasoning",
                subject="Deductive Logic",
                source="hails/agieval-logiqa-en",
                prompt=q,
                think="Check necessary/sufficient premises and eliminate contradictions.",
                answer=f"Correct Choice: {ans}",
            )

    for row in load_dataset("edbuildingstuff/ncert-class10-science-clean", split="train"):
        _add_sft(
            exam_track="school_stem",
            stage="Class 10",
            subject="Science",
            source="edbuildingstuff/ncert-class10-science-clean",
            prompt=str(row.get("instruction") or ""),
            think="Synthesize NCERT Class 10 science principle cleanly.",
            answer=str(row.get("output") or ""),
        )

    for row in load_dataset("chungimungi/Indian-History", split="train"):
        _add_sft(
            exam_track="school_humanities",
            stage="Class 6-12",
            subject="Indian History",
            source="chungimungi/Indian-History",
            prompt=str(row.get("prompt") or ""),
            think="Trace chronology, rulers, and historical context in Indian history.",
            answer=str(row.get("completion") or ""),
        )

    # 9. Foundational Pretrain Slices (Simple Wikipedia + FineWeb-Edu)
    wiki_limit = max_pretrain_docs // 2
    fw_limit = max_pretrain_docs - wiki_limit
    print(f"[hf] streaming wikimedia/wikipedia (20231101.simple, limit={wiki_limit})...")
    w_count = 0
    for row in load_dataset("wikimedia/wikipedia", "20231101.simple", split="train", streaming=True):
        txt = str(row.get("text") or "").strip()
        if len(txt) >= 120:
            pretrain_chunks.append(f"{row.get('title', '')}\n{txt[:4000]}")
            w_count += 1
        if w_count >= wiki_limit:
            break

    print(f"[hf] streaming HuggingFaceFW/fineweb-edu (sample-10BT, limit={fw_limit})...")
    fw_count = 0
    for row in load_dataset("HuggingFaceFW/fineweb-edu", "sample-10BT", split="train", streaming=True):
        if float(row.get("score") or 0.0) < 3.5:
            continue
        txt = str(row.get("text") or "").strip()
        if len(txt) >= 250:
            pretrain_chunks.append(txt[:5000])
            fw_count += 1
        if fw_count >= fw_limit:
            break

    # 10. Verified Hindi, Gujarati, and Sanskrit Language Slices (no Urdu/Marathi)
    if include_indian_langs:
        for wiki_cfg, lang_label, cap in (
            ("20231101.hi", "Hindi", 4000),
            ("20231101.gu", "Gujarati", 4000),
            ("20231101.sa", "Sanskrit", 1500),
        ):
            print(f"[hf] streaming wikimedia/wikipedia ({wiki_cfg} - {lang_label}, limit={cap})...")
            cnt = 0
            for row in load_dataset("wikimedia/wikipedia", wiki_cfg, split="train", streaming=True):
                txt = str(row.get("text") or "").strip()
                if len(txt) >= 120:
                    pretrain_chunks.append(f"[{lang_label}] {row.get('title', '')}\n{txt[:3500]}")
                    cnt += 1
                if cnt >= cap:
                    break
        print("[hf] streaming thejagstudio/global-gujarati-base (limit=3000)...")
        for idx, row in enumerate(load_dataset("thejagstudio/global-gujarati-base", split="train", streaming=True)):
            txt = str(row.get("text") or "").strip()
            if len(txt) >= 100:
                pretrain_chunks.append(f"[Gujarati Prose]\n{txt[:3000]}")
            if idx + 1 >= 3000:
                break
        print("[hf] loading bpHigh/iNLTK_Sanskrit_Shlokas_Dataset...")
        for row in load_dataset("bpHigh/iNLTK_Sanskrit_Shlokas_Dataset", split="train"):
            shloka = str(row.get("Sloka") or "").strip()
            cls_tag = str(row.get("Class") or "Sanskrit Literature").strip()
            if shloka:
                _add_sft(
                    exam_track="indian_languages",
                    stage="Class 6-12 / Sanskrit",
                    subject="Sanskrit Shlokas",
                    source="bpHigh/iNLTK_Sanskrit_Shlokas_Dataset",
                    prompt=f"Share and classify this classical Sanskrit shloka ({cls_tag}).",
                    think=f"Classify classical Sanskrit verse under {cls_tag}.",
                    answer=shloka,
                )

    return sft_rows, pretrain_chunks


def train_tokenizer(corpus_files: list[Path], tokenizer_path: Path, vocab_size: int = 32768) -> Path:
    from tokenizers import ByteLevelBPETokenizer

    bpe = ByteLevelBPETokenizer()
    bpe.train(
        files=[str(p) for p in corpus_files if p.exists() and p.stat().st_size > 0],
        vocab_size=vocab_size,
        min_frequency=2,
        special_tokens=SPECIAL_TOKENS,
    )
    tokenizer_path.parent.mkdir(parents=True, exist_ok=True)
    bpe.save(str(tokenizer_path))
    print(f"[ok] saved Milestone 2 BPE tokenizer to {tokenizer_path} (vocab={bpe.get_vocab_size()})")
    return tokenizer_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_M2_DIR)
    parser.add_argument("--vocab-size", type=int, default=32768)
    parser.add_argument("--fetch-hf", action="store_true", help="Stream full Class 6-12 + JEE/NEET/Logic HF datasets")
    parser.add_argument("--m1-corpus", type=Path, default=None, help="Optional Milestone 1 scratch_corpus.txt to merge")
    parser.add_argument("--max-cbse-rows", type=int, default=35000)
    parser.add_argument("--max-pretrain-docs", type=int, default=40000)
    parser.add_argument("--no-indian-langs", action="store_true", help="Skip Hindi/Gujarati/Sanskrit slices")
    args = parser.parse_args(argv)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    sft_rows = build_seed_records()
    pretrain_chunks: list[str] = []

    if args.m1_corpus and args.m1_corpus.exists():
        print(f"[merge] reading Milestone 1 corpus excerpt from {args.m1_corpus}...")
        # Keep first 60 MB of clean M1 foundational prose so Nursery-Class 5 base stays intact
        with args.m1_corpus.open("r", encoding="utf-8", errors="ignore") as fh:
            pretrain_chunks.append(fh.read(60_000_000))

    if args.fetch_hf:
        hf_sft, hf_pretrain = fetch_hf_milestone2(
            max_cbse_rows=args.max_cbse_rows,
            max_pretrain_docs=args.max_pretrain_docs,
            include_indian_langs=not args.no_indian_langs,
        )
        sft_rows.extend(hf_sft)
        pretrain_chunks.extend(hf_pretrain)

    sft_jsonl = args.out_dir / "type3_m2_sft_reasoning.jsonl"
    with sft_jsonl.open("w", encoding="utf-8") as fh:
        for row in sft_rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")

    sft_corpus = args.out_dir / "m2_sft_corpus.txt"
    sft_corpus.write_text("\n".join(render_sft_block(r) for r in sft_rows) + "\n", encoding="utf-8")

    pretrain_corpus = args.out_dir / "m2_pretrain_corpus.txt"
    if not pretrain_chunks:
        # Local seed mode still emits a non-empty pretrain corpus for smoke checks & tokenizer training
        pretrain_chunks = [render_sft_block(r) for r in sft_rows]
    pretrain_corpus.write_text("\n\n".join(pretrain_chunks) + "\n", encoding="utf-8")

    tokenizer_path = args.out_dir / "dhruv_m2_tokenizer.json"
    train_tokenizer([pretrain_corpus, sft_corpus], tokenizer_path, vocab_size=args.vocab_size)

    track_counts = Counter(r["exam_track"] for r in sft_rows)
    manifest = {
        "total_sft_rows": len(sft_rows),
        "tracks": dict(track_counts),
        "pretrain_mb": round(pretrain_corpus.stat().st_size / (1024 * 1024), 3),
        "sft_mb": round(sft_corpus.stat().st_size / (1024 * 1024), 3),
        "vocab_size": args.vocab_size,
    }
    manifest_path = args.out_dir / "m2_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"[ok] Milestone 2 manifest: {manifest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
