"""BE-FIX-07: workspace routes offload blocking subprocess work."""

from __future__ import annotations

import inspect

from app import main


def test_workspace_routes_that_touch_subprocess_use_to_thread() -> None:
    """git/sandbox/lifecycle helpers are sync; async routes must not call them inline."""
    handlers = [
        main.intake_project_workspace,
        main.diff_project_workspace,
        main.patch_project_workspace,
        main.check_project_workspace,
        main.repair_project_workspace,
        main.pause_project_workspace,
        main.resume_project_workspace,
        main.cancel_project_workspace,
        main.preview_project_workspace_cleanup,
        main.cleanup_project_workspace,
    ]
    missing = [
        fn.__name__
        for fn in handlers
        if "asyncio.to_thread" not in inspect.getsource(fn)
    ]
    assert missing == [], f"routes missing asyncio.to_thread: {missing}"
