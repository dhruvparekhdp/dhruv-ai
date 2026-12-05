"""BE-FIX-01: PC node agent path jail, shell allowlist, and non-blocking dispatch."""

from __future__ import annotations

import argparse
import asyncio
import inspect
import shlex
import types
from pathlib import Path
from typing import Any

import pytest


def _load_agent() -> types.ModuleType:
    import importlib.util
    import sys

    spec = importlib.util.spec_from_file_location(
        "jarvis_node_agent_be_fix01", "nodes/pc/agent.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["jarvis_node_agent_be_fix01"] = module
    spec.loader.exec_module(module)
    return module


def test_shell_exec_does_not_use_shell_true(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module = _load_agent()
    tools = module.NodeTools([tmp_path], ["echo"])
    captured: dict[str, Any] = {}

    def fake_run(argv: list[str], **kwargs: Any) -> Any:
        captured["argv"] = argv
        captured["kwargs"] = kwargs

        class Done:
            returncode = 0
            stdout = "ok"
            stderr = ""

        return Done()

    monkeypatch.setattr(module.subprocess, "run", fake_run)
    result = tools.shell_exec("echo hi")
    assert "exit_code: 0" in result
    assert captured["argv"] == shlex.split("echo hi")
    assert captured["kwargs"].get("shell") is False


def test_relative_path_is_anchored_to_first_root(tmp_path: Path) -> None:
    module = _load_agent()
    tools = module.NodeTools([tmp_path], ["echo"])
    (tmp_path / "note.txt").write_text("hello", encoding="utf-8")
    assert tools.fs_read("note.txt") == "hello"


def test_empty_allowlist_is_refused_at_startup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module = _load_agent()

    def fake_parse_args(self: argparse.ArgumentParser) -> argparse.Namespace:
        return argparse.Namespace(
            server="ws://localhost:8000",
            enrol=None,
            name="test-node",
            root=[str(tmp_path)],
            allow=[],
            verbose=False,
        )

    monkeypatch.setattr(argparse.ArgumentParser, "parse_args", fake_parse_args)
    with pytest.raises(SystemExit, match="allow"):
        module.main()


def test_session_runs_tools_via_to_thread() -> None:
    module = _load_agent()
    source = inspect.getsource(module.session)
    compact = "".join(source.split())
    assert "awaitasyncio.to_thread(tools.run,tool,arguments)" in compact


def test_shell_injection_metacharacters_do_not_spawn_extra_commands(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With shell=False, `;` must stay literal args — never invoke a second binary."""
    module = _load_agent()
    tools = module.NodeTools([tmp_path], ["echo"])
    seen: list[list[str]] = []

    def fake_run(argv: list[str], **kwargs: Any) -> Any:
        seen.append(list(argv))

        class Done:
            returncode = 0
            stdout = ""
            stderr = ""

        return Done()

    monkeypatch.setattr(module.subprocess, "run", fake_run)
    tools.shell_exec("echo hi; rm -rf /")
    assert seen == [shlex.split("echo hi; rm -rf /")]
    assert seen[0][0] == "echo"
    assert any(";" in part for part in seen[0])


@pytest.mark.asyncio
async def test_to_thread_dispatch_returns_tool_output(tmp_path: Path) -> None:
    module = _load_agent()
    tools = module.NodeTools([tmp_path], ["echo"])
    output = await asyncio.to_thread(tools.run, "system.stats", {})
    assert "cores" in output
