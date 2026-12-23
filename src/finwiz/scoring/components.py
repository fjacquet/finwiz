"""Score only what was observed (ADR-014), for every asset class.

A missing measurement is None, never a neutral stand-in: a stand-in cannot be
told apart from a measurement once it is a number.
"""

from __future__ import annotations

import math
from typing import Any


def observed(data: dict[str, Any], key: str) -> float | None:
    """Return the finite number stored under ``key``, else None."""
    try:
        value = float(data[key])
    except (KeyError, TypeError, ValueError, OverflowError):
        return None
    return value if math.isfinite(value) else None


def weighted_mean(components: list[tuple[str, float, float | None]]) -> tuple[float | None, list[str]]:
    """Average ``(name, weight, score)`` over the scores that exist.

    Returns the mean, or None when no score exists, and the names left out.
    """
    excluded = [name for name, _, score in components if score is None]
    present = [(weight, score) for _, weight, score in components if score is not None]
    total = sum(weight for weight, _ in present)
    return (sum(weight * score for weight, score in present) / total if total else None), excluded
