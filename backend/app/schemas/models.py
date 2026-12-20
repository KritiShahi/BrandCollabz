"""Request and response shapes. They mirror frontend/src/types/index.ts."""

from datetime import date
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field


class Intent(StrEnum):
    ACCEPT = "ACCEPT"
    DECLINE = "DECLINE"
    COUNTEROFFER = "COUNTEROFFER"
    CLARIFICATION = "CLARIFICATION"


class Strategy(StrEnum):
    COMPENSATION_FOCUSED = "COMPENSATION_FOCUSED"
    CREATIVE_FREEDOM = "CREATIVE_FREEDOM"
    LONG_TERM_PARTNERSHIP = "LONG_TERM_PARTNERSHIP"
    HYBRID_COMPENSATION = "HYBRID_COMPENSATION"


class Status(StrEnum):
    NEEDS_APPROVAL = "needs_approval"
    NEEDS_INTENT = "needs_intent"
    WAITING_CREATOR = "waiting_creator"
    WAITING_BRAND = "waiting_brand"
    AGREED = "agreed"
    DECLINED = "declined"


class PreferenceKey(StrEnum):
    FIXED_PAY = "fixed_pay"
    PERFORMANCE_PAY = "performance_pay"
    CREATIVE_CONTROL = "creative_control"
    LONG_TERM = "long_term"
    FEWER_DELIVERABLES = "fewer_deliverables"
    FLEXIBLE_TIMELINE = "flexible_timeline"


class Objection(StrEnum):
    COMPENSATION = "compensation"
    DELIVERABLES = "deliverables"
    TIMELINE = "timeline"
    CREATIVE_CONTROL = "creative_control"
    USAGE_RIGHTS = "usage_rights"
    BRAND_FIT = "brand_fit"


Objective = Literal["awareness", "sales", "content"]


class Deliverable(BaseModel):
    format: str = Field(min_length=1, max_length=60)
    count: int = Field(ge=1, le=20)


class Creator(BaseModel):
    id: str
    name: str
    bio: str
    niche: str
    followers: int
    engagement_rate: float
    audience: str
    formats: list[str]
    min_rate: int
    usual_rate: int
    refused_categories: list[str]
    available_from: str
    # None means unknown: matching scores it as neutral and says so.
    average_views: int | None = None
    average_likes: int | None = None
    average_comments: int | None = None
    response_hours: int | None = None
    monthly_capacity: int | None = None
    current_bookings: int | None = None
    preferred_industries: list[str] = []
    audience_interests: list[str] = []
    audience_countries: dict[str, float] = {}


class OfferDetails(BaseModel):
    """Details read from a brand's message. Anything the message omits stays blank."""

    brand: str = ""
    title: str = ""
    category: str = "Lifestyle"
    objective: Objective = "awareness"
    budget: int = 0
    deliverables: list[Deliverable] = []
    deadline: str = ""
    audience: str = ""
    allows_incentives: bool = False


class CampaignInput(BaseModel):
    brand: str = Field(min_length=1, max_length=120)
    title: str = Field(min_length=1, max_length=160)
    category: str = Field(min_length=1, max_length=60)
    objective: Objective
    budget: int = Field(gt=0, le=1_000_000)
    deliverables: list[Deliverable] = Field(min_length=1, max_length=8)
    deadline: date
    audience: str = Field(default="", max_length=200)
    allows_incentives: bool = False


class Campaign(BaseModel):
    id: str
    brand: str
    title: str
    category: str
    objective: Objective
    budget: int
    deliverables: list[Deliverable]
    deadline: str
    audience: str
    allows_incentives: bool
    created_at: str


class MatchComponent(BaseModel):
    key: str
    label: str
    weight: int
    points: int
    note: str
    missing: bool


class Match(BaseModel):
    creator: Creator
    score: int
    reason: str
    components: list[MatchComponent]


class ExcludedCreator(BaseModel):
    creator: Creator
    reason: str


class MatchResult(BaseModel):
    campaign: Campaign
    matches: list[Match]
    excluded: list[ExcludedCreator]


class Preference(BaseModel):
    key: PreferenceKey
    label: str
    evidence_type: Literal["stated", "inferred"]
    supporting_quote: str | None
    confidence: float
    scope: Literal["campaign", "general"]


class Interpretation(BaseModel):
    intent: Intent
    confidence: float
    proposed_fee: int | None = None
    deliverables: list[Deliverable] = []
    objections: list[str] = []
    questions: list[str] = []
    future_interest: bool = False


class StrategyScore(BaseModel):
    strategy: Strategy
    expected: float
    uncertainty: float
    feasible: bool


class Decision(BaseModel):
    strategy: Strategy
    reason: str
    scores: list[StrategyScore]
    policy_version: str


class ValidationCheck(BaseModel):
    label: str
    passed: bool
    detail: str


class Terms(BaseModel):
    """What code allows the next message to offer."""

    fee: int
    bonus: int = 0
    creative_control: bool = False
    note_future_interest: bool = False


class Draft(BaseModel):
    id: str
    audience: Literal["creator", "brand"]
    text: str = ""
    state: Literal["needed", "ready"] = "needed"
    fee: int | None = None
    checks: list[ValidationCheck] = []


class Message(BaseModel):
    id: str
    sender: Literal["manager", "creator", "brand"]
    text: str
    intent: Intent | None
    created_at: str


class Negotiation(BaseModel):
    id: str
    creator: Creator
    campaign: Campaign
    status: Status
    turn: int
    cap: int
    opening_fee: int | None
    current_fee: int | None
    ask_fee: int | None
    messages: list[Message]
    preferences: list[Preference]
    interpretation: Interpretation | None
    decision: Decision | None
    draft: Draft | None
    updated_at: str


class ParseRequest(BaseModel):
    text: str = Field(min_length=20, max_length=6000)


class MatchRequest(BaseModel):
    campaign_id: str


class StartRequest(BaseModel):
    campaign_id: str
    creator_id: str


class ReplyRequest(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    request_id: str = Field(min_length=8, max_length=80)


class IntentRequest(BaseModel):
    intent: Intent


class BrandDecisionRequest(BaseModel):
    approved_cap: int | None = Field(default=None, gt=0, le=1_000_000)


class ApproveRequest(BaseModel):
    draft_id: str
    text: str = Field(min_length=1, max_length=6000)


class RejectRequest(BaseModel):
    draft_id: str
