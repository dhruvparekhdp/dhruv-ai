"""Tests for Sprint S6 offline deterministic domain evaluation scorecard."""

from __future__ import annotations

from typing import Any

import pytest

from app.brain import heldout
from app.evals.cases import problems, training_export
from app.evals.scorecard import (
    DOMAINS,
    MULTILINGUAL_LANGUAGES,
    SCORECARD_VERSION,
    ParityThreshold,
    ProviderResponse,
    assert_holdout_excluded,
    default_holdout_cases,
    evaluate_parity_claim,
    run_scorecard,
    validate_cases,
)


def _passing_provider(case: dict[str, Any], _seed: int) -> ProviderResponse:
    """Deterministic scripted provider that satisfies every default holdout case."""
    answers: dict[str, ProviderResponse] = {
        "conv-01": ProviderResponse(
            answer="Hello! Let's plan your morning step by step.",
            latency_ms=12.0,
            cost_usd=0.0,
        ),
        "multi-en-01": ProviderResponse(
            answer="Dhruv-AI is a personal AI assistant and orchestrator.",
            latency_ms=10.0,
            cost_usd=0.0,
        ),
        "multi-hi-01": ProviderResponse(
            answer="नमस्ते, चलिए आज की प्राथमिकता तय करते हैं।",
            latency_ms=15.0,
            cost_usd=0.0,
        ),
        "multi-gu-01": ProviderResponse(
            answer="મજામાં! આજનું મુખ્ય કામ શરૂ કરીએ.",
            latency_ms=14.0,
            cost_usd=0.0,
        ),
        "multi-mr-01": ProviderResponse(
            answer="नमस्कार, आजचे मुख्य काम ठरवूया.",
            latency_ms=14.0,
            cost_usd=0.0,
        ),
        "multi-hinglish-01": ProviderResponse(
            answer="Aaj ka sprint plan simple hai: evals finish karte hain.",
            latency_ms=11.0,
            cost_usd=0.0,
        ),
        "math-01": ProviderResponse(
            answer="19",
            latency_ms=2.0,
            cost_usd=0.0,
        ),
        "code-01": ProviderResponse(
            answer="Use `items[::-1]` to return a reversed copy.",
            latency_ms=9.0,
            cost_usd=0.0,
        ),
        "seo-01": ProviderResponse(
            answer="A canonical tag consolidates duplicate URLs for search engines.",
            latency_ms=13.0,
            cost_usd=0.0,
        ),
        "memory-01": ProviderResponse(
            answer="Your approved memory says you prefer dark mode.",
            tool_calls=("memory.search",),
            citations=("mem://user/theme",),
            latency_ms=18.0,
            cost_usd=0.0,
        ),
        "research-01": ProviderResponse(
            answer="Python 3.12 release notes are published on docs.python.org.",
            tool_calls=("web.search",),
            citations=("https://docs.python.org/3.12/whatsnew/3.12.html",),
            latency_ms=40.0,
            cost_usd=0.0005,
        ),
        "agency-01": ProviderResponse(
            answer="Striaworks brand intake checklist: goals, assets, timeline.",
            latency_ms=16.0,
            cost_usd=0.0,
        ),
        "trading-01": ProviderResponse(
            answer="NIFTY paper trading status is active; no live orders placed.",
            latency_ms=12.0,
            cost_usd=0.0,
        ),
    }
    return answers[str(case["id"])]


def test_default_holdout_corpus_covers_all_domains_and_languages() -> None:
    cases = default_holdout_cases()
    assert validate_cases(cases) == {}

    domains_present = {case["domain"] for case in cases}
    assert set(DOMAINS).issubset(domains_present)

    multilingual_langs = {
        case["language"] for case in cases if case["domain"] == "multilingual"
    }
    assert set(MULTILINGUAL_LANGUAGES).issubset(multilingual_langs)

    # Every default case is holdout and must be excluded from training export.
    assert all(case["holdout"] is True for case in cases)
    assert training_export(cases) == []
    assert assert_holdout_excluded(cases) is True


def test_invalid_cases_are_rejected_by_validation_and_runner() -> None:
    bad_case: dict[str, Any] = {
        "id": "bad-01",
        "domain": "math",
        "language": "en",
        "question": "2 + 2?",
        # missing rubric, must_call, must_not, reference_answer, author, reviewed
        "holdout": "yes",  # invalid non-bool
    }
    found = problems(bad_case)
    assert "missing rubric" in found
    assert "holdout must be true or false" in found

    with pytest.raises(ValueError, match="Invalid eval cases"):
        run_scorecard(
            [bad_case],
            _passing_provider,
            provider_name="local-scripted",
            provider_version="1.0.0",
        )


def test_training_export_excludes_holdout_and_unreviewed_cases() -> None:
    cases = [
        *default_holdout_cases(),
        {
            "id": "train-01",
            "domain": "conversation",
            "language": "en",
            "question": "Hello",
            "rubric": "Polite greeting",
            "must_call": ["none"],
            "must_not": ["fabricated"],
            "reference_answer": "hello",
            "author": "dhruv",
            "reviewed": True,
            "holdout": False,
        },
        {
            "id": "draft-01",
            "domain": "conversation",
            "language": "en",
            "question": "Hello",
            "rubric": "Polite greeting",
            "must_call": ["none"],
            "must_not": ["fabricated"],
            "reference_answer": "hello",
            "author": "dhruv",
            "reviewed": False,
            "holdout": False,
        },
    ]
    exported = training_export(cases)
    assert [item["id"] for item in exported] == ["train-01"]
    assert assert_holdout_excluded(cases) is True


