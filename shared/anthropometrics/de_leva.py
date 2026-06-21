"""de Leva (1996) inspired anthropometric helper tables.

Values are represented as fractions of total height or total body mass.
"""

from __future__ import annotations

from typing import Literal

Sex = Literal["male", "female"]

_HEIGHT_FRACTIONS: dict[Sex, dict[str, float]] = {
    "male": {
        "head": 0.130,
        "trunk": 0.286,
        "upper_arm": 0.172,
        "forearm": 0.157,
        "hand": 0.106,
        "thigh": 0.245,
        "shank": 0.247,
        "foot": 0.145,
    },
    "female": {
        "head": 0.127,
        "trunk": 0.285,
        "upper_arm": 0.175,
        "forearm": 0.151,
        "hand": 0.102,
        "thigh": 0.240,
        "shank": 0.245,
        "foot": 0.135,
    },
}

_MASS_FRACTIONS: dict[Sex, dict[str, float]] = {
    "male": {
        "head": 0.0694,
        "trunk": 0.4346,
        "upper_arm": 0.0271,
        "forearm": 0.0162,
        "hand": 0.0061,
        "thigh": 0.1417,
        "shank": 0.0433,
        "foot": 0.0137,
    },
    "female": {
        "head": 0.0668,
        "trunk": 0.4257,
        "upper_arm": 0.0255,
        "forearm": 0.0138,
        "hand": 0.0056,
        "thigh": 0.1478,
        "shank": 0.0481,
        "foot": 0.0129,
    },
}


def estimate_segment_lengths(height_cm: float, sex: Sex = "male") -> dict[str, float]:
    """Estimate segment lengths (cm) from total body height (cm)."""

    if height_cm <= 0:
        raise ValueError("height_cm must be positive")
    fractions = _HEIGHT_FRACTIONS[sex]
    return {segment: round(height_cm * fraction, 3) for segment, fraction in fractions.items()}


def estimate_segment_masses(body_mass_kg: float, sex: Sex = "male") -> dict[str, float]:
    """Estimate segment masses (kg) from total body mass (kg)."""

    if body_mass_kg <= 0:
        raise ValueError("body_mass_kg must be positive")
    fractions = _MASS_FRACTIONS[sex]
    return {segment: round(body_mass_kg * fraction, 4) for segment, fraction in fractions.items()}
