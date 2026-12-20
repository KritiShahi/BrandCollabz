"""Loads, advances and saves negotiations. LLM calls happen outside database
transactions; a version number on each row stops overlapping saves."""

import hashlib
import json
from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError

from app.agents import drafting, workflow
from app.agents.interpreter import LABELS, Reading, quote_appears, read_reply
from app.agents.workflow import Deal
from app.config import DATA_DIR
from app.database.tables import (
    CampaignRow,
    CreatorRow,
    MessageRow,
    NegotiationRow,
    OfferRow,
    new_id,
    now,
)
from app.memory import store as memory
from app.ml import policy_store
from app.ml.reward import Outcome
from app.schemas import (
    Campaign,
    CampaignInput,
    Creator,
    Intent,
    Interpretation,
    Message,
    Negotiation,
    Preference,
    PreferenceKey,
    Status,
    Terms,
)
from app.services.llm import LLM, LLMError
from app.services.terms import describe, dollars

OBJECTION_LABELS = {
    "compensation": "Pay", "deliverables": "Amount of work", "timeline": "Timing",
    "creative_control": "Creative control", "usage_rights": "Usage rights", "brand_fit": "Fit with the brand",
}
CLOSED = (Status.AGREED, Status.DECLINED)


def to_creator(row: CreatorRow) -> Creator:
    return Creator(id=row.id, **{k: v for k, v in row.profile.items() if k != "behaviour"})


def to_campaign(row: CampaignRow) -> Campaign:
    return Campaign(id=row.id, created_at=row.created_at, **row.details)


def get_campaign(db: Session, session_id: str, campaign_id: str) -> CampaignRow:
    row = db.get(CampaignRow, campaign_id)
    if row is None or row.session_id != session_id:
        raise HTTPException(404, "This offer doesn't exist. Choose another one or add a new offer.")
    return row


def get_row(db: Session, session_id: str, negotiation_id: str) -> NegotiationRow:
    row = db.get(NegotiationRow, negotiation_id)
    if row is None or row.session_id != session_id:
        raise HTTPException(404, "This deal doesn't exist. Go back to Today to see current deals.")
    return row


def _parties(db: Session, row: NegotiationRow) -> tuple[Creator, Campaign]:
    return to_creator(db.get(CreatorRow, row.creator_id)), to_campaign(db.get(CampaignRow, row.campaign_id))


def _messages(db: Session, negotiation_id: str) -> list[MessageRow]:
    query = select(MessageRow).where(MessageRow.negotiation_id == negotiation_id).order_by(MessageRow.position)
    return list(db.scalars(query))


def view(db: Session, row: NegotiationRow) -> Negotiation:
    creator, campaign = _parties(db, row)
    deal = Deal(**row.state)
    reading = Interpretation.model_validate(deal.interpretation) if deal.interpretation else None
    if reading:
        reading.objections = [OBJECTION_LABELS.get(o, o) for o in reading.objections]
    return Negotiation(
        id=row.id, creator=creator, campaign=campaign, status=deal.status, turn=deal.turn, cap=deal.cap,
        opening_fee=deal.opening_fee, current_fee=deal.current_fee, ask_fee=deal.ask_fee,
        messages=[
            Message(id=m.id, sender=m.sender, text=m.text, intent=m.intent, created_at=m.created_at)
            for m in _messages(db, row.id)
        ],
        preferences=memory.recall(db, row.session_id, row.creator_id, row.id),
        interpretation=reading, decision=deal.decision, draft=deal.draft, updated_at=row.updated_at,
    )


def _save(row: NegotiationRow, deal: Deal, at: str | None = None) -> None:
    row.state, row.status, row.updated_at = deal.to_dict(), str(deal.status), at or now()


def _say(
    db: Session, row: NegotiationRow, sender: str, text: str, *, at: str | None = None, **extra: object
) -> MessageRow:
    count = db.scalar(select(func.count()).where(MessageRow.negotiation_id == row.id))
    message = MessageRow(
        id=new_id(), negotiation_id=row.id, position=count, sender=sender, text=text,
        created_at=at or now(), **extra,
    )
    db.add(message)
    return message


