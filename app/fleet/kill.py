"""A fleet kill stops new node work. It does not pretend a machine is off."""

from __future__ import annotations


class FleetHaltedError(RuntimeError):
    """The owner halted the fleet. New node dispatch is refused."""


_halted = False


def halt() -> None:
    global _halted
    _halted = True


def resume() -> None:
    global _halted
    _halted = False


def assert_dispatch_allowed() -> None:
    if _halted:
        raise FleetHaltedError("the fleet kill switch is on")
