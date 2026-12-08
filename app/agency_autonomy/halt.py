"""Agency halt switch — independent of the owner passcode session."""

from __future__ import annotations

_halted_brands: set[str] = set()
_global_halt = False


class AgencyHaltedError(RuntimeError):
    """Routine agency automation is stopped."""


def halt_brand(brand_id: str) -> None:
    _halted_brands.add(brand_id)


def halt_all() -> None:
    global _global_halt
    _global_halt = True


def resume_brand(brand_id: str) -> None:
    _halted_brands.discard(brand_id)


def resume_all() -> None:
    global _global_halt
    _global_halt = False
    _halted_brands.clear()


def is_halted(brand_id: str | None = None) -> bool:
    if _global_halt:
        return True
    if brand_id and brand_id in _halted_brands:
        return True
    return False


def assert_routine_allowed(brand_id: str) -> None:
    if is_halted(brand_id):
        raise AgencyHaltedError(f"agency halt is on for brand {brand_id}")