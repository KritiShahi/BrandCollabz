"""Simulated creators for training and testing the bandit.

Assumptions, not market data: a creator accepts when the fee (relative to their
usual rate) plus the perks they care about clears a personal threshold. Offers
come from the same terms.py the app uses, so the cap is enforced identically.
"""

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from app.ml.features import Context, build_context
from app.ml.linucb import LinUCB
from app.ml.reward import Outcome, compute_reward, credits
from app.schemas import Strategy, Terms
from app.services import terms as rules

MAX_TURNS = 5


@dataclass(frozen=True)
class Behaviour:
    """How much each perk is worth to this type, as a share of their usual rate."""

    control: float = 0.0
    bonus: float = 0.0
    long_term: float = 0.0
    threshold: float = 0.95
    patience: int = 3
    asks_for: float = 1.05  # their counteroffer, as a share of usual rate
    objection: str = "compensation"
    states: str | None = None
    questions: float = 0.1


BEHAVIOURS: dict[str, Behaviour] = {
    "rate_focused": Behaviour(bonus=-0.1, threshold=0.97, asks_for=1.1, states="fixed_pay"),
    "creative_control": Behaviour(control=0.25, threshold=1.0, objection="creative_control", states="creative_control"),
    "long_term_partner": Behaviour(long_term=0.25, threshold=1.0, asks_for=1.0, states="long_term"),
    "performance_open": Behaviour(bonus=0.25, threshold=0.97, states="performance_pay"),
    "new_and_eager": Behaviour(control=0.05, bonus=0.05, long_term=0.1, threshold=0.8, patience=4),
    "schedule_sensitive": Behaviour(control=0.05, threshold=0.95, patience=2, objection="timeline", states="flexible_timeline"),
    # Held out: never used for training or tuning.
    "premium_protective": Behaviour(control=0.2, bonus=-0.15, threshold=1.1, patience=2, asks_for=1.25, objection="creative_control", states="creative_control"),
    "minimal_deliverables": Behaviour(control=0.05, threshold=1.0, asks_for=1.15, objection="deliverables", states="fewer_deliverables"),
    "cautious_questioner": Behaviour(long_term=0.12, bonus=-0.05, threshold=0.95, patience=4, states="fixed_pay", questions=0.5),
}
TRAINING = ("rate_focused", "creative_control", "long_term_partner", "performance_open", "new_and_eager", "schedule_sensitive")
HELD_OUT = ("premium_protective", "minimal_deliverables", "cautious_questioner")


@dataclass(frozen=True)
class Scenario:
    behaviour: str
    followers: int
    engagement_rate: float
    usual_rate: int
    min_rate: int
    cap: int
    deliverable_count: int
    allows_incentives: bool
    seed: int


def make_scenarios(types: tuple[str, ...], n: int, seed: int) -> list[Scenario]:
    """Random deals whose ranges cover the profiles and offers in data/: 6,000 to 1.6 million
    followers, and a usual rate between a tenth and one and a half times the brand's cap."""
    rng = np.random.default_rng(seed)
    out = []
    for i in range(n):
        followers = int(10 ** rng.uniform(3.8, 6.2))
        usual = max(150, int(round(followers * np.exp(rng.uniform(*np.log([0.007, 0.025]))) / 10) * 10))
        cap = int(round(usual / np.exp(rng.uniform(*np.log([0.1, 1.5]))) / 10) * 10)
        out.append(Scenario(
            behaviour=types[i % len(types)],
            followers=followers,
            engagement_rate=float(rng.uniform(0.019, 0.11)),
            usual_rate=usual,
            # Matching removes creators whose minimum is above the cap, so none appear here.
            min_rate=min(cap, int(usual * rng.uniform(0.56, 0.78))),
            cap=cap,
            deliverable_count=int(rng.integers(1, 5)),
            allows_incentives=bool(rng.random() < 0.7),
            seed=int(rng.integers(2**31)),
        ))
    return out


Choose = Callable[[np.ndarray, list[Strategy], np.random.Generator], Strategy]