def commit(db: Session) -> None:
    try:
        db.commit()
    except (StaleDataError, IntegrityError) as error:
        db.rollback()
        raise HTTPException(409, "This deal changed while you were working. Reload to see the latest.") from error


def _require(deal: Deal, status: Status, message: str) -> None:
    if deal.status != status:
        raise HTTPException(409, message)


# ---------- events ----------


def start(
    db: Session, session_id: str, campaign_row: CampaignRow, creator_row: CreatorRow, row_id: str | None = None
) -> NegotiationRow:
    open_deals = db.scalars(select(NegotiationRow).where(
        NegotiationRow.session_id == session_id, NegotiationRow.creator_id == creator_row.id,
        NegotiationRow.campaign_id == campaign_row.id, NegotiationRow.status.not_in([str(s) for s in CLOSED]),
    )).first()
    if open_deals:
        return open_deals
    creator, campaign = to_creator(creator_row), to_campaign(campaign_row)
    known = memory.recall(db, session_id, creator.id, None)
    deal = Deal(cap=campaign.budget, stated=[p.key.value for p in known])
    deal, _ = workflow.run("start", deal, creator, campaign, policy_store.load(db, session_id))
    row = NegotiationRow(id=row_id or new_id(), session_id=session_id, creator_id=creator.id, campaign_id=campaign.id)
    _save(row, deal)
    db.add(row)
    db.flush()
    return row


def receive(
    db: Session, row: NegotiationRow, text: str, read: Callable[[], Reading], *,
    request_id: str | None = None, at: str | None = None,
) -> None:
    creator, campaign = _parties(db, row)
    policy = policy_store.load(db, row.session_id)
    deal = Deal(**row.state)
    deal, preferences = workflow.run("reply", deal, creator, campaign, policy, read)
    message = _say(
        db, row, "creator", text, at=at, request_id=request_id,
        intent=deal.interpretation["intent"], extracted=deal.interpretation,
    )
    db.flush()
    memory.remember(db, row.session_id, creator.id, row.id, message.id, preferences)
    _save(row, deal, at)


def reply(db: Session, llm: LLM, row: NegotiationRow, text: str, request_id: str) -> None:
    deal = Deal(**row.state)
    _require(deal, Status.WAITING_CREATOR, "This deal isn't waiting for a creator's reply.")
    _, campaign = _parties(db, row)
    db.commit()  # hold no transaction while the model works
    reading = read_reply(llm, text, describe(campaign.deliverables), deal.current_fee)
    receive(db, row, text, lambda: reading, request_id=request_id)


def already_handled(db: Session, negotiation_id: str, request_id: str) -> bool:
    return db.scalar(select(MessageRow.id).where(
        MessageRow.negotiation_id == negotiation_id, MessageRow.request_id == request_id)) is not None


def confirm_intent(db: Session, row: NegotiationRow, intent: Intent) -> None:
    deal = Deal(**row.state)
    _require(deal, Status.NEEDS_INTENT, "This reply has already been read.")
    deal.interpretation = {**deal.interpretation, "intent": intent.value, "confidence": 1.0}
    creator, campaign = _parties(db, row)
    deal, _ = workflow.run("intent_confirmed", deal, creator, campaign, policy_store.load(db, row.session_id))
    latest = [m for m in _messages(db, row.id) if m.sender == "creator"][-1]
    latest.intent = intent.value
    _save(row, deal)


def brand_decision(db: Session, row: NegotiationRow, approved_cap: int | None) -> None:
    deal = Deal(**row.state)
    _require(deal, Status.WAITING_BRAND, "This deal isn't waiting for the brand.")
    if approved_cap is not None and approved_cap < deal.cap:
        raise HTTPException(422, f"The new cap must be at least the current {dollars(deal.cap)}.")
    text = f"We can't go above {dollars(deal.cap)}." if approved_cap is None else f"Approved, up to {dollars(approved_cap)}."
    deal.cap = approved_cap or deal.cap
    creator, campaign = _parties(db, row)
    deal, _ = workflow.run("brand_decided", deal, creator, campaign, policy_store.load(db, row.session_id))
    _say(db, row, "brand", text)
    _save(row, deal)


