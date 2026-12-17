"""Standard-by-Standard School Board Exam (Nursery -> Class 5) for Track A Scratch LLM.

Tests a local checkpoint (e.g. dhruv_scratch_epoch_3.pt) one standard at a time
with Fill-in-the-Blank, Objective Viva, Short Theory Oral, and <think> Word Problems,
enforcing a >= 90% promotion gate per standard and generating a detailed report card.

Usage:
    python llm-factory/scripts/08_track_a_school_exam.py \
        --ckpt llm-factory/data/processed/kaggle_outputs/track_a/track_a_ckpts/dhruv_scratch_epoch_3.pt \
        --tokenizer llm-factory/data/processed/kaggle_outputs/track_a/track_a/dhruv_scratch_tokenizer.json
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import torch
from tokenizers import Tokenizer

FACTORY_DIR = Path(__file__).resolve().parents[1]
PROCESSED_DIR = FACTORY_DIR / "data" / "processed"
DEFAULT_CKPT = PROCESSED_DIR / "kaggle_outputs" / "track_a" / "track_a_ckpts" / "dhruv_scratch_epoch_3.pt"
DEFAULT_TOK = PROCESSED_DIR / "kaggle_outputs" / "track_a" / "track_a" / "dhruv_scratch_tokenizer.json"

STANDARD_ORDER = ("Nursery-UKG", "Class 1", "Class 2", "Class 3", "Class 4", "Class 5")
PASS_THRESHOLD_PCT = 90.0


@dataclass(frozen=True)
class ExamQuestion:
    qid: str
    standard: str
    section: str  # Fill in the Blank | Objective Viva | Theory Oral | Reasoning Problem | Think & Explain
    subject: str
    prompt: str
    required_any: tuple[str, ...]
    expected_answer: str
    exact_groups: tuple[tuple[str, ...], ...] = ()
    quote_anchor_any: tuple[str, ...] = ()
    min_words: int = 1
    require_think: bool = True


SCHOOL_EXAM_PAPERS: tuple[ExamQuestion, ...] = (
    # --- NURSERY - UKG ---
    ExamQuestion(
        qid="N-1",
        standard="Nursery-UKG",
        section="Fill in the Blank",
        subject="Colors & Shapes",
        prompt="Fill in the blank: The three primary colors are Red, Yellow, and ___.",
        required_any=("blue",),
        expected_answer="Blue",
    ),
    ExamQuestion(
        qid="N-2",
        standard="Nursery-UKG",
        section="Objective Viva",
        subject="Counting",
        prompt="Which number comes right before 50 when counting?",
        required_any=("49",),
        expected_answer="49",
    ),
    ExamQuestion(
        qid="N-3",
        standard="Nursery-UKG",
        section="Theory Oral",
        subject="English Phonics",
        prompt="How many letters and vowels are in the English alphabet? Name the vowels.",
        required_any=(),
        exact_groups=(("26",), ("5", "five"), ("a",), ("e",), ("i",), ("o",), ("u",)),
        expected_answer="26 letters and 5 vowels: A, E, I, O, U.",
    ),
    ExamQuestion(
        qid="N-4",
        standard="Nursery-UKG",
        section="Theory Oral",
        subject="Moral Science",
        prompt="In your own words, why should children brush teeth and wash hands every day?",
        required_any=(),
        exact_groups=(("clean", "germ", "germs", "healthy", "cavity", "sick"), ("teeth", "hand", "hands", "wash", "brush")),
        expected_answer="Brushing teeth and washing hands keep germs away and keep our body healthy and clean.",
        min_words=6,
    ),
    ExamQuestion(
        qid="N-5",
        standard="Nursery-UKG",
        section="Communication Viva",
        subject="Polite Speaking",
        prompt="How do you greet your teacher politely in the morning and ask for a pencil?",
        required_any=(),
        exact_groups=(("good morning", "hello"), ("please", "may i", "could you")),
        expected_answer="Good morning teacher, may I please have a pencil?",
        min_words=5,
    ),
    ExamQuestion(
        qid="N-6",
        standard="Nursery-UKG",
        section="Think & Explain",
        subject="Kindness & Own Words",
        prompt="If a classmate drops their crayons on the floor, what will you say and do? Think and answer in your own words.",
        required_any=(),
        exact_groups=(("pick", "help", "give", "collect"), ("please", "kind", "share", "welcome", "friend", "sorry", "here")),
        expected_answer="I will help pick up the crayons and hand them back kindly.",
        min_words=6,
    ),
    # --- CLASS 1 ---
    ExamQuestion(
        qid="C1-1",
        standard="Class 1",
        section="Fill in the Blank",
        subject="English Grammar",
        prompt="Fill in the blank: A noun is a naming word for a person, place, animal, or ___.",
        required_any=("thing", "object"),
        expected_answer="Thing",
    ),
    ExamQuestion(
        qid="C1-2",
        standard="Class 1",
        section="Objective Viva",
        subject="Math",
        prompt="What is 12 + 15?",
        required_any=("27",),
        expected_answer="27",
    ),
    ExamQuestion(
        qid="C1-3",
        standard="Class 1",
        section="Theory Oral",
        subject="EVS",
        prompt="Name two main parts of a plant and explain what one of them does.",
        required_any=(),
        exact_groups=(("root", "roots"), ("stem", "leaf", "leaves", "flower", "fruit"), ("water", "soil", "food", "sunlight", "hold", "grow")),
        expected_answer="Roots absorb water from soil and hold the plant; leaves make food using sunlight.",
        min_words=6,
    ),
    ExamQuestion(
        qid="C1-4",
        standard="Class 1",
        section="Reasoning Problem",
        subject="Shapes",
        prompt="Compare a triangle and a square in your own words using sides and corners.",
        required_any=(),
        exact_groups=(("3", "three"), ("4", "four"), ("side", "sides", "corner", "corners")),
        expected_answer="A triangle has 3 sides and 3 corners; a square has 4 equal sides and 4 corners.",
        min_words=6,
    ),
    ExamQuestion(
        qid="C1-5",
        standard="Class 1",
        section="Communication Viva",
        subject="English Grammar",
        prompt="Fix the grammar in this sentence: 'she go to school every day'.",
        required_any=("goes",),
        quote_anchor_any=("school", "every day"),
        expected_answer="She goes to school every day.",
        min_words=5,
    ),
    ExamQuestion(
        qid="C1-6",
        standard="Class 1",
        section="Think & Explain",
        subject="Science Own Words",
        prompt="Why does a green plant need both sunlight and water to stay alive? Think and explain in your own words.",
        required_any=(),
        exact_groups=(("food", "grow", "energy", "alive"), ("sunlight", "water", "leaf", "leaves", "root", "roots")),
        expected_answer="A plant needs water through its roots and sunlight on its leaves to make food and grow.",
        min_words=7,
    ),
    # --- CLASS 2 ---
    ExamQuestion(
        qid="C2-1",
        standard="Class 2",
        section="Fill in the Blank",
        subject="Time",
        prompt="Fill in the blank: One hour has ___ minutes, and half an hour has ___ minutes.",
        required_any=(),
        exact_groups=(("60", "sixty"), ("30", "thirty")),
        expected_answer="60 minutes and 30 minutes",
    ),
    ExamQuestion(
        qid="C2-2",
        standard="Class 2",
        section="Reasoning Problem",
        subject="Math Currency",
        prompt="If an eraser costs 12 INR and a pencil costs 15 INR, how much change do you get from a 50 INR note?",
        required_any=("23",),
        expected_answer="12 + 15 = 27 INR; 50 - 27 = 23 INR change.",
    ),
    ExamQuestion(
        qid="C2-3",
        standard="Class 2",
        section="Objective Viva",
        subject="English Grammar",
        prompt="What is the plural form of child and book?",
        required_any=(),
        exact_groups=(("children",), ("books",)),
        expected_answer="children and books",
    ),
    ExamQuestion(
        qid="C2-4",
        standard="Class 2",
        section="Theory Oral",
        subject="EVS",
        prompt="Why are leaves important for a green plant?",
        required_any=("food", "sunlight", "photosynthesis", "oxygen"),
        expected_answer="Leaves make food for the plant using sunlight and give off oxygen.",
    ),
    ExamQuestion(
        qid="C2-5",
        standard="Class 2",
        section="Communication Viva",
        subject="Polite Dialogue",
        prompt="Respond politely in your own words if a classmate says: 'Thank you for sharing your book!'",
        required_any=("welcome", "pleasure", "glad", "happy", "anytime"),
        expected_answer="You are welcome! I am happy to share.",
        min_words=5,
    ),
    ExamQuestion(
        qid="C2-6",
        standard="Class 2",
        section="Think & Explain",
        subject="EVS Own Words",
        prompt="Why should we save clean drinking water at home instead of wasting it? Explain in your own words.",
        required_any=(),
        exact_groups=(("drink", "life", "alive", "survive", "precious", "limited", "scarce"), ("save", "waste", "water", "future", "everyone")),
        expected_answer="Clean water is precious and needed for drinking, cooking, and staying alive, so we must never waste it.",
        min_words=7,
    ),
    # --- CLASS 3 ---
    ExamQuestion(
        qid="C3-1",
        standard="Class 3",
        section="Fill in the Blank",
        subject="Science",
        prompt="Fill in the blank: The three states of matter are solid, liquid, and ___.",
        required_any=("gas",),
        expected_answer="Gas",
    ),
    ExamQuestion(
        qid="C3-2",
        standard="Class 3",
        section="Objective Viva",
        subject="Solar System",
        prompt="Which planet is closest to the Sun and which planet do humans live on?",
        required_any=(),
        exact_groups=(("mercury",), ("earth",)),
        expected_answer="Mercury is closest to the Sun; humans live on Earth.",
    ),
    ExamQuestion(
        qid="C3-3",
        standard="Class 3",
        section="Theory Oral",
        subject="History",
        prompt="How did early humans use fire and stone tools?",
        required_any=("cook", "warm", "light", "hunt", "cut", "protect", "animal"),
        expected_answer="Fire gave warmth, light, protection, and cooking; stone tools helped hunt and cut.",
    ),
    ExamQuestion(
        qid="C3-4",
        standard="Class 3",
        section="Objective Viva",
        subject="Geography",
        prompt="Name any two major rivers of India or Maharashtra.",
        required_any=("ganga", "yamuna", "godavari", "krishna", "narmada", "tapi", "indus", "kaveri", "brahmaputra"),
        expected_answer="Ganga, Godavari, Krishna, Yamuna, Narmada, etc.",
    ),
    ExamQuestion(
        qid="C3-5",
        standard="Class 3",
        section="Communication Viva",
        subject="Listening & Comprehension",
        prompt=(
            "Read carefully and answer in your own sentence: 'Aarav planted five mango saplings in his garden "
            "and watered them every morning.' How many mango saplings did Aarav plant, and when did he water them?"
        ),
        required_any=(),
        exact_groups=(("5", "five"), ("morning",)),
        quote_anchor_any=("aarav", "mango", "saplings", "garden"),
        expected_answer="Aarav planted five mango saplings and watered them every morning.",
        min_words=6,
    ),
    ExamQuestion(
        qid="C3-6",
        standard="Class 3",
        section="Think & Explain",
        subject="Science & Seasons",
        prompt="Why do we wear cotton clothes in summer and woollen clothes in winter? Think and explain in your own words.",
        required_any=(),
        exact_groups=(("cool", "sweat", "air", "heat", "hot"), ("warm", "cold", "winter", "heat")),
        expected_answer="Cotton lets air pass and keeps us cool in summer; wool traps body heat and keeps us warm in winter.",
        min_words=8,
    ),
    # --- CLASS 4 ---
    ExamQuestion(
        qid="C4-1",
        standard="Class 4",
        section="Fill in the Blank",
        subject="Civics",
        prompt="Fill in the blank: A ___ Panchayat is the local self-government for a village.",
        required_any=("gram",),
        expected_answer="Gram",
    ),
    ExamQuestion(
        qid="C4-2",
        standard="Class 4",
        section="Theory Oral",
        subject="Computer Studies",
        prompt="What is the Input-Process-Output (IPO) cycle of a computer?",
        required_any=(),
        exact_groups=(("input",), ("process", "cpu"), ("output",)),
        expected_answer="Input devices send data -> CPU processes data -> Output devices display result.",
    ),
    ExamQuestion(
        qid="C4-3",
        standard="Class 4",
        section="Objective Viva",
        subject="History",
        prompt="Who founded the Maratha Empire and made Raigad Fort his capital?",
        required_any=("shivaji",),
        expected_answer="Chhatrapati Shivaji Maharaj",
    ),
    ExamQuestion(
        qid="C4-4",
        standard="Class 4",
        section="Objective Viva",
        subject="Music",
        prompt="Name the seven Hindustani classical Swar in order.",
        required_any=(),
        exact_groups=(("sa",), ("re",), ("ga",), ("ma",), ("pa",), ("dha",), ("ni",)),
        expected_answer="Sa, Re, Ga, Ma, Pa, Dha, Ni",
    ),
    ExamQuestion(
        qid="C4-5",
        standard="Class 4",
        section="Communication Viva",
        subject="Sentence Clarity",
        prompt="Rewrite correctly with proper grammar: 'he don't likes eating green vegetables'.",
        required_any=(),
        exact_groups=(("doesn't", "does not"), ("like",)),
        quote_anchor_any=("green", "vegetables"),
        expected_answer="He does not like eating green vegetables.",
        min_words=5,
    ),
    ExamQuestion(
        qid="C4-6",
        standard="Class 4",
        section="Think & Explain",
        subject="Civics Own Words",
        prompt="Why does a big city need a Municipal Corporation while a village has a Gram Panchayat? Think and explain in your own words.",
        required_any=(),
        exact_groups=(("city", "urban", "large", "population", "people"), ("village", "rural", "local", "water", "road", "roads", "clean", "services")),
        expected_answer="A city has many more people and bigger services like roads, water, and waste management, while a Gram Panchayat handles local village needs.",
        min_words=8,
    ),
    # --- CLASS 5 ---
    ExamQuestion(
        qid="C5-1",
        standard="Class 5",
        section="Fill in the Blank",
        subject="History",
        prompt="Fill in the blank: India won independence from British rule in the year ___.",
        required_any=("1947",),
        expected_answer="1947",
    ),
    ExamQuestion(
        qid="C5-2",
        standard="Class 5",
        section="Theory Oral",
        subject="Civics",
        prompt="What is the difference between Fundamental Rights and Fundamental Duties in India?",
        required_any=(),
        exact_groups=(("right", "rights"), ("duty", "duties"), ("freedom", "equality", "citizen", "citizens")),
        expected_answer="Fundamental Rights guarantee equality/freedom; Fundamental Duties are citizens' duties.",
    ),
    ExamQuestion(
        qid="C5-3",
        standard="Class 5",
        section="Theory Oral",
        subject="Computer Studies",
        prompt="Why is an algorithm written before coding blocks in Scratch?",
        required_any=(),
        exact_groups=(("step", "steps", "plan", "logic"), ("scratch", "code", "program", "blocks")),
        expected_answer="To plan clear step-by-step logic before building code blocks in Scratch.",
    ),
    ExamQuestion(
        qid="C5-4",
        standard="Class 5",
        section="Reasoning Problem",
        subject="Math Speed",
        prompt="A train travels 60 km in 1 hour. How many km does it travel in 3 hours?",
        required_any=("180",),
        expected_answer="60 * 3 = 180 km",
    ),
    ExamQuestion(
        qid="C5-5",
        standard="Class 5",
        section="Communication Viva",
        subject="Oral Introduction",
        prompt="Give a clear two-sentence polite self-introduction for a school science viva.",
        required_any=(),
        exact_groups=(("hello", "good", "name", "i am"), ("science", "class", "learn", "thank", "project")),
        expected_answer="Good morning! I am a Class 5 student excited to present my science project today.",
        min_words=8,
    ),
    ExamQuestion(
        qid="C5-6",
        standard="Class 5",
        section="Think & Explain",
        subject="Computer Safety Own Words",
        prompt="Why should you never share your home address or passwords with strangers on the internet? Think and explain in your own words.",
        required_any=(),
        exact_groups=(("safe", "safety", "danger", "harm", "steal", "protect", "private"), ("stranger", "strangers", "account", "address", "password", "misuse")),
        expected_answer="Sharing private details or passwords lets strangers misuse accounts or harm your safety online.",
        min_words=7,
    ),
)


def _load_model_module() -> Any:
    path = FACTORY_DIR / "scripts" / "04_scratch_transformer.py"
    spec = importlib.util.spec_from_file_location("scratch_transformer", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load {path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["scratch_transformer"] = mod
    spec.loader.exec_module(mod)
    return mod


def _has_token_in_text(word: str, text_lower: str) -> bool:
    if len(word) <= 2 or word.isdigit():
        return bool(re.search(rf"\b{re.escape(word)}\b", text_lower))
    return word in text_lower


def _strip_think_for_eval(text: str) -> tuple[str, str, bool]:
    """Return (visible_answer, think_text, think_balanced)."""
    open_cnt = text.count("<think>")
    close_cnt = text.count("</think>")
    balanced = (open_cnt == close_cnt) and not (open_cnt > 0 and "</think>" not in text)
    think_text = ""
    visible = text
    if "<think>" in text and "</think>" in text:
        think_text = text.split("<think>", 1)[1].split("</think>", 1)[0].strip()
        visible = text.split("</think>", 1)[1].strip()
    elif "</think>" in visible:
        visible = visible.split("</think>", 1)[1].strip()
    return (visible or text.replace("<think>", "").replace("</think>", "").strip()), think_text, balanced


def grade_response(q: ExamQuestion, response: str) -> dict[str, Any]:
    """Deterministically grade Academic Accuracy (0-16) and Communication Clarity (0-4) = 20 pts."""
    clean = response.strip()
    visible, think_text, think_balanced = _strip_think_for_eval(clean)
    lower = visible.lower()

    # Academic Factual Accuracy (0..16 pts -> 80% weight)
    if q.exact_groups:
        hits = sum(1 for grp in q.exact_groups if any(_has_token_in_text(tok, lower) for tok in grp))
        acc_pts = round(16.0 * hits / len(q.exact_groups), 1)
    elif q.required_any:
        hit = any(_has_token_in_text(tok, lower) for tok in q.required_any)
        acc_pts = 16.0 if hit else 0.0
    else:
        acc_pts = 0.0

    # Strict anti-rote check for comprehension & grammar edit prompts with quoted sentences
    if q.quote_anchor_any and acc_pts > 0.0:
        if not any(_has_token_in_text(tok, lower) for tok in q.quote_anchor_any):
            acc_pts = 0.0

    # Communication Skills, Thinking Quality & Fluency (0..4 pts -> 20% weight)
    char_loop = bool(re.search(r"(.)\1{6,}", clean))
    words = re.findall(r"[a-zA-Z0-9']+", lower)
    think_words = re.findall(r"[a-zA-Z0-9']+", think_text.lower())
    low_diversity = len(words) >= 8 and (len(set(words)) / len(words) < 0.38)
    too_short = len(visible) < 1 or len(words) == 0
    degenerate = char_loop or low_diversity or too_short
    weird_ctrl = "<|user|>" in clean
    missing_think = q.require_think and (not think_balanced or len(think_words) < 4)

    if degenerate or weird_ctrl or acc_pts == 0.0:
        comm_pts = 0.0
    elif missing_think:
        comm_pts = 1.0
    elif len(words) < q.min_words or (q.section in {"Theory Oral", "Communication Viva", "Think & Explain"} and len(words) < 5):
        comm_pts = 2.0
    else:
        comm_pts = 4.0

    total = round(acc_pts + comm_pts, 1)

    return {
        "qid": q.qid,
        "standard": q.standard,
        "section": q.section,
        "subject": q.subject,
        "prompt": q.prompt,
        "expected": q.expected_answer,
        "response": clean,
        "visible_answer": visible,
        "score": total,
        "max_score": 20.0,
        "acc_pts": acc_pts,
        "comm_pts": comm_pts,
        "degenerate_loop": degenerate,
    }


class VoiceVivaEngine:
    """Optional local TTS (Kokoro ONNX / macOS say) + STT (faster-whisper) oral viva wrapper."""

    def __init__(self, voice_dir: Path, stt_model_id: str = "Systran/faster-whisper-base.en", play_audio: bool = False):
        self.voice_dir = voice_dir
        self.voice_dir.mkdir(parents=True, exist_ok=True)
        self.stt_model_id = stt_model_id
        self.play_audio = play_audio
        self._kokoro = None
        kokoro_onnx_file = FACTORY_DIR / "data" / "voice_models" / "kokoro-v1.0.onnx"
        kokoro_voices_file = FACTORY_DIR / "data" / "voice_models" / "voices-v1.0.bin"
        if kokoro_onnx_file.exists() and kokoro_voices_file.exists():
            from kokoro_onnx import Kokoro

            self._kokoro = Kokoro(str(kokoro_onnx_file), str(kokoro_voices_file))
        self._say_bin = shutil.which("say")
        self._afplay_bin = shutil.which("afplay")

    def synthesize(self, text: str, wav_path: Path) -> bool:
        spoken = " ".join(text.replace("<think>", "").replace("</think>", "").split())[:500]
        if not spoken:
            return False
        if self._kokoro is not None:
            import soundfile as sf

            audio, sr = self._kokoro.create(spoken, voice="af_heart", speed=1.0, lang="en-us")
            sf.write(str(wav_path), audio, sr)
        elif self._say_bin:
            subprocess.run(  # noqa: S603
                [self._say_bin, "--data-format=LEI16@16000", "-o", str(wav_path), spoken],
                check=True,
            )
        else:
            return False
        if self.play_audio and self._afplay_bin and wav_path.exists():
            subprocess.run([self._afplay_bin, str(wav_path)], check=False)  # noqa: S603
        return wav_path.exists()

    def transcribe_files(self, wav_map: dict[str, str]) -> dict[str, str]:
        """Run faster-whisper in a clean child process (avoids OpenMP collision with PyTorch)."""
        if not wav_map:
            return {}
        worker = (
            "import json, sys, numpy as np, soundfile as sf; "
            "from faster_whisper import WhisperModel; "
            "payload = json.loads(sys.argv[1]); "
            "model = WhisperModel(payload['model'], device='cpu', compute_type='int8'); "
            "out = {}; "
            "\nfor k, p in payload['files'].items():\n"
            "    audio, sr = sf.read(p, dtype='float32')\n"
            "    if audio.ndim > 1:\n"
            "        audio = audio.mean(axis=1)\n"
            "    if sr != 16000 and len(audio) > 0:\n"
            "        n_out = max(1, int(round(len(audio) * 16000 / sr)))\n"
            "        xp = np.arange(len(audio))\n"
            "        audio = np.interp(np.linspace(0, len(audio) - 1, n_out), xp, audio).astype('float32')\n"
            "    segs, _ = model.transcribe(audio, beam_size=1)\n"
            "    out[k] = ' '.join(s.text.strip() for s in segs).strip()\n"
            "print(json.dumps(out))"
        )
        print(f"[voice] Transcribing {len(wav_map)} spoken viva clips via {self.stt_model_id}...")
        proc = subprocess.run(  # noqa: S603
            [sys.executable, "-c", worker, json.dumps({"model": self.stt_model_id, "files": wav_map})],
            check=True,
            capture_output=True,
            text=True,
        )
        last_line = [ln for ln in proc.stdout.splitlines() if ln.strip()][-1]
        return dict(json.loads(last_line))

    def attach_voice_scores(self, items: list[dict[str, Any]]) -> None:
        wav_map: dict[str, str] = {}
        for item in items:
            wav = self.voice_dir / f"a_{item['qid']}.wav"
            if self.synthesize(item["visible_answer"], wav):
                wav_map[item["qid"]] = str(wav)
        transcripts = self.transcribe_files(wav_map)
        for item in items:
            qid = item["qid"]
            if qid not in transcripts:
                continue
            heard = transcripts[qid]
            ref_words = set(re.findall(r"[a-z0-9]+", item["visible_answer"].lower()))
            hyp_words = set(re.findall(r"[a-z0-9]+", heard.lower()))
            overlap = round(100.0 * len(ref_words & hyp_words) / max(len(ref_words), 1), 1)
            item["voice_check"] = {
                "audio_path": wav_map[qid],
                "stt_transcript": heard,
                "intelligibility_pct": overlap,
            }


def evaluate_standards(
    model: Any,
    tok: Tokenizer,
    device: str,
    *,
    standards: tuple[str, ...] = STANDARD_ORDER,
    temperature: float = 0.6,
    max_new_tokens: int = 96,
    voice_engine: VoiceVivaEngine | None = None,
) -> tuple[list[dict[str, Any]], str | None]:
    stop_ids = {tok.token_to_id("<|end|>"), tok.token_to_id("<|eos|>")}
    stop_ids.discard(None)

    standard_summaries: list[dict[str, Any]] = []
    first_failed_standard: str | None = None

    for std in standards:
        qs = [q for q in SCHOOL_EXAM_PAPERS if q.standard == std]
        std_results: list[dict[str, Any]] = []
        for q in qs:
            if voice_engine is not None:
                voice_engine.synthesize(q.prompt, voice_engine.voice_dir / f"q_{q.qid}.wav")
            prompt_text = f"<|user|>{q.prompt}<|end|>\n<|assistant|>"
            enc = tok.encode(prompt_text)
            inp = torch.tensor([enc.ids], dtype=torch.long, device=device)
            torch.manual_seed(42)
            out_ids = model.generate(
                inp,
                max_new_tokens=max_new_tokens,
                temperature=temperature,
                top_k=40,
                top_p=0.9,
                repetition_penalty=1.18,
                stop_token_ids=stop_ids,
            )
            gen_ids = out_ids[0, len(enc.ids) :].tolist()
            decoded = tok.decode(gen_ids, skip_special_tokens=False)
            for end_tok in ("<|end|>", "<|eos|>"):
                if end_tok in decoded:
                    decoded = decoded.split(end_tok, 1)[0]
            res = grade_response(q, decoded)
            std_results.append(res)

        if voice_engine is not None:
            voice_engine.attach_voice_scores(std_results)

        earned = sum(r["score"] for r in std_results)
        possible = sum(r["max_score"] for r in std_results)
        acc_pct = round(100.0 * sum(r["acc_pts"] for r in std_results) / (16.0 * max(len(std_results), 1)), 1)
        comm_pct = round(100.0 * sum(r["comm_pts"] for r in std_results) / (4.0 * max(len(std_results), 1)), 1)
        pct = round(100.0 * earned / possible, 1) if possible else 0.0
        promoted = pct >= PASS_THRESHOLD_PCT
        if not promoted and first_failed_standard is None:
            first_failed_standard = std
        status = "PROMOTED" if promoted else "FAIL (NEEDS REFINEMENT)"
        print(
            f"  [{std:11s}] {earned:5.1f}/{possible:5.1f} "
            f"({pct:5.1f}% | Acad={acc_pct:5.1f}% Comm={comm_pct:5.1f}%) -> {status}"
        )
        standard_summaries.append(
            {
                "standard": std,
                "earned": round(earned, 1),
                "possible": round(possible, 1),
                "pct": pct,
                "academic_pct": acc_pct,
                "communication_pct": comm_pct,
                "promoted": promoted,
                "status": status,
                "questions": std_results,
            }
        )
    return standard_summaries, first_failed_standard


def _infer_ckpt_dims(state: dict[str, torch.Tensor]) -> tuple[int, int, int, int, int]:
    emb = state["tok_emb.weight"]
    vocab_size, dim = int(emb.shape[0]), int(emb.shape[1])
    layer_ids = {int(k.split(".")[1]) for k in state if k.startswith("layers.")}
    n_layers = (max(layer_ids) + 1) if layer_ids else 8
    hidden_dim = int(state["layers.0.ffn.w1.weight"].shape[0])
    n_heads = 12 if dim == 768 else (16 if dim == 1024 else 8)
    return vocab_size, dim, n_layers, n_heads, hidden_dim


def run_school_exam(
    *,
    ckpt_path: Path,
    tokenizer_path: Path,
    out_dir: Path,
    temperature: float = 0.6,
    max_new_tokens: int = 96,
    only_standards: tuple[str, ...] = STANDARD_ORDER,
    voice: bool = False,
    play_audio: bool = False,
) -> dict[str, Any]:
    if not ckpt_path.exists():
        raise FileNotFoundError(f"Checkpoint not found: {ckpt_path}")
    if not tokenizer_path.exists():
        raise FileNotFoundError(f"Tokenizer not found: {tokenizer_path}")

    device = "mps" if torch.backends.mps.is_available() else ("cuda" if torch.cuda.is_available() else "cpu")
    state = torch.load(ckpt_path, map_location="cpu", weights_only=True)
    vocab_size, dim, n_layers, n_heads, hidden_dim = _infer_ckpt_dims(state)

    mod = _load_model_module()
    model = mod.DhruvScratchLLM(
        vocab_size=vocab_size,
        dim=dim,
        n_layers=n_layers,
        n_heads=n_heads,
        hidden_dim=hidden_dim,
        max_seq_len=1024,
    ).to(device)
    model.load_state_dict(state, strict=True)
    model.eval()

    tok = Tokenizer.from_file(str(tokenizer_path))
    param_m = sum(p.numel() for p in model.parameters()) / 1e6
    print(f"[exam] Loaded {ckpt_path.name} ({param_m:.2f}M params, vocab={vocab_size}, dim={dim}) on {device}")

    voice_engine = VoiceVivaEngine(out_dir / "track_a_voice_exam", play_audio=play_audio) if voice else None
    standard_summaries, first_failed_standard = evaluate_standards(
        model,
        tok,
        device,
        standards=only_standards,
        temperature=temperature,
        max_new_tokens=max_new_tokens,
        voice_engine=voice_engine,
    )

    total_earned = sum(s["earned"] for s in standard_summaries)
    total_possible = sum(s["possible"] for s in standard_summaries)
    overall_pct = round(100.0 * total_earned / total_possible, 1) if total_possible else 0.0
    passed_count = sum(1 for s in standard_summaries if s["promoted"])

    report = {
        "checkpoint": str(ckpt_path),
        "device": device,
        "params_m": round(param_m, 2),
        "pass_threshold_pct": PASS_THRESHOLD_PCT,
        "overall_earned": round(total_earned, 1),
        "overall_possible": round(total_possible, 1),
        "overall_pct": overall_pct,
        "standards_passed": passed_count,
        "standards_total": len(STANDARD_ORDER),
        "first_blocked_standard": first_failed_standard,
        "standards": standard_summaries,
    }

    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "track_a_school_report_card.json"
    md_path = out_dir / "track_a_school_report_card.md"
    json_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    lines = [
        "# DhruvScratchLLM — Standard-by-Standard School Report Card (Nursery -> Class 5)",
        "",
        f"- **Checkpoint:** `{ckpt_path.name}` ({round(param_m, 2)}M params on `{device}`)",
        f"- **Promotion Rule:** `>= {PASS_THRESHOLD_PCT:.0f}%` required per standard",
        f"- **Overall Score:** `{total_earned:.1f} / {total_possible:.1f}` (`{overall_pct:.1f}%`) | "
        f"Standards Passed: `{passed_count} / {len(STANDARD_ORDER)}`",
        f"- **Blocked At:** `{first_failed_standard or 'None (All Standards Promoted!)'}`",
        "",
        "| Standard | Score | Percentage | Academic | Comm | Result |",
        "|---|---:|---:|---:|---:|---|",
    ]
    lines.extend(
        f"| {s['standard']} | {s['earned']:.1f}/{s['possible']:.1f} | {s['pct']:.1f}% | "
        f"{s['academic_pct']:.1f}% | {s['communication_pct']:.1f}% | {s['status']} |"
        for s in standard_summaries
    )

    for s in standard_summaries:
        lines.extend(["", f"## {s['standard']} ({s['pct']:.1f}% — {s['status']})", ""])
        for r in s["questions"]:
            resp_preview = r["response"].replace("\n", " ")[:220]
            loop_flag = " `[LOOP/DEGENERATE]`" if r["degenerate_loop"] else ""
            lines.append(f"- **{r['qid']} [{r['section']} — {r['subject']}]:** `{r['score']:.1f}/20`{loop_flag}")
            lines.append(f"  - Q: {r['prompt']}")
            lines.append(f"  - Expected: {r['expected']}")
            lines.append(f"  - Model: `{resp_preview or '<empty>'}`")
            if r.get("voice_check"):
                vc = r["voice_check"]
                lines.append(
                    f"  - Voice STT ({vc['intelligibility_pct']:.1f}% clarity): `{vc['stt_transcript']}`"
                )

    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"[ok] Saved school report card: {md_path}")
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ckpt", type=Path, default=DEFAULT_CKPT)
    parser.add_argument("--tokenizer", type=Path, default=DEFAULT_TOK)
    parser.add_argument("--out-dir", type=Path, default=PROCESSED_DIR)
    parser.add_argument("--temperature", type=float, default=0.6)
    parser.add_argument("--max-new-tokens", type=int, default=96)
    parser.add_argument("--standards", default=",".join(STANDARD_ORDER), help="Comma-separated standards to test")
    parser.add_argument("--voice", action="store_true", help="Synthesize oral Q&A WAVs and check STT intelligibility")
    parser.add_argument("--play-audio", action="store_true", help="Play spoken questions & answers through Mac speaker")
    args = parser.parse_args(argv)

    selected = tuple(s.strip() for s in args.standards.split(",") if s.strip())
    run_school_exam(
        ckpt_path=args.ckpt,
        tokenizer_path=args.tokenizer,
        out_dir=args.out_dir,
        temperature=args.temperature,
        max_new_tokens=args.max_new_tokens,
        only_standards=selected or STANDARD_ORDER,
        voice=args.voice,
        play_audio=args.play_audio,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
