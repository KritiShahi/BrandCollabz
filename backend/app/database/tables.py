"""Tables. Key fields are columns; flexible extracted content is JSON."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import JSON, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def now() -> str:
    return datetime.now(UTC).isoformat()


def new_id() -> str:
    return uuid.uuid4().hex[:12]


class Base(DeclarativeBase):
    pass


class CreatorRow(Base):
    __tablename__ = "creators"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    profile: Mapped[dict] = mapped_column(JSON)
    source: Mapped[str] = mapped_column(String(40), default="synthetic")


class CampaignRow(Base):
    __tablename__ = "campaigns"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=new_id)
    session_id: Mapped[str] = mapped_column(String(80), index=True)
    details: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[str] = mapped_column(String(40), default=now)


class MatchRow(Base):
    __tablename__ = "matches"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=new_id)
    campaign_id: Mapped[str] = mapped_column(ForeignKey("campaigns.id"), index=True)
    creator_id: Mapped[str] = mapped_column(String(40))
    score: Mapped[int] = mapped_column(Integer)
    components: Mapped[list] = mapped_column(JSON)
    created_at: Mapped[str] = mapped_column(String(40), default=now)


class NegotiationRow(Base):
    __tablename__ = "negotiations"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=new_id)
    session_id: Mapped[str] = mapped_column(String(80), index=True)
    creator_id: Mapped[str] = mapped_column(ForeignKey("creators.id"))
    campaign_id: Mapped[str] = mapped_column(ForeignKey("campaigns.id"))
    status: Mapped[str] = mapped_column(String(30), index=True)
    state: Mapped[dict] = mapped_column(JSON)
    updated_at: Mapped[str] = mapped_column(String(40), default=now)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    # Two overlapping requests cannot both save: the later one fails and is refused.
    __mapper_args__ = {"version_id_col": version}


class MessageRow(Base):
    __tablename__ = "messages"
    __table_args__ = (UniqueConstraint("negotiation_id", "request_id"),)
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=new_id)
    negotiation_id: Mapped[str] = mapped_column(ForeignKey("negotiations.id"), index=True)
    position: Mapped[int] = mapped_column(Integer)
    sender: Mapped[str] = mapped_column(String(20))
    text: Mapped[str] = mapped_column(Text)
    intent: Mapped[str | None] = mapped_column(String(20), nullable=True)
    extracted: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    request_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    created_at: Mapped[str] = mapped_column(String(40), default=now)


class MemoryRow(Base):
    __tablename__ = "creator_memory"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=new_id)
    session_id: Mapped[str] = mapped_column(String(80), index=True)
    creator_id: Mapped[str] = mapped_column(ForeignKey("creators.id"), index=True)
    negotiation_id: Mapped[str] = mapped_column(ForeignKey("negotiations.id"), index=True)
    key: Mapped[str] = mapped_column(String(40))
    evidence_type: Mapped[str] = mapped_column(String(20))
    supporting_quote: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_message_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    confidence: Mapped[float] = mapped_column(Float)
    scope: Mapped[str] = mapped_column(String(20))
    observed_at: Mapped[str] = mapped_column(String(40), default=now)


class OfferRow(Base):
    """Every message the manager approved, with the terms and checks behind it."""

    __tablename__ = "offers"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=new_id)
    negotiation_id: Mapped[str] = mapped_column(ForeignKey("negotiations.id"), index=True)
    audience: Mapped[str] = mapped_column(String(20))
    terms: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    strategy: Mapped[str | None] = mapped_column(String(40), nullable=True)
    checks: Mapped[list] = mapped_column(JSON)
    edited: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[str] = mapped_column(String(40), default=now)


class BanditStateRow(Base):
    """One row per policy owner: the read-only base policy, or a visitor's copy."""

    __tablename__ = "bandit_state"
    owner: Mapped[str] = mapped_column(String(80), primary_key=True)
    policy: Mapped[dict] = mapped_column(JSON)
    feature_version: Mapped[str] = mapped_column(String(20))
    policy_version: Mapped[str] = mapped_column(String(60))
    updated_at: Mapped[str] = mapped_column(String(40), default=now)


class BanditFeedbackRow(Base):
    __tablename__ = "bandit_feedback"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=new_id)
    session_id: Mapped[str] = mapped_column(String(80), index=True)
    negotiation_id: Mapped[str] = mapped_column(ForeignKey("negotiations.id"), index=True)
    creator_id: Mapped[str] = mapped_column(String(40))
    action: Mapped[str] = mapped_column(String(40))
    context: Mapped[list] = mapped_column(JSON)
    reward: Mapped[float] = mapped_column(Float)
    components: Mapped[dict] = mapped_column(JSON)
    outcome: Mapped[str] = mapped_column(String(20))
    feature_version: Mapped[str] = mapped_column(String(20))
    policy_version: Mapped[str] = mapped_column(String(60))
    created_at: Mapped[str] = mapped_column(String(40), default=now)


class UsageRow(Base):
    __tablename__ = "llm_usage"
    key: Mapped[str] = mapped_column(String(120), primary_key=True)
    calls: Mapped[int] = mapped_column(Integer, default=0)
