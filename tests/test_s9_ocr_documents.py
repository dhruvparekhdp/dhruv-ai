"""S9 contract and unit tests for OCR/DocAI and document-to-action flows.

Covers:
- Fixture DocAI response round-trip (page, bbox, confidence)
- Low-confidence review flagging (< OCR_REVIEW_CONFIDENCE) and honest unavailable when OCR_BASE_URL is unset
- Exact Decimal salary/document reconciliation against hand-checked totals
- Placeholder-based draft generation (no raw figures sent to provider; unknown placeholders refused)
"""

from __future__ import annotations

import asyncio
import json
import threading
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import urlsplit

import pytest

from app.adapters.models import Outcome
from app.adapters.ocr import OcrField, build_ocr_adapter, render_read, review_threshold
from app.documents import draft, salary

FIXED_NOW = datetime(2026, 12, 4, 9, 0, tzinfo=UTC)
SAMPLE_PDF = b"%PDF-1.4 payslip-fixture"


class _MapSecrets:
    def __init__(self, values: dict[str, str]) -> None:
        self._values = values

    def get(self, name: str) -> str:
        return self._values.get(name, "")


class _DocAIFixtureServer:
    """Minimal local HTTP server returning scripted DocAI envelope responses."""

    def __init__(self) -> None:
        self.hits: list[dict[str, str | None]] = []
        self._responses: list[dict[str, Any]] = []
        self._httpd: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self.url = ""

    def script(self, *responses: dict[str, Any]) -> None:
        self._responses.extend(responses)

    def start(self) -> _DocAIFixtureServer:
        server = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                length = int(self.headers.get("Content-Length") or 0)
                if length:
                    self.rfile.read(length)
                self._handle()

            def do_GET(self) -> None:
                self._handle()

            def _handle(self) -> None:
                server.hits.append({"method": self.command, "path": self.path.split("?")[0]})
                step = server._responses.pop(0) if server._responses else {"status": 500, "body": {}}
                raw = json.dumps(step.get("body", {})).encode()
                raw_status = step.get("status", 200)
                status_code = int(raw_status) if isinstance(raw_status, (int, str)) else 200
                self.send_response(status_code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def log_message(self, _format: str, *_args: Any) -> None:
                return

        self._httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self._httpd.daemon_threads = True
        port = self._httpd.server_address[1]
        self.url = f"http://127.0.0.1:{port}"
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()
        return self

    def stop(self) -> None:
        if self._httpd is not None:
            self._httpd.shutdown()
            self._httpd.server_close()
        if self._thread is not None:
            self._thread.join(timeout=2)


@pytest.fixture
def docai_server(monkeypatch: pytest.MonkeyPatch) -> Any:
    server = _DocAIFixtureServer().start()
    parsed = urlsplit(server.url)
    monkeypatch.setenv("JARVIS_NET_ALLOW", f"{parsed.hostname}:{parsed.port}")
    try:
        yield server
    finally:
        server.stop()


def _envelope(data: dict[str, Any], as_of: datetime = FIXED_NOW) -> dict[str, Any]:
    return {
        "data": data,
        "data_as_of": as_of.astimezone(UTC).isoformat().replace("+00:00", "Z"),
        "stale": False,
    }


def _script_docai_roundtrip(
    server: _DocAIFixtureServer,
    fields: list[dict[str, Any]],
    *,
    document_id: str = "doc_payslip_01",
    document_type: str = "Payslip",
) -> None:
    fresh = FIXED_NOW - timedelta(seconds=5)
    server.script(
        {
            "body": _envelope(
                {
                    "outcome": "created",
                    "document_id": document_id,
                    "status": "queued",
                    "filename": "payslip_nov.pdf",
                    "error": "",
                }
            )
        },
        {
            "body": _envelope(
                {
                    "document_id": document_id,
                    "status": "extracted",
                    "filename": "payslip_nov.pdf",
                    "error": "",
                }
            )
        },
        {
            "body": _envelope(
                {
                    "document_id": document_id,
                    "document_type": document_type,
                    "status": "extracted",
                    "fields": fields,
                    "missing": [],
                },
                as_of=fresh,
            )
        },
    )


def test_docai_contract_roundtrip_preserves_page_bbox_and_confidence(
    docai_server: _DocAIFixtureServer,
) -> None:
    _script_docai_roundtrip(
        docai_server,
        [
            {
                "name": "gross_pay",
                "value": "125430.50",
                "confidence": 0.96,
                "page": 1,
                "bbox": [0.12, 0.34, 0.56, 0.38],
            },
            {
                "name": "net_pay",
                "value": "98120.25",
                "confidence": 0.89,
                "page": 2,
                "bbox": [0.15, 0.72, 0.61, 0.77],
            },
        ],
    )
    adapter = build_ocr_adapter(
        base_url=docai_server.url,
        secrets=_MapSecrets({"OCR_API_TOKEN": "tok-s9"}),
        max_polls=3,
        poll_interval=0,
        now=lambda: FIXED_NOW,
        review_below=Decimal("0.80"),
    )

    read = asyncio.run(adapter.extract("payslip_nov.pdf", SAMPLE_PDF, "application/pdf"))

    assert read.outcome is Outcome.OK
    assert read.document_id == "doc_payslip_01"
    assert read.document_type == "Payslip"
    assert read.fields == (
        OcrField(
            name="gross_pay",
            value="125430.50",
            confidence=Decimal("0.96"),
            page=1,
            bbox=(Decimal("0.12"), Decimal("0.34"), Decimal("0.56"), Decimal("0.38")),
            needs_review=False,
        ),
        OcrField(
            name="net_pay",
            value="98120.25",
            confidence=Decimal("0.89"),
            page=2,
            bbox=(Decimal("0.15"), Decimal("0.72"), Decimal("0.61"), Decimal("0.77")),
            needs_review=False,
        ),
    )

    rendered = render_read(read)
    assert "page: 1" in rendered
    assert "bbox: 0.12,0.34,0.56,0.38" in rendered
    assert "confidence: 0.96" in rendered
    assert "page: 2" in rendered
    assert "bbox: 0.15,0.72,0.61,0.77" in rendered
    assert "confidence: 0.89" in rendered


def test_low_confidence_fields_flagged_using_env_threshold(
    docai_server: _DocAIFixtureServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("OCR_REVIEW_CONFIDENCE", "0.85")
    assert review_threshold() == Decimal("0.85")

    _script_docai_roundtrip(
        docai_server,
        [
            {
                "name": "gross_pay",
                "value": "100000.00",
                "confidence": 0.85,
                "page": 1,
                "bbox": [0.1, 0.2, 0.3, 0.4],
            },
            {
                "name": "deductions",
                "value": "14500.00",
                "confidence": 0.84,
                "page": 1,
                "bbox": [0.1, 0.5, 0.3, 0.55],
            },
        ],
    )
    adapter = build_ocr_adapter(
        base_url=docai_server.url,
        secrets=_MapSecrets({"OCR_API_TOKEN": "tok-s9"}),
        max_polls=3,
        poll_interval=0,
        now=lambda: FIXED_NOW,
    )

    read = asyncio.run(adapter.extract("payslip.pdf", SAMPLE_PDF, "application/pdf"))

    assert read.outcome is Outcome.OK
    assert read.review_below == Decimal("0.85")
    assert [f.needs_review for f in read.fields] == [False, True]

    rendered = render_read(read)
    assert rendered.count("review: low confidence") == 1
    assert "not confirmed" in rendered


def test_unconfigured_ocr_base_url_reports_unavailable_honestly(
    docai_server: _DocAIFixtureServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("OCR_BASE_URL", raising=False)
    adapter = build_ocr_adapter()

    read = asyncio.run(adapter.extract("payslip.pdf", SAMPLE_PDF, "application/pdf"))

    assert adapter.client is None
    assert read.outcome is Outcome.UNAVAILABLE
    assert read.reason == "not_configured"
    assert "OCR_BASE_URL" in read.detail
    assert read.fields == ()
    assert docai_server.hits == []
    assert render_read(read).startswith("UNAVAILABLE")


def test_salary_reconciliation_exact_decimal_totals() -> None:
    # Values chosen so binary float arithmetic would drift (e.g. .10 + .20).
    slips = [
        {"month": "2026-09", "gross": "100000.10", "deductions": "15000.05", "net": "85000.05"},
        {"month": "2026-10", "gross": "100000.20", "deductions": "15000.10", "net": "85000.10"},
        {"month": "2026-11", "gross": "105000.30", "deductions": "16000.15", "net": "89000.15"},
    ]

    result = salary.compute(slips)

    assert result["gross_total"] == "305000.60"
    assert result["net_total"] == "259000.30"
    # 259000.30 / 3 = 86333.4333... -> 86333.43
    assert result["net_average"] == "86333.43"
    assert result["deltas"] == [
        {"from": "2026-09", "to": "2026-10", "net": "0.05"},
        {"from": "2026-10", "to": "2026-11", "net": "4000.05"},
    ]


def test_salary_rejects_mismatched_or_invalid_slips() -> None:
    with pytest.raises(salary.SalaryError, match="no slips"):
        salary.compute([])

    with pytest.raises(salary.SalaryError, match="does not add up"):
        salary.compute(
            [{"month": "2026-11", "gross": "100000.00", "deductions": "10000.00", "net": "89999.99"}]
        )

    with pytest.raises(salary.SalaryError, match="not a decimal"):
        salary.compute(
            [{"month": "2026-11", "gross": "NaN", "deductions": "0", "net": "0"}]
        )


def test_draft_uses_placeholders_without_leaking_raw_figures_and_refuses_unknown() -> None:
    values = {
        "employee_name": "Dhruv",
        "month": "2026-11",
        "gross_total": "305000.60",
        "net_total": "259000.30",
    }

    prompt = draft.provider_request(
        request="Write a short salary summary email to HR.",
        placeholders=list(values.keys()),
    )

    # Provider sees only placeholder names, never raw salary figures or employee name.
    for placeholder in values:
        assert placeholder in prompt
    for secret_value in values.values():
        assert secret_value not in prompt

    template = (
        "Hi HR, for {employee_name} ({month}): gross {gross_total}, net {net_total}."
    )
    filled = draft.fill(template, values)
    assert filled == "Hi HR, for Dhruv (2026-11): gross 305000.60, net 259000.30."

    with pytest.raises(draft.DraftError, match="unknown placeholder bonus_total"):
        draft.fill("Total with bonus: {bonus_total}", values)
