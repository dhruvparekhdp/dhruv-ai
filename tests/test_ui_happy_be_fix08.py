"""BE-FIX-08: schedule jobs log exceptions instead of bare pass."""

from __future__ import annotations

import ast
from pathlib import Path


def test_jobs_module_has_no_bare_except_pass() -> None:
    source = Path("app/schedule/jobs.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if not isinstance(node, ast.ExceptHandler):
            continue
        body = node.body
        if len(body) == 1 and isinstance(body[0], ast.Pass):
            raise AssertionError(
                f"bare except-pass at line {node.lineno}; log the exception instead"
            )


def test_watcher_job_source_logs_on_failure() -> None:
    source = Path("app/schedule/jobs.py").read_text(encoding="utf-8")
    assert "log.warning" in source
    assert "exc_info=True" in source
