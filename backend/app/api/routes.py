import json
from itertools import chain
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.intake import read_offer
from app.config import RESULTS_DIR
from app.database.session import get_db
from app.database.tables import CampaignRow, CreatorRow, MatchRow, NegotiationRow
from app.memory.store import stated_by_creator
from app.schemas import (
    ApproveRequest,
    BrandDecisionRequest,
    Campaign,
    CampaignInput,
    Creator,
    IntentRequest,
    MatchRequest,
    MatchResult,
    Negotiation,
    OfferDetails,
    ParseRequest,
    RejectRequest,
    ReplyRequest,
    StartRequest,
)
from app.services import deals
from app.services.llm import LLM, get_llm
from app.services.matching import match_creators
from app.services.usage import spend

router = APIRouter()


def get_session_id(x_session_id: Annotated[str, Header(pattern=r"^[A-Za-z0-9-]{16,64}$")]) -> str:
    """A random id the browser keeps. It separates visitors; it is not a login."""
    return x_session_id


Db = Annotated[Session, Depends(get_db)]
Visitor = Annotated[str, Depends(get_session_id)]
Model = Annotated[LLM, Depends(get_llm)]


@router.post("/campaigns/parse")
def parse_campaign(body: ParseRequest, db: Db, visitor: Visitor, llm: Model) -> OfferDetails:
    spend(db, visitor)
    return read_offer(llm, body.text)


@router.post("/campaigns")
def create_campaign(body: CampaignInput, db: Db, visitor: Visitor) -> Campaign:
    row = deals.add_campaign(db, visitor, body)
    db.commit()
    return deals.to_campaign(row)


@router.get("/campaigns")
def list_campaigns(db: Db, visitor: Visitor) -> list[Campaign]:
    deals.ensure_samples(db, visitor)
    query = select(CampaignRow).where(CampaignRow.session_id == visitor).order_by(CampaignRow.created_at.desc())
    return [deals.to_campaign(row) for row in db.scalars(query)]


@router.get("/creators")
def list_creators(db: Db) -> list[Creator]:
    return [deals.to_creator(row) for row in db.scalars(select(CreatorRow).order_by(CreatorRow.id))]


@router.post("/creators/match")
def match(body: MatchRequest, db: Db, visitor: Visitor, llm: Model) -> MatchResult:
    campaign = deals.to_campaign(deals.get_campaign(db, visitor, body.campaign_id))
    creators, stated = list_creators(db), stated_by_creator(db, visitor)
    db.commit()
    result = match_creators(llm, campaign, creators, stated)
    db.add_all(
        MatchRow(campaign_id=campaign.id, creator_id=m.creator.id, score=m.score,
                 components=[c.model_dump() for c in m.components])
        for m in result.matches
    )
    db.commit()
    return result


@router.get("/negotiations")
def list_negotiations(db: Db, visitor: Visitor) -> list[Negotiation]:
    deals.ensure_samples(db, visitor)
    query = select(NegotiationRow).where(NegotiationRow.session_id == visitor).order_by(NegotiationRow.updated_at.desc())
    return [deals.view(db, row) for row in db.scalars(query).all()]


@router.post("/negotiations/start")
def start(body: StartRequest, db: Db, visitor: Visitor) -> Negotiation:
    campaign = deals.get_campaign(db, visitor, body.campaign_id)
    creator = db.get(CreatorRow, body.creator_id)
    if creator is None:
        raise HTTPException(404, "This creator no longer exists.")
    row = deals.start(db, visitor, campaign, creator)
    deals.commit(db)
    return deals.view(db, row)


@router.get("/negotiations/{negotiation_id}")
def get_negotiation(negotiation_id: str, db: Db, visitor: Visitor) -> Negotiation:
    return deals.view(db, deals.get_row(db, visitor, negotiation_id))


@router.post("/negotiations/{negotiation_id}/message")
def message(negotiation_id: str, body: ReplyRequest, db: Db, visitor: Visitor, llm: Model) -> Negotiation:
    row = deals.get_row(db, visitor, negotiation_id)
    if not deals.already_handled(db, row.id, body.request_id):
        spend(db, visitor)
        deals.reply(db, llm, row, body.text, body.request_id)
        deals.commit(db)
    return deals.view(db, row)


@router.post("/negotiations/{negotiation_id}/intent")
def confirm_intent(negotiation_id: str, body: IntentRequest, db: Db, visitor: Visitor) -> Negotiation:
    row = deals.get_row(db, visitor, negotiation_id)
    deals.confirm_intent(db, row, body.intent)
    deals.commit(db)
    return deals.view(db, row)


@router.post("/negotiations/{negotiation_id}/brand-decision")
def brand_decision(negotiation_id: str, body: BrandDecisionRequest, db: Db, visitor: Visitor) -> Negotiation:
    row = deals.get_row(db, visitor, negotiation_id)
    deals.brand_decision(db, row, body.approved_cap)
    deals.commit(db)
    return deals.view(db, row)


@router.post("/negotiations/{negotiation_id}/draft")
def draft(negotiation_id: str, db: Db, visitor: Visitor, llm: Model) -> StreamingResponse:
    row = deals.get_row(db, visitor, negotiation_id)
    spend(db, visitor)
    stream = deals.stream_draft(db, llm, row)
    # Wait for the first words, so a model that is down gives an error and not an empty draft.
    first = next(stream, "")
    return StreamingResponse(chain([first], stream), media_type="text/plain; charset=utf-8")


@router.post("/negotiations/{negotiation_id}/approve")
def approve(negotiation_id: str, body: ApproveRequest, db: Db, visitor: Visitor) -> Negotiation:
    row = deals.get_row(db, visitor, negotiation_id)
    deals.approve(db, row, body.draft_id, body.text)
    deals.commit(db)
    return deals.view(db, row)


@router.post("/negotiations/{negotiation_id}/reject")
def reject(negotiation_id: str, body: RejectRequest, db: Db, visitor: Visitor) -> Negotiation:
    row = deals.get_row(db, visitor, negotiation_id)
    deals.reject(row, body.draft_id)
    deals.commit(db)
    return deals.view(db, row)


def _results(name: str) -> dict | None:
    path = RESULTS_DIR / name
    return json.loads(path.read_text()) if path.exists() else None


@router.get("/analytics/bandit")
def bandit_analytics() -> dict | None:
    return _results("learning.json")


@router.get("/analytics/evaluation")
def evaluation() -> dict | None:
    return _results("bandit.json")