# ---------- drafts ----------


def brief(db: Session, row: NegotiationRow) -> drafting.Brief:
    deal = Deal(**row.state)
    creator, campaign = _parties(db, row)
    reading = Interpretation.model_validate(deal.interpretation) if deal.interpretation else None
    replies = [m.text for m in _messages(db, row.id) if m.sender == "creator"]
    return drafting.Brief(
        creator=creator, campaign=campaign, audience=deal.draft["audience"], cap=deal.cap,
        terms=Terms.model_validate(deal.terms) if deal.terms else None, ask_fee=deal.ask_fee,
        intent=reading.intent if reading else None, first_offer=deal.current_terms is None,
        last_message=replies[-1] if replies else None,
        questions=reading.questions if reading else [], future_interest=deal.future_interest,
        wants_brand_change=bool(reading and reading.intent is Intent.COUNTEROFFER and (
            reading.deliverables or {"deliverables", "timeline"} & set(reading.objections)
            or {"fewer_deliverables", "flexible_timeline"} & set(deal.stated))),
    )


def _pending(deal: Deal, draft_id: str | None = None) -> dict:
    if deal.status != Status.NEEDS_APPROVAL or not deal.draft:
        raise HTTPException(409, "There is no draft to review for this deal.")
    if draft_id is not None and deal.draft["id"] != draft_id:
        raise HTTPException(409, "This draft was replaced. Review the latest one.")
    return deal.draft


def _store_draft(row: NegotiationRow, b: drafting.Brief, text: str) -> None:
    deal = Deal(**row.state)
    results = [c.model_dump() for c in drafting.checks(b, text)]
    deal.draft = {**deal.draft, "text": text, "state": "ready", "checks": results}
    _save(row, deal, row.updated_at)


def stream_draft(db: Session, llm: LLM, row: NegotiationRow) -> Iterator[str]:
    """Streams the model's draft, then checks it and saves the approved wording."""
    draft = _pending(Deal(**row.state))
    if draft["state"] == "ready":
        yield draft["text"]
        return
    b = brief(db, row)
    db.commit()
    parts: list[str] = []
    for part in drafting.write(llm, b):
        parts.append(part)
        yield part
    try:
        text, _ = drafting.finalise(llm, b, "".join(parts))
    except LLMError:
        text = drafting.template(b)
    db.refresh(row)
    current = Deal(**row.state)
    if current.draft and current.draft["id"] == draft["id"] and current.draft["state"] == "needed":
        _store_draft(row, b, text)
        commit(db)


def approve(db: Session, row: NegotiationRow, draft_id: str, text: str, at: str | None = None) -> None:
    deal = Deal(**row.state)
    draft = _pending(deal, draft_id)
    if draft["state"] != "ready":
        raise HTTPException(409, "This draft is still being checked.")
    b = brief(db, row)
    results = drafting.checks(b, text)
    failed = next((c for c in results if not c.passed), None)
    if failed:
        raise HTTPException(422, f"{failed.label}: {failed.detail}. Change the message or write a new one.")
    _say(db, row, "manager", text, at=at)
    db.add(OfferRow(
        negotiation_id=row.id, audience=b.audience, terms=deal.terms,
        strategy=deal.decision["strategy"] if deal.decision else None,
        checks=[c.model_dump() for c in results], edited=text != draft["text"],
    ))
    deal.draft = None
    if b.audience == "brand":
        deal.status = Status.WAITING_BRAND
    elif b.intent is Intent.ACCEPT:
        deal.status = Status.AGREED
    elif b.intent is Intent.DECLINE:
        deal.status = Status.DECLINED
    else:
        deal.status = Status.WAITING_CREATOR
        deal.current_terms = deal.terms
        deal.opening_fee = deal.opening_fee if deal.opening_fee is not None else deal.current_fee
    if deal.status in CLOSED:
        _learn(db, row, deal)
    _save(row, deal, at)