@dataclass(frozen=True)
class Episode:
    reward: float
    accepted: bool
    turns: int
    fee: int
    within_cap: bool
    sent_to_brand: bool
    decisions: list[tuple[np.ndarray, Strategy]]


def _utility(b: Behaviour, t: Terms, usual: int) -> float:
    return (
        t.fee / usual
        + b.control * t.creative_control
        + b.bonus * (t.bonus > 0)
        + b.long_term * t.note_future_interest
    )


def run_episode(s: Scenario, choose: Choose) -> Episode:
    """One negotiation. The creator's luck depends on the scenario, not the policy."""
    b = BEHAVIOURS[s.behaviour]
    luck = np.random.default_rng(s.seed)
    threshold = b.threshold + luck.normal(0, 0.05)
    noise = luck.normal(0, 0.04, size=MAX_TURNS + 1)
    states_at = 1 if luck.random() < 0.75 else 2
    asks_question = luck.random(MAX_TURNS + 1) < b.questions
    choice_rng = np.random.default_rng(s.seed + 1)

    feasible = rules.feasible_strategies(s.allows_incentives)
    objections: set[str] = set()
    preferences: set[str] = set()
    ask: int | None = None
    current: int | None = None
    sent_to_brand = False
    decisions: list[tuple[np.ndarray, Strategy]] = []

    def decide(turn: int) -> Strategy:
        x = build_context(Context(
            s.followers, s.engagement_rate, s.usual_rate, s.cap, s.deliverable_count,
            s.allows_incentives, turn, ask, current, objections, preferences,
        ))
        strategy = choose(x, feasible, choice_rng)
        decisions.append((x, strategy))
        return strategy

    strategy = decide(0)
    offer = rules.opening_terms(strategy, s.usual_rate, s.min_rate, s.cap)
    opening, first_ask = offer.fee, None
    within_cap = offer.fee + offer.bonus <= s.cap
    accepted, turn = False, 0

    for turn in range(1, MAX_TURNS + 1):
        current = offer.fee
        if asks_question[turn] and turn == 1:
            continue  # a question: answered without a new decision
        utility = _utility(b, offer, s.usual_rate) + noise[turn]
        if utility >= threshold:
            accepted = True
            break
        if turn >= b.patience or utility < threshold - 0.45:
            break
        new_information = False
        for kind, seen in ((b.objection, objections), ("compensation", objections)):
            if kind not in seen:
                seen.add(kind)
                new_information = True
        if b.states and turn >= states_at and b.states not in preferences:
            preferences.add(b.states)
            new_information = True
        ask = max(current, int(round(s.usual_rate * b.asks_for / 10) * 10))
        first_ask = first_ask or ask
        if rules.needs_brand(ask, s.cap):
            sent_to_brand = True  # assumed refused, so the cap stands
        if new_information:
            strategy = decide(turn)
        offer = rules.counter_terms(strategy, current, ask, s.cap, "creative_control" in preferences)
        within_cap &= offer.fee + offer.bonus <= s.cap

    reward, _ = compute_reward(Outcome(
        accepted=accepted, terms=offer, usual_rate=s.usual_rate, opening_fee=opening,
        first_ask=first_ask, preferences=preferences, objections=objections,
        future_interest=accepted and b.long_term > 0 and offer.note_future_interest,
        deliverable_count=s.deliverable_count,
    ))
    return Episode(reward, accepted, turn, offer.fee, within_cap, sent_to_brand, decisions)


def train(policy: LinUCB, scenarios: list[Scenario]) -> list[float]:
    """Learns from each scenario in turn. Refuses held-out creator types."""
    leaked = {s.behaviour for s in scenarios} & set(HELD_OUT)
    if leaked:
        raise ValueError(f"Held-out creator types cannot be used for training: {sorted(leaked)}")
    rewards = []
    for s in scenarios:
        episode = run_episode(s, lambda x, feasible, rng: policy.select(x, feasible, rng)[0])
        for (x, action), r in zip(
            episode.decisions, credits(len(episode.decisions), episode.reward), strict=True
        ):
            policy.update(x, action, r)
        rewards.append(episode.reward)
    return rewards