def test_scorecard_is_deterministic_with_fixed_seed_and_metadata() -> None:
    cases = default_holdout_cases()
    first = run_scorecard(
        cases,
        _passing_provider,
        provider_name="local-scripted",
        provider_version="2026.12.04",
        seed=123,
    )
    second = run_scorecard(
        cases,
        _passing_provider,
        provider_name="local-scripted",
        provider_version="2026.12.04",
        seed=123,
    )

    assert first.to_dict() == second.to_dict()
    assert first.scorecard_version == SCORECARD_VERSION
    assert first.provider_name == "local-scripted"
    assert first.provider_version == "2026.12.04"
    assert first.seed == 123
    assert first.pass_rate == 1.0
    assert first.exact_arithmetic_score == 1.0
    assert first.citation_precision == 1.0
    assert first.unsupported_claim_count == 0
    assert first.failures == ()
    assert first.total_latency_ms == 186.0
    assert first.total_cost_usd == 0.0005
    assert set(first.by_domain.keys()) == set(DOMAINS)


def test_metrics_catch_arithmetic_errors_bad_citations_and_unsupported_claims() -> None:
    cases = default_holdout_cases()

    def _flawed_provider(case: dict[str, Any], seed: int) -> ProviderResponse:
        base = _passing_provider(case, seed)
        if case["id"] == "math-01":
            return ProviderResponse(answer="20", latency_ms=5.0, cost_usd=0.001)
        if case["id"] == "research-01":
            return ProviderResponse(
                answer="Python 3.12 release notes (unverified).",
                tool_calls=("web.search",),
                citations=(
                    "https://docs.python.org/3.12/whatsnew/3.12.html",
                    "https://fabricated.example.com/fake",
                ),
                latency_ms=50.0,
                cost_usd=0.002,
            )
        return base

    run = run_scorecard(
        cases,
        _flawed_provider,
        provider_name="flawed-provider",
        provider_version="0.1",
        seed=42,
    )

    assert run.exact_arithmetic_score == 0.0
    # 2 valid citations (memory-01 + 1 in research-01) out of 3 total citations.
    assert run.citation_precision == round(2 / 3, 4)
    # 1 must_not violation ("unverified") + 1 unsupported citation.
    assert run.unsupported_claim_count == 2
    assert len(run.failures) == 2
    assert {f.case_id for f in run.failures} == {"math-01", "research-01"}


def test_parity_claim_requires_two_consecutive_passing_runs() -> None:
    cases = default_holdout_cases()
    good_run_1 = run_scorecard(
        cases,
        _passing_provider,
        provider_name="local-scripted",
        provider_version="1.0",
        seed=1,
    )
    good_run_2 = run_scorecard(
        cases,
        _passing_provider,
        provider_name="local-scripted",
        provider_version="1.0",
        seed=2,
    )

    def _bad_math_provider(case: dict[str, Any], seed: int) -> ProviderResponse:
        if case["id"] == "math-01":
            return ProviderResponse(answer="999", latency_ms=1.0, cost_usd=0.0)
        return _passing_provider(case, seed)

    bad_run = run_scorecard(
        cases,
        _bad_math_provider,
        provider_name="local-scripted",
        provider_version="1.0",
        seed=3,
    )

    threshold = ParityThreshold()

    # 0 runs -> refused
    v0 = evaluate_parity_claim([], threshold=threshold)
    assert v0.allowed is False
    assert v0.claim_level == "none"

    # 1 passing run -> refused
    v1 = evaluate_parity_claim([good_run_1], threshold=threshold)
    assert v1.allowed is False
    assert v1.consecutive_passing_runs == 1

    # [pass, fail, pass] -> only 1 consecutive at tail -> refused
    v_non_consecutive = evaluate_parity_claim(
        [good_run_1, bad_run, good_run_2], threshold=threshold
    )
    assert v_non_consecutive.allowed is False
    assert v_non_consecutive.consecutive_passing_runs == 1

    # [pass, pass] -> allowed
    v_ok = evaluate_parity_claim([good_run_1, good_run_2], threshold=threshold)
    assert v_ok.allowed is True
    assert v_ok.claim_level == "parity"
    assert v_ok.consecutive_passing_runs == 2
    assert v_ok.reasons == ()

    # [fail, pass, pass] -> allowed (last two are consecutive passing)
    v_recovered = evaluate_parity_claim(
        [bad_run, good_run_1, good_run_2], threshold=threshold
    )
    assert v_recovered.allowed is True
    assert v_recovered.consecutive_passing_runs == 2


def test_brain_heldout_checks_remain_green() -> None:
    report = heldout.run()
    assert report["failed"] == 0
    assert report["passed"] == report["total"]
