"""Cloud-side tools.

Importing this package registers every tool with the global registry. Agent
definitions are validated against that registry at startup, so this import must
happen before `agent_registry.load()`.
"""

from app.tools.cloud import (
    devices,
    escalation,
    http_check,
    knowledge,
    math_run,
    memory,
    ocr,
    project,
    tasks,
    trading,
    web,
)

__all__ = [
    "devices",
    "escalation",
    "http_check",
    "knowledge",
    "math_run",
    "memory",
    "ocr",
    "project",
    "tasks",
    "trading",
    "web",
]
