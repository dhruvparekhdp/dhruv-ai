"""Build Track A curriculum JSONL, scratch_corpus.txt, and 16K English BPE tokenizer.

Produces:
- data/processed/type3_track_a_curriculum.jsonl (labeled ICSE Nursery-Class 5 lessons)
- data/processed/scratch_corpus.txt (Type 3 + optional local PDFs + optional HF Simple Wikipedia)
- data/processed/dhruv_scratch_tokenizer.json (16,384-vocab ByteLevel BPE)

Usage:
    python llm-factory/scripts/03_scratch_tokenizer.py
    python llm-factory/scripts/03_scratch_tokenizer.py --fetch-hf --max-wiki-articles 15000
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

FACTORY_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = FACTORY_DIR / "data" / "raw"
PROCESSED_DIR = FACTORY_DIR / "data" / "processed"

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

# (stage, subject, language, user_prompt, think_trace, answer)
TRACK_A_LESSONS: list[tuple[str, str, str, str, str, str]] = [
    # --- Stage 1: Nursery - UKG ---
    (
        "Nursery-UKG",
        "English Phonics",
        "en",
        "What are the English vowels and how many letters are in the alphabet?",
        "Count all English letters: 26 total, split into 5 vowels (A, E, I, O, U) and 21 consonants.",
        "The English alphabet has 26 letters. The 5 vowels are A, E, I, O, and U, "
        "and the remaining 21 are consonants.",
    ),
    (
        "Nursery-UKG",
        "Math Counting",
        "en",
        "Count by tens from 10 to 100 and identify which number comes right before 50.",
        "Count in steps of 10: 10, 20, 30, 40, 50, 60, 70, 80, 90, 100. Before 50 is 50 - 1 = 49.",
        "Counting by tens: 10, 20, 30, 40, 50, 60, 70, 80, 90, 100. The number right before 50 is 49.",
    ),
    (
        "Nursery-UKG",
        "Colors and Shapes",
        "en",
        "Name the three primary colors and explain how a triangle differs from a square.",
        "Primary colors are red, yellow, and blue. A triangle has 3 sides; a square has 4 equal sides.",
        "The three primary colors are Red, Yellow, and Blue. A triangle has 3 sides and 3 corners, "
        "while a square has 4 equal sides and 4 corners.",
    ),
    (
        "Nursery-UKG",
        "Moral Science",
        "en",
        "List four good daily habits every child should practice.",
        "Think about hygiene, politeness, honesty, and sharing.",
        "Four good habits are: brushing teeth twice a day, saying please and thank you, "
        "speaking the truth, and sharing toys with friends.",
    ),
    # --- Stage 2: Class 1 & 2 ---
    (
        "Class 1-2",
        "English Grammar",
        "en",
        "What is a noun? Give two examples of a person, place, and thing.",
        "A noun is a naming word for a person, place, animal, or thing.",
        "A noun is a naming word. Examples: Person (teacher, doctor), Place (Mumbai, school), "
        "Thing (book, pencil).",
    ),
    (
        "Class 1-2",
        "Math Currency and Clock",
        "en",
        "If an eraser costs 12 INR and a pencil costs 15 INR, how much change do you get back from a 50 INR note?",
        "First add item costs: 12 + 15 = 27 INR. Then subtract from 50: 50 - 27 = 23 INR.",
        "Total cost is 12 + 15 = 27 INR. From a 50 INR note, you get 50 - 27 = 23 INR in change.",
    ),
    (
        "Class 1-2",
        "EVS",
        "en",
        "Name three parts of a plant and explain why plants are important to humans.",
        "Plants have roots, stem, leaves, flowers, and fruits, and give oxygen and food.",
        "Three main parts of a plant are roots (absorb water), stem (supports the plant), "
        "and leaves (make food). Plants give us oxygen, fruits, vegetables, and shade.",
    ),
    (
        "Class 1-2",
        "Drawing",
        "en",
        "How do you make the secondary colors Green, Orange, and Purple from primary colors?",
        "Mix pairs of primary colors: Blue + Yellow = Green, Red + Yellow = Orange, Red + Blue = Purple.",
        "Secondary colors come from mixing two primary colors: Blue + Yellow makes Green, "
        "Red + Yellow makes Orange, and Red + Blue makes Purple.",
    ),
    (
        "Class 1-2",
        "Music",
        "en",
        "Who wrote India's National Anthem 'Jana Gana Mana' and how long does it take to sing?",
        "Rabindranath Tagore wrote Jana Gana Mana; its formal singing duration is about 52 seconds.",
        "India's National Anthem 'Jana Gana Mana' was written by Rabindranath Tagore "
        "and takes approximately 52 seconds to sing.",
    ),
    # --- Stage 3: Class 3 - 5 ---
    (
        "Class 3-5",
        "History",
        "en",
        "Who founded the Maratha Empire, when was his coronation, and at which fort?",
        "Chhatrapati Shivaji Maharaj founded Hindavi Swarajya and was crowned Chhatrapati in 1674 at Raigad Fort.",
        "Chhatrapati Shivaji Maharaj founded the Maratha Empire and was crowned in 1674 at Raigad Fort.",
    ),
    (
        "Class 3-5",
        "History",
        "en",
        "Summarize two major milestones of the Indian Freedom Struggle between 1857 and 1947.",
        "Key milestones include the 1857 First War of Independence, 1930 Dandi Salt March, "
        "Quit India 1942, and Independence on 15 August 1947.",
        "Key milestones include the 1857 Revolt (First War of Independence), the 1930 Dandi Salt March "
        "led by Mahatma Gandhi, and the 1942 Quit India Movement leading to Independence on 15 August 1947.",
    ),
    (
        "Class 3-5",
        "Geography",
        "en",
        "Name three major rivers flowing through Maharashtra and distinguish between the Equator and Prime Meridian.",
        "Maharashtra rivers: Godavari, Krishna, Tapi. Equator is 0° latitude (N/S); "
        "Prime Meridian is 0° longitude (E/W).",
        "Major rivers in Maharashtra include the Godavari, Krishna, and Tapi. The Equator is the 0° "
        "latitude line dividing Northern and Southern Hemispheres, whereas the Prime Meridian is 0° "
        "longitude dividing Eastern and Western Hemispheres.",
    ),
    (
        "Class 3-5",
        "Civics",
        "en",
        "Explain the difference between a Gram Panchayat and a Municipal Corporation in India.",
        "Gram Panchayat governs a village/rural local body; "
        "Municipal Corporation governs a large city/urban local body.",
        "A Gram Panchayat is the local self-government for a village in rural areas, while a "
        "Municipal Corporation governs large cities and handles urban civic services like water, "
        "roads, and sanitation.",
    ),
    (
        "Class 3-5",
        "Civics",
        "en",
        "What are Fundamental Rights and Fundamental Duties under the Constitution of India?",
        "Fundamental Rights protect freedom and equality; "
        "Fundamental Duties are citizens' moral obligations to the nation.",
        "Fundamental Rights (Part III) guarantee equality, freedom, and justice to Indian citizens. "
        "Fundamental Duties (Part IV-A) remind citizens to respect the Constitution, protect the "
        "environment, and promote harmony.",
    ),
    (
        "Class 3-5",
        "General Science",
        "en",
        "Explain the three states of matter and list the eight planets of the Solar System in order from the Sun.",
        "States: solid, liquid, gas. Planets from Sun: Mercury, Venus, Earth, Mars, Jupiter, Saturn, Uranus, Neptune.",
        "The three common states of matter are Solid (fixed shape/volume), Liquid (fixed volume, "
        "takes container shape), and Gas (no fixed shape or volume). Planets in order from the Sun: "
        "Mercury, Venus, Earth, Mars, Jupiter, Saturn, Uranus, and Neptune.",
    ),
    (
        "Class 3-5",
        "Computer Studies",
        "en",
        "What is the Input-Process-Output (IPO) cycle, and why is an algorithm written before coding in Scratch?",
        "IPO = Input -> CPU Process -> Output. "
        "An algorithm plans step-by-step logic before building Scratch blocks.",
        "In the IPO cycle, Input devices (keyboard, mouse) send data, the CPU processes it, and "
        "Output devices (monitor, speaker) show results. Writing an algorithm first ensures clear "
        "step-by-step logic before coding blocks in Scratch.",
    ),
    (
        "Class 3-5",
        "Drawing and Music",
        "en",
        "What is Warli folk art of Maharashtra, and name the seven Hindustani classical Swar in order.",
        "Warli art uses white geometric shapes (triangles, circles, lines). "
        "Seven Swar: Sa, Re, Ga, Ma, Pa, Dha, Ni.",
        "Warli folk art from Maharashtra uses white geometric shapes like circles, triangles, and "
        "squares on earthy backgrounds to depict daily life. The seven classical Swar in order are "
        "Sa, Re, Ga, Ma, Pa, Dha, and Ni.",
    ),
]


def build_track_a_records() -> list[dict[str, Any]]:
    """Convert Track A curriculum lessons into labeled ShareGPT records."""
    rows: list[dict[str, Any]] = []
    for stage, subject, lang, prompt, think, answer in TRACK_A_LESSONS:
        rows.append(
            {
                "data_type": "track_a_curriculum",
                "domain": "track_a_icse_english",
                "source": "icse_balbharati_curriculum",
                "stage": stage,
                "subject": subject,
                "language": lang,
                "title": f"[{stage}] {subject}: {prompt[:60]}",
                "conversations": [
                    {"from": "human", "value": prompt},
                    {"from": "gpt", "value": f"<think>{think}</think>\n{answer}"},
                ],
            }
        )
    return rows


def render_curriculum_text(rows: list[dict[str, Any]]) -> str:
    """Format Track A ShareGPT records into plain corpus tokens for scratch pretraining."""
    blocks: list[str] = []
    for row in rows:
        convs = row["conversations"]
        blocks.append(
            f"<|user|>{convs[0]['value']}<|end|>\n"
            f"<|assistant|>{convs[1]['value']}<|end|>"
        )
    return "\n".join(blocks)


def extract_local_raw_texts(raw_dir: Path) -> list[str]:
    """Read local .txt, .md, and .pdf files placed under data/raw/balbharati or data/raw."""
    chunks: list[str] = []
    search_roots = [raw_dir / "balbharati"] if (raw_dir / "balbharati").exists() else []
    for root in search_roots:
        for path in sorted(root.rglob("*")):
            if not path.is_file() or path.name.startswith("."):
                continue
            suffix = path.suffix.lower()
            if suffix in {".txt", ".md"}:
                text = path.read_text(encoding="utf-8", errors="ignore").strip()
                if text:
                    chunks.append(text)
            elif suffix == ".pdf":
                try:
                    from pypdf import PdfReader
                except ImportError:
                    print(f"[warn] pypdf not installed; skipping PDF {path.name}")
                    continue
                reader = PdfReader(str(path))
                pages = [page.extract_text() or "" for page in reader.pages]
                joined = "\n".join(p.strip() for p in pages if p.strip())
                if joined:
                    chunks.append(joined)
                    print(f"[ok] extracted {len(reader.pages)} pages from {path.name}")
    return chunks


def fetch_wikipedia_slices(max_articles: int) -> list[str]:
    """Stream Simple English Wikipedia articles from Hugging Face."""
    from datasets import load_dataset

    chunks: list[str] = []
    for config in ("20231101.simple",):
        print(f"[hf] streaming wikimedia/wikipedia ({config}), limit={max_articles}...")
        ds = load_dataset("wikimedia/wikipedia", config, split="train", streaming=True)
        count = 0
        for row in ds:
            title = str(row.get("title") or "").strip()
            text = str(row.get("text") or "").strip()
            if len(text) < 80:
                continue
            chunks.append(f"{title}\n{text[:4000]}")
            count += 1
            if count >= max_articles:
                break
        print(f"[hf] collected {count} articles from {config}")
    return chunks


def fetch_cosmopedia_slices(max_articles: int) -> list[str]:
    """Stream synthetic textbook/educational prose from HuggingFaceTB/smollm-corpus."""
    from datasets import load_dataset

    print(f"[hf] streaming HuggingFaceTB/smollm-corpus (cosmopedia-v2), limit={max_articles}...")
    ds = load_dataset("HuggingFaceTB/smollm-corpus", "cosmopedia-v2", split="train", streaming=True)
    chunks: list[str] = []
    for row in ds:
        text = str(row.get("text") or "").strip()
        if len(text) < 200:
            continue
        chunks.append(text[:4000])
        if len(chunks) >= max_articles:
            break
    print(f"[hf] collected {len(chunks)} textbooks from cosmopedia-v2")
    return chunks


def build_corpus(
    raw_dir: Path,
    out_dir: Path,
    fetch_hf: bool,
    max_wiki_articles: int,
    fetch_cosmopedia: bool = False,
    max_cosmo_articles: int = 20000,
) -> Path:
    records = build_track_a_records()
    out_dir.mkdir(parents=True, exist_ok=True)
    track_a_jsonl = out_dir / "type3_track_a_curriculum.jsonl"
    with track_a_jsonl.open("w", encoding="utf-8") as fh:
        for row in records:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"[ok] wrote {track_a_jsonl} ({len(records)} structured ICSE English lessons)")

    parts = [render_curriculum_text(records)]
    parts.extend(extract_local_raw_texts(raw_dir))
    if fetch_hf:
        parts.extend(fetch_wikipedia_slices(max_wiki_articles))
    if fetch_cosmopedia:
        parts.extend(fetch_cosmopedia_slices(max_cosmo_articles))

    corpus_path = out_dir / "scratch_corpus.txt"
    corpus_path.write_text("\n\n".join(parts) + "\n", encoding="utf-8")
    size_mb = corpus_path.stat().st_size / (1024 * 1024)
    print(f"[ok] wrote corpus {corpus_path} ({size_mb:.3f} MB)")
    return corpus_path


def train_tokenizer(corpus_path: Path, tokenizer_path: Path, vocab_size: int = 16384) -> Path:
    from tokenizers import ByteLevelBPETokenizer

    bpe = ByteLevelBPETokenizer()
    bpe.train(
        files=[str(corpus_path)],
        vocab_size=vocab_size,
        min_frequency=2,
        special_tokens=SPECIAL_TOKENS,
    )
    tokenizer_path.parent.mkdir(parents=True, exist_ok=True)
    bpe.save(str(tokenizer_path))
    print(f"[ok] saved English BPE tokenizer to {tokenizer_path} (vocab={bpe.get_vocab_size()})")
    return tokenizer_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, default=RAW_DIR)
    parser.add_argument("--out-dir", type=Path, default=PROCESSED_DIR)
    parser.add_argument("--vocab-size", type=int, default=16384)
    parser.add_argument("--fetch-hf", action="store_true", help="Stream Simple EN Wikipedia")
    parser.add_argument("--max-wiki-articles", type=int, default=60000)
    parser.add_argument("--fetch-cosmopedia", action="store_true", help="Stream smollm-corpus cosmopedia-v2")
    parser.add_argument("--max-cosmo-articles", type=int, default=20000)
    args = parser.parse_args(argv)

    corpus_path = build_corpus(
        args.raw_dir,
        args.out_dir,
        fetch_hf=args.fetch_hf,
        max_wiki_articles=args.max_wiki_articles,
        fetch_cosmopedia=args.fetch_cosmopedia,
        max_cosmo_articles=args.max_cosmo_articles,
    )
    tokenizer_path = args.out_dir / "dhruv_scratch_tokenizer.json"
    train_tokenizer(corpus_path, tokenizer_path, vocab_size=args.vocab_size)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
