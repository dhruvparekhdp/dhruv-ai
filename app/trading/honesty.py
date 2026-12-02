"""A difference is citable only when it sits outside the paper sample's range."""

from __future__ import annotations

from decimal import Decimal


def distinguishable(paper: list[str], other: str, *, draws: int = 200) -> bool:
    """Resample the paper mean. Noise that contains the other value is not a finding."""
    if len(paper) < 30:
        return False
    values = [Decimal(item) for item in paper]
    means: list[Decimal] = []
    width = len(values)
    for draw in range(draws):
        picked = [values[(draw * 17 + slot * 13) % width] for slot in range(width)]
        means.append(sum(picked, Decimal(0)) / Decimal(width))
    means.sort()
    low = means[int(draws * 0.025)]
    high = means[int(draws * 0.975) - 1]
    return not low <= Decimal(other) <= high
