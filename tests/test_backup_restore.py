"""Shell-out round-trip for OPS-G3 backup scripts (no network)."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_backup_restore_round_trip() -> None:
    script = ROOT / "scripts" / "test_backup_restore.sh"
    env = os.environ.copy()
    env.pop("DATABASE_URL", None)
    proc = subprocess.run(
        ["bash", str(script)],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr