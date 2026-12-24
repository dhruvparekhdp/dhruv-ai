"""Unit tests for Track A Layer 3: zero exam leakage, 50/50 cumulative replay, and strict grader."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

_SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "llm-factory" / "scripts"
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

_MOD_PATH = _SCRIPTS_DIR / "track_a_layer3_school.py"
_SPEC = importlib.util.spec_from_file_location("track_a_layer3_school", _MOD_PATH)
assert _SPEC and _SPEC.loader
layer3 = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(layer3)


def test_zero_exam_leakage_across_all_grades() -> None:
    subjects = layer3.load_subject_rows()
    exam_qs = layer3.all_exam_prompts()
    for std in layer3.STANDARD_ORDER:
        pool = layer3.build_cumulative_pool(std, subjects)
        for row in pool:
            q = row["conversations"][0]["value"].lower().strip()
            assert q not in exam_qs, f"Exam question leaked into {std} training pool: {q}"


def test_cumulative_pool_always_retains_communication_replay() -> None:
    subjects = layer3.load_subject_rows()
    for std in layer3.STANDARD_ORDER:
        pool = layer3.build_cumulative_pool(std, subjects)
        subjs_present = {r.get("subject") for r in pool}
        assert "communication" in subjs_present, f"{std} dropped communication replay!"


def test_strict_grader_catches_v7_failures_and_passes_real_answers() -> None:
    # Old v7 failures MUST fail strictly
    ok1, _ = layer3.grade_exam_response("hi", "4 * 2 = 4.", "comm_clean", ("hi", "hello", "help"))
    assert not ok1

    ok2, _ = layer3.grade_exam_response("what is 12 + 10?", "<think>12+10</think>\n12 + 10 = 23.", "exact_num", "22")
    assert not ok2

    ok3, _ = layer3.grade_exam_response("what is internet?", "One hour has 60 minutes.", "keywords_any_2", ("network", "connect", "computer"))
    assert not ok3

    # Real accurate answers MUST pass
    p1, _ = layer3.grade_exam_response("hi", "Hi! Hello, how can I help you today?", "comm_clean", ("hi", "hello", "help"))
    assert p1

    p2, _ = layer3.grade_exam_response("what is 12 + 10?", "<think>12 + 10 = 22.</think>\n12 + 10 = 22.", "exact_num", "22")
    assert p2

    p3, _ = layer3.grade_exam_response("what is internet?", "The Internet is a global network connecting millions of computers.", "keywords_any_2", ("network", "connect", "computer"))
    assert p3