def _learn(db: Session, row: NegotiationRow, deal: Deal) -> None:
    creator, campaign = _parties(db, row)
    policy_store.learn(db, row.session_id, row.id, creator.id, deal.decisions, Outcome(
        accepted=deal.status == Status.AGREED, terms=Terms.model_validate(deal.current_terms),
        usual_rate=creator.usual_rate, opening_fee=deal.opening_fee, first_ask=deal.first_ask,
        preferences=deal.stated, objections=deal.objections, future_interest=deal.future_interest,
        deliverable_count=sum(d.count for d in campaign.deliverables),
    ))


def reject(row: NegotiationRow, draft_id: str) -> None:
    deal = Deal(**row.state)
    draft = _pending(deal, draft_id)
    deal.draft = {**draft, "id": new_id(), "state": "needed", "text": "", "checks": []}
    _save(row, deal)


# ---------- starting data ----------


def seed_creators(db: Session) -> None:
    today = datetime.now(UTC).date()
    for record in json.loads((DATA_DIR / "creators.json").read_text()):
        profile = {k: v for k, v in record.items() if k not in ("id", "available_in_days")}
        profile["available_from"] = (today + timedelta(days=record["available_in_days"])).isoformat()
        db.merge(CreatorRow(id=record["id"], profile=profile))


def add_campaign(db: Session, session_id: str, details: CampaignInput, row_id: str | None = None) -> CampaignRow:
    row = CampaignRow(id=row_id or new_id(), session_id=session_id, details=details.model_dump(mode="json"))
    db.add(row)
    db.flush()
    return row


def _sample_reading(text: str, intent: Intent, **fields: object) -> Reading:
    quote = "I'd like to keep creative control"
    preferences = [Preference(
        key=PreferenceKey.CREATIVE_CONTROL, label=LABELS[PreferenceKey.CREATIVE_CONTROL],
        evidence_type="stated", supporting_quote=quote, confidence=1.0, scope="general",
    )] if quote_appears(quote, text) else []
    return Reading(Interpretation(intent=intent, confidence=0.95, **fields), preferences)


def ensure_samples(db: Session, session_id: str) -> None:
    """Gives a new visitor the sample offers and three deals in progress. The sample replies
    come with their readings, so this makes no LLM calls."""
    if db.scalar(select(CampaignRow.id).where(CampaignRow.session_id == session_id).limit(1)):
        return
    prefix = hashlib.sha256(session_id.encode()).hexdigest()[:10]
    today = datetime.now(UTC).date()
    ago = lambda hours: (datetime.now(UTC) - timedelta(hours=hours)).isoformat()  # noqa: E731
    try:
        campaigns = []
        for i, record in enumerate(json.loads((DATA_DIR / "campaigns.json").read_text())):
            due = (today + timedelta(days=record.pop("due_in_days"))).isoformat()
            # Fixed ids, so two simultaneous first requests can't create two sets.
            campaigns.append(add_campaign(db, session_id, CampaignInput(deadline=due, **record), f"{prefix}k{i}"))
        maya = "I'm interested, but that's below my usual rate. I can do two Instagram reels for $900, and I'd like to keep creative control."
        sol = "Thanks for thinking of me! Who owns the videos afterwards, and can the brand run them as ads?"
        samples = [
            ("c01", campaigns[0], 1, maya, _sample_reading(maya, Intent.COUNTEROFFER, proposed_fee=900, objections=["compensation"])),
            ("c07", campaigns[1], 2, sol, _sample_reading(sol, Intent.CLARIFICATION, questions=["Who owns the videos afterwards, and can the brand run them as ads?"], objections=["usage_rights"])),
            ("c02", campaigns[0], 5, None, None),
        ]
        for i, (creator_id, campaign, hours, text, reading) in enumerate(samples):
            row = start(db, session_id, campaign, db.get(CreatorRow, creator_id), f"{prefix}n{i}")
            b = brief(db, row)
            opening = drafting.template(b)
            _store_draft(row, b, opening)
            approve(db, row, row.state["draft"]["id"], opening, at=ago(hours + 3 if text else hours))
            if text:
                receive(db, row, text, lambda r=reading: r, at=ago(hours))
        db.commit()
    except IntegrityError:
        db.rollback()  # another request created them first
