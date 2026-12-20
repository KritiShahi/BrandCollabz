"""The negotiation workflow. Each run handles one event and ends with something
for the manager: a message to approve, or a reading to confirm.

Messages are written afterwards, when the draft is streamed to the manager."""

from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from typing import Literal, TypedDict

import numpy as np
from langgraph.graph import END, START, StateGraph

from app.agents.interpreter import CONFIDENT, Reading
from app.database.tables import new_id
from app.ml.features import FEATURE_NAMES, Context, build_context
from app.ml.linucb import LinUCB
from app.schemas import (
    Campaign,
    Creator,
    Decision,
    Draft,
    Intent,
    Interpretation,
    Preference,
    PreferenceKey,
    Status,
    Strategy,
    StrategyScore,
    Terms,
)
from app.services import terms as rules

Event = Literal["start", "reply", "intent_confirmed", "brand_decided"]


@dataclass
class Deal:
    """Everything about a negotiation that is saved as its state."""

    cap: int
    turn: int = 0
    status: str = Status.NEEDS_APPROVAL
    opening_fee: int | None = None
    ask_fee: int | None = None
    first_ask: int | None = None
    terms: dict | None = None  # for the pending draft
    current_terms: dict | None = None  # last offer the creator received
    interpretation: dict | None = None
    decision: dict | None = None
    draft: dict | None = None
    objections: list[str] = field(default_factory=list)
    stated: list[str] = field(default_factory=list)
    future_interest: bool = False
    new_information: bool = False
    decisions: list[dict] = field(default_factory=list)  # strategy and context, for learning

    def to_dict(self) -> dict:
        return asdict(self)

    @property
    def current_fee(self) -> int | None:
        return self.current_terms["fee"] if self.current_terms else None


class State(TypedDict, total=False):
    event: Event
    deal: Deal
    creator: Creator
    campaign: Campaign
    policy: LinUCB
    read: Callable[[], Reading]
    preferences: list[Preference]


def _interpret(s: State) -> State:
    reading = s["read"]()
    deal = s["deal"]
    deal.turn += 1
    deal.interpretation = reading.interpretation.model_dump(mode="json")
    return {"preferences": reading.preferences}


def _remember(s: State) -> State:
    """Only stated preferences influence the strategy."""
    deal = s["deal"]
    reading = Interpretation.model_validate(deal.interpretation)
    stated = [p.key.value for p in s["preferences"] if p.evidence_type == "stated"]
    fresh = set(stated) - set(deal.stated) or set(reading.objections) - set(deal.objections)
    deal.new_information = deal.new_information or bool(fresh)
    deal.stated = list(dict.fromkeys([*deal.stated, *stated]))
    deal.objections = list(dict.fromkeys([*deal.objections, *reading.objections]))
    deal.future_interest = deal.future_interest or reading.future_interest
    return {}


def _pause(s: State) -> State:
    s["deal"].status = Status.NEEDS_INTENT
    s["deal"].draft = None
    return {}


def _record_ask(s: State) -> State:
    deal = s["deal"]
    fee = deal.interpretation["proposed_fee"]
    if fee is not None:
        deal.ask_fee = fee
        deal.first_ask = deal.first_ask or fee
    return {}


_PHRASES = {
    "objection_compensation": "pay is their main concern",
    "objection_deliverables": "they're worried about the workload",
    "objection_timeline": "timing is a concern",
    "objection_creative_control": "they raised creative control",
    "prefers_fixed_pay": "they asked for guaranteed pay",
    "prefers_performance_pay": "they like a performance bonus",
    "prefers_creative_control": "they asked to keep creative control",
    "prefers_long_term": "they want ongoing work",
    "prefers_fewer_deliverables": "they want to make less content",
    "prefers_flexible_timeline": "they want more time",
}


def explain(policy: LinUCB, strategy: Strategy, x: np.ndarray) -> str:
    """Names the creator's own signal that added most to this strategy's score."""
    parts = policy.theta(strategy) * x
    signals = [(parts[i], _PHRASES[n]) for i, n in enumerate(FEATURE_NAMES) if n in _PHRASES and parts[i] > 0]
    if signals:
        return f"Scored highest for this creator, mostly because {max(signals)[1]}."
    if policy.updates == 0:
        return "A starting point. The strategy engine hasn't learned from any deals yet."
    return "Scored highest for creators with a similar audience and rate."


