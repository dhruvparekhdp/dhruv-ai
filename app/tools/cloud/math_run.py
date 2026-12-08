"""Local deterministic Python execution for arithmetic (D-062).

Runs in a disposable temp directory with a short CPU wall clock, capped output,
and a best-effort network block via a guarded import hook in the child process.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path
from typing import Any

from app.tools.policy import PolicyLevel
from app.tools.registry import Capability, Risk, ToolError, tool

TIMEOUT_SECONDS = 10.0
MAX_OUTPUT_BYTES = 20 * 1024

_BLOCKED_IMPORT_ROOTS = frozenset({
    "socket",
    "ssl",
    "http",
    "urllib",
    "ftplib",
    "smtplib",
    "imaplib",
    "poplib",
    "telnetlib",
    "requests",
    "httpx",
    "aiohttp",
})

_BLOCKED_NAMES = ", ".join(repr(name) for name in sorted(_BLOCKED_IMPORT_ROOTS))
_CHILD_PREAMBLE = textwrap.dedent(
    f"""
    import builtins as _builtins

    _real_import = _builtins.__import__
    _BLOCKED = {{{_BLOCKED_NAMES}}}

    def _guarded_import(name, globals=None, locals=None, fromlist=(), level=0):
        root = name.split(".", 1)[0]
        if root in _BLOCKED:
            raise ImportError(f"import of {{name!r}} is not allowed in math.run")
        return _real_import(name, globals, locals, fromlist, level)

    _builtins.__import__ = _guarded_import
    """
)


def _cap_output(data: bytes) -> str:
    if len(data) > MAX_OUTPUT_BYTES:
        text = data[:MAX_OUTPUT_BYTES].decode("utf-8", errors="replace")
        return text + "\n…(output truncated)"
    return data.decode("utf-8", errors="replace")


def _run_snippet(code: str) -> str:
    snippet = code.strip()
    if not snippet:
        raise ToolError("code is required")

    tmp = Path(tempfile.mkdtemp(prefix="jarvis-math-"))
    script = tmp / "snippet.py"
    try:
        body = _CHILD_PREAMBLE + "\n" + snippet + "\n"
        script.write_text(body, encoding="utf-8")
        env = {
            "PYTHONNOUSERSITE": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
            "PATH": "",
        }
        try:
            completed = subprocess.run(  # noqa: S603
                [sys.executable, "-I", "-S", str(script)],
                capture_output=True,
                timeout=TIMEOUT_SECONDS,
                cwd=tmp,
                env=env,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            partial = _cap_output((exc.stdout or b"") + (exc.stderr or b""))
            raise ToolError(f"math.run timed out after {int(TIMEOUT_SECONDS)}s") from exc
        except OSError as exc:
            raise ToolError(f"math.run could not start Python: {exc}") from exc

        out = _cap_output(completed.stdout + completed.stderr).strip()
        if completed.returncode != 0:
            detail = out or f"exit code {completed.returncode}"
            raise ToolError(f"math.run failed: {detail}")
        if not out:
            return "(no output)"
        return out
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


@tool(
    name="math.run",
    description=(
        "Run a short Python expression or snippet locally for exact arithmetic "
        "(money, percentages, tables). No network or filesystem outside a temp dir. "
        "Print the result; use this instead of mental math."
    ),
    parameters={
        "type": "object",
        "properties": {
            "code": {
                "type": "string",
                "description": "Python code to execute (typically ends in print(...)).",
            },
        },
        "required": ["code"],
    },
    capability=Capability.READ,
    risk=Risk.SAFE,
    policy=PolicyLevel.READ,
)
async def math_run(code: str, **_: Any) -> str:
    return _run_snippet(code)