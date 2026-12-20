"""Turns a negotiation into the numbers LinUCB sees.

Change FEATURE_VERSION whenever the list changes: a saved policy only works with
the layout it was trained on. Only what a manager could know is used here, never
a creator's simulated behaviour type.
"""

import math
from collections.abc import Iterable
from dataclasses import dataclass

import numpy as np

from app.schemas import Objection, PreferenceKey

FEATURE_VERSION = "v1"


@dataclass(frozen=True)
class Context:
    followers: int
    engagement_rate: float
    usual_rate: int
    cap: int
    deliverable_count: int
    allows_incentives: bool
    turn: int = 0
    ask_fee: int | None = None
    current_fee: int | None = None
    objections: Iterable[str] = ()
    preferences: Iterable[str] = ()  # stated ones only


def _clip(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


_PREFERENCES = list(PreferenceKey)
_OBJECTIONS = [
    Objection.COMPENSATION,
    Objection.DELIVERABLES,
    Objection.TIMELINE,
    Objection.CREATIVE_CONTROL,
]
FEATURE_NAMES = [
    "bias", "reach", "engagement", "rate_vs_cap", "workload", "incentives_allowed", "turn", "ask_gap",
    *[f"objection_{o.value}" for o in _OBJECTIONS],
    *[f"prefers_{p.value}" for p in _PREFERENCES],
]
N_FEATURES = len(FEATURE_NAMES)


def build_context(c: Context) -> np.ndarray:
    objections, preferences = set(c.objections), set(c.preferences)
    gap = 0.0
    if c.ask_fee is not None and c.current_fee:
        gap = _clip((c.ask_fee - c.current_fee) / c.current_fee)
    values = [
        1.0,
        _clip((math.log10(max(c.followers, 1)) - 3) / 3),
        _clip(c.engagement_rate / 0.12),
        _clip(c.usual_rate / max(c.cap, 1) / 2),
        _clip(c.deliverable_count / 5),
        float(c.allows_incentives),
        _clip(c.turn / 5),
        gap,
        *[float(o.value in objections) for o in _OBJECTIONS],
        *[float(p.value in preferences) for p in _PREFERENCES],
    ]
    return np.array(values)