def _choose(s: State) -> State:
    deal, creator, campaign, policy = s["deal"], s["creator"], s["campaign"], s["policy"]
    x = build_context(Context(
        followers=creator.followers, engagement_rate=creator.engagement_rate, usual_rate=creator.usual_rate,
        cap=deal.cap, deliverable_count=sum(d.count for d in campaign.deliverables),
        allows_incentives=campaign.allows_incentives, turn=deal.turn, ask_fee=deal.ask_fee,
        current_fee=deal.current_fee, objections=deal.objections, preferences=deal.stated,
    ))
    feasible = rules.feasible_strategies(campaign.allows_incentives)
    strategy, _ = policy.select(x, feasible)
    scores = [policy.score(x, a) for a in Strategy]
    deal.decision = Decision(
        strategy=strategy, reason=explain(policy, strategy, x), policy_version=policy.version,
        scores=[
            StrategyScore(strategy=r.strategy, expected=r.expected, uncertainty=r.uncertainty,
                          feasible=r.strategy in feasible)
            for r in scores
        ],
    ).model_dump(mode="json")
    deal.decisions = [*deal.decisions, {"strategy": strategy.value, "context": x.tolist()}]
    deal.new_information = False
    return {}


def _propose(deal: Deal, terms: Terms | None, audience: Literal["creator", "brand"] = "creator") -> None:
    deal.status = Status.NEEDS_APPROVAL
    deal.terms = terms.model_dump() if terms else None
    fee = deal.ask_fee if audience == "brand" else (terms.fee if terms else None)
    deal.draft = Draft(id=new_id(), audience=audience, fee=fee).model_dump(mode="json")


def _set_terms(s: State) -> State:
    deal, creator = s["deal"], s["creator"]
    strategy = Strategy(deal.decision["strategy"])
    if s["event"] == "start":
        _propose(deal, rules.opening_terms(strategy, creator.usual_rate, creator.min_rate, deal.cap))
    elif s["event"] != "brand_decided":
        if rules.needs_brand(deal.ask_fee, deal.cap):
            _propose(deal, None, audience="brand")
        else:
            _propose(deal, _counter(deal, strategy))
    else:  # the brand answered: meet the ask if the cap now allows it, otherwise offer the cap
        terms = _counter(deal, strategy)
        fee = min(deal.cap, deal.ask_fee if deal.ask_fee is not None else deal.cap)
        bonus = min(terms.bonus, deal.cap - fee)
        _propose(deal, terms.model_copy(update={"fee": fee, "bonus": bonus}))
    return {}


def _counter(deal: Deal, strategy: Strategy) -> Terms:
    return rules.counter_terms(
        strategy, deal.current_fee or 0, deal.ask_fee, deal.cap,
        wants_control=PreferenceKey.CREATIVE_CONTROL in deal.stated,
    )


def _answer(s: State) -> State:
    """Accept, decline and questions: no new offer, so no new terms."""
    deal = s["deal"]
    declined = deal.interpretation["intent"] == Intent.DECLINE
    _propose(deal, None if declined else Terms.model_validate(deal.current_terms))
    return {}


def _entry(s: State) -> str:
    fixed = {"start": "choose", "reply": "interpret", "brand_decided": "set_terms"}
    return fixed.get(s["event"]) or _by_intent(s)


def _by_intent(s: State) -> str:
    intent = s["deal"].interpretation["intent"]
    return "record_ask" if intent == Intent.COUNTEROFFER else "answer"


def _after_memory(s: State) -> str:
    return "pause" if s["deal"].interpretation["confidence"] < CONFIDENT else _by_intent(s)


def _after_ask(s: State) -> str:
    return "choose" if s["deal"].new_information or not s["deal"].decision else "set_terms"


def _build():
    g = StateGraph(State)
    for name, node in {
        "interpret": _interpret, "remember": _remember, "pause": _pause, "record_ask": _record_ask,
        "choose": _choose, "set_terms": _set_terms, "answer": _answer,
    }.items():
        g.add_node(name, node)
    g.add_conditional_edges(START, _entry, ["choose", "interpret", "set_terms", "record_ask", "answer"])
    g.add_edge("interpret", "remember")
    g.add_conditional_edges("remember", _after_memory, ["pause", "record_ask", "answer"])
    g.add_conditional_edges("record_ask", _after_ask, ["choose", "set_terms"])
    g.add_edge("choose", "set_terms")
    for last in ("pause", "set_terms", "answer"):
        g.add_edge(last, END)
    return g.compile()


GRAPH = _build()


def run(
    event: Event, deal: Deal, creator: Creator, campaign: Campaign, policy: LinUCB,
    read: Callable[[], Reading] | None = None,
) -> tuple[Deal, list[Preference]]:
    state: State = {"event": event, "deal": deal, "creator": creator, "campaign": campaign,
                    "policy": policy, "preferences": []}
    if read:
        state["read"] = read
    result = GRAPH.invoke(state)
    return result["deal"], result["preferences"]
