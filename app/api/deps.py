"""Shared route dependencies."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends

from app.core.security import require_passcode

Guarded = Annotated[None, Depends(require_passcode)]
