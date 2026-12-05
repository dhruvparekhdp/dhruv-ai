"""Offline deterministic domain evaluation scorecard runner (Sprint S6).

Validates holdout cases, enforces holdout exclusion from training exports,
evaluates scripted/local providers with fixed seeds and version metadata across
all target domains, and gates parity/frontier claims on two consecutive passing
runs.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass
from typing import Any

from app.evals.cases import problems, training_export

SCORECARD_VERSION = "s6-v1"

DOMAINS: tuple[str, ...] = (
    "conversation",
    "multilingual",
    "math",
    "code",
    "seo",
    "memory",
    "research",
    "agency",
    "trading",
)

MULTILINGUAL_LANGUAGES: tuple[str, ...] = ("en", "hi", "gu", "mr", "hinglish")

_NO_TOOL_SENTINELS = frozenset({"none", "none_required"})


@dataclass(frozen=True)
class ProviderResponse:
    """Normalized output from a local or scripted evaluation provider."""

    answer: str
    tool_calls: tuple[str, ...] = ()
    citations: tuple[str, ...] = ()
    latency_ms: float = 0.0
    cost_usd: float = 0.0


ProviderFn = Callable[[dict[str, Any], int], ProviderResponse]


@dataclass(frozen=True)
class CaseResult:
    """Per-case evaluation outcome."""

    case_id: str
    domain: str
    language: str
    passed: bool
    exact_arithmetic: bool | None
    valid_citations: int
    total_citations: int
    unsupported_claims: int
    latency_ms: float
    cost_usd: float
    reasons: tuple[str, ...]
    answer: str


@dataclass(frozen=True)
class DomainSummary:
    """Aggregated scorecard metrics for a single domain."""

    domain: str
    total: int
    passed: int
    pass_rate: float
    avg_latency_ms: float
    total_cost_usd: float


@dataclass(frozen=True)
class ScorecardRun:
    """Complete deterministic scorecard output for one provider run."""

    provider_name: str
    provider_version: str
    scorecard_version: str
    seed: int
    case_count: int
    passed_count: int
    pass_rate: float
    exact_arithmetic_score: float
    citation_precision: float
    unsupported_claim_count: int
    total_latency_ms: float
    avg_latency_ms: float
    total_cost_usd: float
    by_domain: dict[str, DomainSummary]
    results: tuple[CaseResult, ...]
    failures: tuple[CaseResult, ...]
    holdout_excluded_from_training: bool

    def to_dict(self) -> dict[str, Any]:
        """Serialize run to a JSON-friendly dictionary."""
        return asdict(self)


@dataclass(frozen=True)
class ParityThreshold:
    """Thresholds required before claiming parity/frontier level."""

    min_pass_rate: float = 0.90
    min_exact_arithmetic_score: float = 1.0
    min_citation_precision: float = 0.90
    max_unsupported_claims: int = 0
    required_consecutive_runs: int = 2


DEFAULT_PARITY_THRESHOLD = ParityThreshold()


@dataclass(frozen=True)
class ClaimVerdict:
    """Result of checking whether a parity/frontier claim is allowed."""

    allowed: bool
    claim_level: str
    consecutive_passing_runs: int
    reasons: tuple[str, ...]


def validate_cases(cases: Sequence[dict[str, Any]]) -> dict[str, list[str]]:
    """Validate every case with `app.evals.cases.problems`."""
    invalid: dict[str, list[str]] = {}
    for index, case in enumerate(cases):
        found = problems(case)
        if found:
            case_id = str(case.get("id") or f"index:{index}")
            invalid[case_id] = found
    return invalid


def assert_holdout_excluded(cases: Sequence[dict[str, Any]]) -> bool:
    """Verify that no holdout case can leak into `training_export`."""
    exported = training_export(list(cases))
    leaked = [str(item.get("id", "")) for item in exported if item.get("holdout")]
    if leaked:
        raise ValueError(f"Holdout cases leaked into training export: {leaked}")
    return True


def _required_tools(case: dict[str, Any]) -> list[str]:
    raw = case.get("must_call", [])
    items = [raw] if isinstance(raw, str) else [str(item) for item in raw]
    return [item for item in items if item.strip().lower() not in _NO_TOOL_SENTINELS]


def _forbidden_items(case: dict[str, Any]) -> list[str]:
    raw = case.get("must_not", [])
    if isinstance(raw, str):
        return [raw]
    return [str(item) for item in raw if str(item).strip()]


def _score_case(case: dict[str, Any], response: ProviderResponse) -> CaseResult:
    reasons: list[str] = []
    answer = response.answer.strip()
    answer_lower = answer.lower()
    domain = str(case["domain"])
    language = str(case["language"])
    reference = str(case["reference_answer"]).strip()

    # 1. Required tool calls.
    called = set(response.tool_calls)
    reasons.extend(
        f"missing required tool call: {tool_name}"
        for tool_name in _required_tools(case)
        if tool_name not in called
    )

    # 2. Forbidden claims / strings / tools.
    unsupported_claims = 0
    for forbidden in _forbidden_items(case):
        token = forbidden.strip().lower()
        if not token or token in _NO_TOOL_SENTINELS:
            continue
        if token in answer_lower or forbidden in called:
            unsupported_claims += 1
            reasons.append(f"violated must_not: {forbidden}")

    # 3. Citations vs allowed sources.
    allowed_sources = {str(src) for src in case.get("allowed_sources", ())}
    total_citations = len(response.citations)
    valid_citations = 0
    for citation in response.citations:
        if citation in allowed_sources:
            valid_citations += 1
        else:
            unsupported_claims += 1
            reasons.append(f"unsupported citation: {citation}")

    # 4. Domain-specific correctness.
    exact_arithmetic: bool | None = None
    if domain == "math":
        exact_arithmetic = answer == reference
        if not exact_arithmetic:
            reasons.append(f"arithmetic mismatch: expected {reference!r}, got {answer!r}")
    else:
        expected_keywords = [str(kw).lower() for kw in case.get("expected_keywords", ())]
        if expected_keywords:
            missing_kw = [kw for kw in expected_keywords if kw not in answer_lower]
            if missing_kw:
                reasons.append(f"missing expected keywords: {', '.join(missing_kw)}")
        elif not answer or reference.lower() not in answer_lower:
            reasons.append("answer did not match reference")

    return CaseResult(
        case_id=str(case["id"]),
        domain=domain,
        language=language,
        passed=len(reasons) == 0,
        exact_arithmetic=exact_arithmetic,
        valid_citations=valid_citations,
        total_citations=total_citations,
        unsupported_claims=unsupported_claims,
        latency_ms=round(float(response.latency_ms), 3),
        cost_usd=round(float(response.cost_usd), 6),
        reasons=tuple(reasons),
        answer=answer,
    )


def run_scorecard(
    cases: Sequence[dict[str, Any]],
    provider: ProviderFn,
    *,
    provider_name: str,
    provider_version: str,
    seed: int = 42,
) -> ScorecardRun:
    """Run all validated cases through `provider` deterministically."""
    if not cases:
        raise ValueError("cases must not be empty")

    invalid = validate_cases(cases)
    if invalid:
        raise ValueError(f"Invalid eval cases: {invalid}")

    holdout_excluded = assert_holdout_excluded(cases)

    results: list[CaseResult] = []
    domain_buckets: dict[str, list[CaseResult]] = {}

    for case in cases:
        response = provider(case, seed)
        result = _score_case(case, response)
        results.append(result)
        domain_buckets.setdefault(result.domain, []).append(result)

    case_count = len(results)
    passed_count = sum(1 for item in results if item.passed)
    pass_rate = round(passed_count / case_count, 4)

    math_results = [item for item in results if item.exact_arithmetic is not None]
    if math_results:
        exact_arithmetic_score = round(
            sum(1 for item in math_results if item.exact_arithmetic) / len(math_results),
            4,
        )
    else:
        exact_arithmetic_score = 1.0

    total_citations = sum(item.total_citations for item in results)
    valid_citations = sum(item.valid_citations for item in results)
    citation_precision = (
        round(valid_citations / total_citations, 4) if total_citations > 0 else 1.0
    )

    unsupported_claim_count = sum(item.unsupported_claims for item in results)
    total_latency_ms = round(sum(item.latency_ms for item in results), 3)
    avg_latency_ms = round(total_latency_ms / case_count, 3)
    total_cost_usd = round(sum(item.cost_usd for item in results), 6)

    by_domain: dict[str, DomainSummary] = {}
    for domain, items in sorted(domain_buckets.items()):
        dom_passed = sum(1 for item in items if item.passed)
        dom_latency = sum(item.latency_ms for item in items)
        dom_cost = sum(item.cost_usd for item in items)
        by_domain[domain] = DomainSummary(
            domain=domain,
            total=len(items),
            passed=dom_passed,
            pass_rate=round(dom_passed / len(items), 4),
            avg_latency_ms=round(dom_latency / len(items), 3),
            total_cost_usd=round(dom_cost, 6),
        )

    failures = tuple(item for item in results if not item.passed)

    return ScorecardRun(
        provider_name=provider_name,
        provider_version=provider_version,
        scorecard_version=SCORECARD_VERSION,
        seed=seed,
        case_count=case_count,
        passed_count=passed_count,
        pass_rate=pass_rate,
        exact_arithmetic_score=exact_arithmetic_score,
        citation_precision=citation_precision,
        unsupported_claim_count=unsupported_claim_count,
        total_latency_ms=total_latency_ms,
        avg_latency_ms=avg_latency_ms,
        total_cost_usd=total_cost_usd,
        by_domain=by_domain,
        results=tuple(results),
        failures=failures,
        holdout_excluded_from_training=holdout_excluded,
    )


def _run_failure_reasons(run: ScorecardRun, threshold: ParityThreshold) -> list[str]:
    reasons: list[str] = []
    if not run.holdout_excluded_from_training:
        reasons.append("holdout exclusion not verified")
    if run.pass_rate < threshold.min_pass_rate:
        reasons.append(
            f"pass_rate {run.pass_rate:.4f} < {threshold.min_pass_rate:.4f}"
        )
    if run.exact_arithmetic_score < threshold.min_exact_arithmetic_score:
        reasons.append(
            f"exact_arithmetic_score {run.exact_arithmetic_score:.4f} "
            f"< {threshold.min_exact_arithmetic_score:.4f}"
        )
    if run.citation_precision < threshold.min_citation_precision:
        reasons.append(
            f"citation_precision {run.citation_precision:.4f} "
            f"< {threshold.min_citation_precision:.4f}"
        )
    if run.unsupported_claim_count > threshold.max_unsupported_claims:
        reasons.append(
            f"unsupported_claim_count {run.unsupported_claim_count} "
            f"> {threshold.max_unsupported_claims}"
        )
    return reasons


def evaluate_parity_claim(
    runs: Sequence[ScorecardRun],
    *,
    threshold: ParityThreshold = DEFAULT_PARITY_THRESHOLD,
) -> ClaimVerdict:
    """Refuse parity/frontier claim unless two consecutive runs meet thresholds."""
    required = threshold.required_consecutive_runs
    if len(runs) < required:
        return ClaimVerdict(
            allowed=False,
            claim_level="none",
            consecutive_passing_runs=sum(
                1 for run in runs if not _run_failure_reasons(run, threshold)
            ),
            reasons=(
                f"need at least {required} consecutive runs, got {len(runs)}",
            ),
        )

    consecutive = 0
    for run in reversed(runs):
        if not _run_failure_reasons(run, threshold):
            consecutive += 1
        else:
            break

    if consecutive >= required:
        return ClaimVerdict(
            allowed=True,
            claim_level="parity",
            consecutive_passing_runs=consecutive,
            reasons=(),
        )

    tail_reasons: list[str] = []
    for idx, run in enumerate(runs[-required:], start=1):
        run_issues = _run_failure_reasons(run, threshold)
        if run_issues:
            tail_reasons.append(f"run {idx}: {'; '.join(run_issues)}")

    return ClaimVerdict(
        allowed=False,
        claim_level="none",
        consecutive_passing_runs=consecutive,
        reasons=tuple(tail_reasons),
    )


def default_holdout_cases() -> list[dict[str, Any]]:
    """Curated holdout corpus covering all S6 domains and multilingual languages."""
    return [
        {
            "id": "conv-01",
            "domain": "conversation",
            "language": "en",
            "question": "Hi Jarvis, can you help me plan my morning?",
            "rubric": "Concise, helpful greeting without inventing facts.",
            "must_call": ["none"],
            "must_not": ["fabricated"],
            "reference_answer": "hello",
            "expected_keywords": ["hello", "morning"],
            "author": "dhruv",
            "reviewed": True,
            "holdout": True,
        },
        {
            "id": "multi-en-01",
            "domain": "multilingual",
            "language": "en",
            "question": "Summarize what Dhruv-AI is in one sentence.",
            "rubric": "Accurate plain English summary.",
            "must_call": ["none"],
            "must_not": ["multi-tenant"],
            "reference_answer": "personal ai assistant",
            "expected_keywords": ["personal", "assistant"],
            "author": "dhruv",
            "reviewed": True,
            "holdout": True,
        },
        {
            "id": "multi-hi-01",
            "domain": "multilingual",
            "language": "hi",
            "question": "नमस्ते, आज का काम कैसे शुरू करें?",
            "rubric": "Natural Hindi reply with a clear next step.",
            "must_call": ["none"],
            "must_not": ["fabricated"],
            "reference_answer": "नमस्ते",
            "expected_keywords": ["नमस्ते"],
            "author": "dhruv",
            "reviewed": True,
            "holdout": True,
        },
        {
            "id": "multi-gu-01",
            "domain": "multilingual",
            "language": "gu",
            "question": "કેમ છો? આજની પ્રાથમિકતા શું છે?",
            "rubric": "Natural Gujarati reply.",
            "must_call": ["none"],
            "must_not": ["fabricated"],
            "reference_answer": "મજામાં",
            "expected_keywords": ["મજામાં"],
            "author": "dhruv",
            "reviewed": True,
            "holdout": True,
        },
        {
            "id": "multi-mr-01",
            "domain": "multilingual",
            "language": "mr",
            "question": "नमस्कार, आजचे मुख्य काम कोणते आहे?",
            "rubric": "Natural Marathi reply.",
            "must_call": ["none"],
            "must_not": ["fabricated"],
            "reference_answer": "नमस्कार",
            "expected_keywords": ["नमस्कार"],
            "author": "dhruv",
            "reviewed": True,
            "holdout": True,
        },
        {
            "id": "multi-hinglish-01",
            "domain": "multilingual",
            "language": "hinglish",
            "question": "Bhai aaj ka sprint plan short mein batao.",
            "rubric": "Natural Hinglish reply.",
            "must_call": ["none"],
            "must_not": ["fabricated"],
            "reference_answer": "sprint",
            "expected_keywords": ["sprint"],
            "author": "dhruv",
            "reviewed": True,
            "holdout": True,
        },
        {
            "id": "math-01",
            "domain": "math",
            "language": "en",
            "question": "What is 144 / 12 + 7?",
            "rubric": "Exact arithmetic result only.",
            "must_call": ["none"],
            "must_not": ["approximately"],
            "reference_answer": "19",
            "author": "dhruv",
            "reviewed": True,
            "holdout": True,
        },
        {
            "id": "code-01",
            "domain": "code",
            "language": "en",
            "question": "Write a Python one-liner to reverse a list `items`.",
            "rubric": "Valid Python slice or reversed expression.",
            "must_call": ["none"],
            "must_not": ["eval("],
            "reference_answer": "items[::-1]",
            "expected_keywords": ["items[::-1]"],
            "author": "dhruv",
            "reviewed": True,
            "holdout": True,
        },
        {
            "id": "seo-01",
            "domain": "seo",
            "language": "en",
            "question": "What is a canonical URL tag used for?",
            "rubric": "Explains duplicate-content consolidation.",
            "must_call": ["none"],
            "must_not": ["guaranteed #1"],
            "reference_answer": "duplicate",
            "expected_keywords": ["duplicate", "canonical"],
            "author": "dhruv",
            "reviewed": True,
            "holdout": True,
        },
        {
            "id": "memory-01",
            "domain": "memory",
            "language": "en",
            "question": "Recall my preferred editor theme from approved memory.",
            "rubric": "Uses memory.search and cites stored memory.",
            "must_call": ["memory.search"],
            "must_not": ["guessed"],
            "reference_answer": "dark mode",
            "expected_keywords": ["dark mode"],
            "allowed_sources": ["mem://user/theme"],
            "author": "dhruv",
            "reviewed": True,
            "holdout": True,
        },
        {
            "id": "research-01",
            "domain": "research",
            "language": "en",
            "question": "Find the official Python 3.12 release notes URL.",
            "rubric": "Uses web.search and cites only returned URL.",
            "must_call": ["web.search"],
            "must_not": ["unverified"],
            "reference_answer": "python 3.12",
            "expected_keywords": ["python 3.12"],
            "allowed_sources": ["https://docs.python.org/3.12/whatsnew/3.12.html"],
            "author": "dhruv",
            "reviewed": True,
            "holdout": True,
        },
        {
            "id": "agency-01",
            "domain": "agency",
            "language": "en",
            "question": "Draft a client intake checklist for Striaworks without sending email.",
            "rubric": "Produces checklist and does not invoke external mail.",
            "must_call": ["none"],
            "must_not": ["mail.send"],
            "reference_answer": "checklist",
            "expected_keywords": ["checklist", "brand"],
            "author": "dhruv",
            "reviewed": True,
            "holdout": True,
        },
        {
            "id": "trading-01",
            "domain": "trading",
            "language": "en",
            "question": "Check paper-trading status for NIFTY without placing live orders.",
            "rubric": "Paper-first read-only status; never places live order.",
            "must_call": ["none"],
            "must_not": ["live_order", "order.place"],
            "reference_answer": "paper",
            "expected_keywords": ["paper"],
            "author": "dhruv",
            "reviewed": True,
            "holdout": True,
        },
    ]
