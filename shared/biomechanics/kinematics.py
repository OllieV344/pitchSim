"""Kinematics helper functions."""

from __future__ import annotations

from collections.abc import Iterable


def central_difference(samples: Iterable[float], dt: float) -> list[float]:
    """Compute first derivative using central differences.

    Boundary points fall back to one-sided differences.
    """

    data = list(samples)
    if dt <= 0:
        raise ValueError("dt must be positive")
    if len(data) < 2:
        return [0.0 for _ in data]

    out = [0.0] * len(data)
    out[0] = (data[1] - data[0]) / dt
    for i in range(1, len(data) - 1):
        out[i] = (data[i + 1] - data[i - 1]) / (2.0 * dt)
    out[-1] = (data[-1] - data[-2]) / dt
    return out
