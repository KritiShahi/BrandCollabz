"""Decides what may be offered, and checks every message against it.

No LLM is involved. A fee can never pass the brand's cap or the creator's ask.
"""

import re
from dataclasses import dataclass
from datetime import date

from app.schemas import Deliverable, Strategy, Terms, ValidationCheck

STEP = 10
BONUS_SHARE = 0.1


@dataclass(frozen=True)
class StrategyRule:
    open_at: float  # first offer, as a share of the creator's usual rate
    concede: float  # share of the gap to the creator's ask closed on a counter


RULES: dict[Strategy, StrategyRule] = {
    Strategy.COMPENSATION_FOCUSED: StrategyRule(open_at=0.95, concede=1.0),
    Strategy.CREATIVE_FREEDOM: StrategyRule(open_at=0.78, concede=0.75),
    Strategy.LONG_TERM_PARTNERSHIP: StrategyRule(open_at=0.82, concede=0.75),
    Strategy.HYBRID_COMPENSATION: StrategyRule(open_at=0.75, concede=0.65),
}


def feasible_strategies(allows_incentives: bool) -> list[Strategy]:
    return [s for s in Strategy if allows_incentives or s is not Strategy.HYBRID_COMPENSATION]


def _round(value: float) -> int:
    return int(round(value / STEP) * STEP)


def _perks(strategy: Strategy, fee: int, cap: int, wants_control: bool) -> Terms:
    bonus = 0
    if strategy is Strategy.HYBRID_COMPENSATION:
        bonus = max(0, min(_round(fee * BONUS_SHARE), cap - fee))
    return Terms(
        fee=fee,
        bonus=bonus,
        creative_control=wants_control or strategy is Strategy.CREATIVE_FREEDOM,
        note_future_interest=strategy is Strategy.LONG_TERM_PARTNERSHIP,
    )


def opening_terms(strategy: Strategy, usual_rate: int, min_rate: int, cap: int) -> Terms:
    """The first offer. It starts at or above the creator's minimum rate when the cap allows."""
    fee = min(cap, max(STEP, min_rate, _round(usual_rate * RULES[strategy].open_at)))
    return _perks(strategy, fee, cap, wants_control=False)


def needs_brand(ask_fee: int | None, cap: int) -> bool:
    return ask_fee is not None and ask_fee > cap


def counter_terms(
    strategy: Strategy, current_fee: int, ask_fee: int | None, cap: int, wants_control: bool
) -> Terms:
    """The next offer. An offer already made is never lowered."""
    ask = current_fee if ask_fee is None else ask_fee
    fee = current_fee
    if ask > current_fee:
        fee = _round(current_fee + (ask - current_fee) * RULES[strategy].concede)
        fee = max(current_fee, min(fee, ask, cap))
    return _perks(strategy, fee, cap, wants_control)


# "$1,200", "$1.2k", "1200 USD", "900 dollars"
_MONEY = re.compile(
    r"\$\s?(\d[\d,]*(?:\.\d+)?)\s?(k\b)?|\b(\d[\d,]*(?:\.\d+)?)\s?(k)?\s?(?:usd|dollars?|bucks)\b",
    re.IGNORECASE,
)
_PROMISE = re.compile(
    r"\b(?:we|i)(?:'ll| will| can)?\s+(?:guarantee|promise|commit to)\b"
    r"|\bguaranteed (?:future|ongoing|long[- ]term)\b",
    re.IGNORECASE,
)


def money_in(text: str) -> list[int]:
    found = []
    for a, a_k, b, b_k in _MONEY.findall(text):
        value = float((a or b).replace(",", ""))
        found.append(round(value * (1000 if a_k or b_k else 1)))
    return found


def dollars(value: int) -> str:
    return f"${value:,}"


def describe(deliverables: list[Deliverable]) -> str:
    many = lambda name: f"{name[:-1]}ies" if name.endswith("story") else f"{name}s"  # noqa: E731
    return ", ".join(f"{d.count} {d.format if d.count == 1 else many(d.format)}" for d in deliverables)


_NUMBERS = {w: i for i, w in enumerate("one two three four five six seven eight nine ten".split(), 1)}
_KINDS = {"reel": "reel", "stor": "story", "tiktok": "tiktok", "youtube": "youtube"}
_WORK = re.compile(
    rf"\b(\d{{1,2}}|{'|'.join(_NUMBERS)})\s+(?:[a-z-]+\s+)?(reel|stor(?=y|ies)|tiktok|youtube)", re.IGNORECASE
)
_MONTHS = "january february march april may june july august september october november december".split()
_DATE = re.compile(rf"\b({'|'.join(_MONTHS)})\s+(\d{{1,2}})\b", re.IGNORECASE)


def _wrong_details(text: str, deliverables: list[Deliverable], deadline: str | None) -> list[str]:
    """Amounts of content and dates in the text that differ from the brand's offer."""
    allowed = {(kind, d.count) for d in deliverables for stem, kind in _KINDS.items() if stem in d.format.lower()}
    wrong = []
    for m in _WORK.finditer(text):
        count = _NUMBERS.get(m[1].lower()) or int(m[1])
        if deliverables and (_KINDS[m[2].lower()], count) not in allowed:
            wrong.append(m[0])
    if deadline:
        due = date.fromisoformat(deadline)
        wrong += [m[0] for m in _DATE.finditer(text) if (_MONTHS.index(m[1].lower()) + 1, int(m[2])) != (due.month, due.day)]
    return wrong


def check_message(
    text: str, *, audience: str, cap: int, terms: Terms | None, ask_fee: int | None,
    deliverables: list[Deliverable] | None = None, deadline: str | None = None,
) -> list[ValidationCheck]:
    """Checks a draft, or a manager's edit of one, against the approved terms."""
    if audience == "brand":
        allowed = {cap} | ({ask_fee} if ask_fee is not None else set())
        within, detail = True, "No new fee is offered to the creator"
    elif terms is None:
        allowed, within, detail = set(), True, "No fee in this message"
    else:
        allowed = {terms.fee} | ({terms.bonus} if terms.bonus else set())
        total = terms.fee + terms.bonus
        within, detail = total <= cap, f"{dollars(total)} of {dollars(cap)}"

    wrong = [v for v in money_in(text) if v not in allowed]
    details = _wrong_details(text, deliverables or [], deadline)
    promise = _PROMISE.search(text)
    return [
        ValidationCheck(label="Within the brand's cap", passed=within, detail=detail),
        ValidationCheck(
            label="Figures match approved terms",
            passed=not wrong,
            detail=f"{', '.join(map(dollars, wrong))} isn't in the approved terms"
            if wrong
            else "Every amount matches",
        ),
        ValidationCheck(
            label="Content and dates match the offer",
            passed=not details,
            detail=f'"{details[0]}" isn\'t in the brand\'s offer' if details else "Nothing differs from the offer",
        ),
        ValidationCheck(
            label="No promises beyond this offer",
            passed=promise is None,
            detail=f'Remove "{promise.group(0)}"' if promise else "Nothing is promised",
        ),
    ]
