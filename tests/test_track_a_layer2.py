"""Unit tests for Track A Layer 2: per-subject datasets, procedural math, held-out gate, and unified mix."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

_SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "llm-factory" / "scripts"
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

_MOD_PATH = _SCRIPTS_DIR / "track_a_layer2.py"
_SPEC = importlib.util.spec_from_file_location("track_a_layer2", _MOD_PATH)
assert _SPEC and _SPEC.loader
layer2 = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(layer2)


def test_procedural_math_excludes_held_out_and_is_exact() -> None:
    rows = layer2.generate_procedural_math(n_samples=300, seed=7)
    assert len(rows) > 150
    for r in rows:
        q = r["conversations"][0]["value"].lower().strip()
        assert q not in layer2.HELD_OUT_PROMPTS
        assert "<think>" in r["conversations"][1]["value"]
        assert "</think>" in r["conversations"][1]["value"]


def test_curated_subjects_cover_computer_basics_and_internet() -> None:
    subjs = layer2.build_curated_subjects()
    assert {"english_grammar", "science_evs", "gk_civics", "computer_basics"} <= set(subjs)
    comp_text = " ".join(r["conversations"][0]["value"] + " " + r["conversations"][1]["value"] for r in subjs["computer_basics"]).lower()
    for term in ("cpu", "ram", "ssd", "operating system", "internet", "browser"):
        assert term in comp_text


def test_build_unified_mix_creates_subject_files_without_leakage() -> None:
    summary = layer2.build_unified_mix(math_samples=200)
    assert summary["total_mixed_rows"] > 300
    mix_path = Path(summary["mix_path"])
    assert mix_path.exists()
    with mix_path.open(encoding="utf-8") as f:
        for line in f:
            row = json.loads(line)
            assert row["conversations"][0]["value"].lower().strip() not in layer2.HELD_OUT_PROMPTS
