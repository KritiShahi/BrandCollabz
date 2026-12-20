"""Turns a closed deal into a reward between 0 and 1.

Weights are prototype assumptions, not validated constants.
"""

from collections.abc import Iterable
from dataclasses import dataclass

from app.schemas import PreferenceKey, Terms

CREDIT_DECAY = 0.7
DECLINE_CEILING = 0.15


@dataclass(frozen=True)
class Outcome:
    accepted: bool
    terms: Terms
    usual_rate: int
    opening_fee: int
    first_ask: int | None = None
    preferences: Iterable[str] = ()  # stated ones only
    objections: Iterable[str] = ()
    future_interest: bool = False
    deliverable_count: int = 1


def _honoured(key: str, o: Outcome) -> bool:
    match PreferenceKey(key):
        case PreferenceKey.CREATIVE_CONTROL:
            return o.terms.creative_control
        case PreferenceKey.PERFORMANCE_PAY:
            return o.terms.bonus > 0
        case PreferenceKey.FIXED_PAY:
            return o.terms.bonus == 0
        case PreferenceKey.LONG_TERM:
            return o.terms.note_future_interest
        case PreferenceKey.FEWER_DELIVERABLES:
            return o.deliverable_count <= 1
        case PreferenceKey.FLEXIBLE_TIMELINE:
            return False  # the deadline is fixed by the brand
    return False


def _share(flags: list[bool], empty: float) -> float:
    return sum(flags) / len(flags) if flags else empty


def _gap_closed(o: Outcome) -> float:
    if o.first_ask is None or o.first_ask <= o.opening_fee:
        return 0.0
    moved = o.terms.fee - o.opening_fee
    return max(0.0, min(1.0, moved / (o.first_ask - o.opening_fee)))


def compute_reward(o: Outcome) -> tuple[float, dict[str, float]]:
    if o.accepted:
        parts = {
            "acceptance": 1.0,
            "preference_fit": _share([_honoured(p, o) for p in o.preferences], empty=0.5),
            "fee_fit": min(1.0, o.terms.fee / o.usual_rate),
            "relationship": float(o.future_interest),
        }
        weights = {"acceptance": 0.40, "preference_fit": 0.25, "fee_fit": 0.20, "relationship": 0.15}
        return sum(weights[k] * v for k, v in parts.items()), parts

    resolved = {
        "compensation": o.first_ask is not None and o.terms.fee >= o.first_ask,
        "creative_control": o.terms.creative_control,
    }
    parts = {
        "gap_closed": _gap_closed(o),
        "objections_resolved": _share([resolved.get(x, False) for x in o.objections], empty=0.0),
        "future_interest": float(o.future_interest),
    }
    weights = {"gap_closed": 0.5, "objections_resolved": 0.3, "future_interest": 0.2}
    return DECLINE_CEILING * sum(weights[k] * v for k, v in parts.items()), parts


def credits(n_decisions: int, reward: float) -> list[float]:
    """Full reward for the last strategy chosen, less for each one before it."""
    return [reward * CREDIT_DECAY ** (n_decisions - 1 - i) for i in range(n_decisions)]
