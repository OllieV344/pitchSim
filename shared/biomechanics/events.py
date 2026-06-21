"""Simple event detection heuristics for pitching timelines."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from math import sqrt

from .kinematics import central_difference


def detect_max_knee_height_frame(lead_knee_y: Sequence[float]) -> int:
    """Return index of max lead-knee vertical position."""

    if not lead_knee_y:
        return 0
    return max(range(len(lead_knee_y)), key=lambda i: lead_knee_y[i])


def detect_front_foot_contact_frame(lead_ankle_y: Sequence[float], dt: float) -> int:
    """Estimate front-foot contact as frame with most negative vertical velocity."""

    if not lead_ankle_y:
        return 0
    vy = central_difference(lead_ankle_y, dt)
    return min(range(len(vy)), key=lambda i: vy[i])


def detect_ball_release_frame(
    wrist_positions: Iterable[tuple[float, float, float]],
    ball_positions: Iterable[tuple[float, float, float]],
    separation_threshold_m: float = 0.35,
) -> int:
    """Estimate release as first frame where wrist-ball distance exceeds threshold."""

    wrist = list(wrist_positions)
    ball = list(ball_positions)
    n = min(len(wrist), len(ball))
    if n == 0:
        return 0

    for idx in range(n):
        wx, wy, wz = wrist[idx]
        bx, by, bz = ball[idx]
        d = sqrt((bx - wx) ** 2 + (by - wy) ** 2 + (bz - wz) ** 2)
        if d >= separation_threshold_m:
            return idx
    return n - 1
