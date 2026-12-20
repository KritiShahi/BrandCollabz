"""Creator preferences with their evidence. Scoped to one visitor's session."""

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.agents.interpreter import LABELS
from app.database.tables import MemoryRow
from app.schemas import Preference, PreferenceKey


def remember(
    db: Session, session_id: str, creator_id: str, negotiation_id: str, message_id: str,
    preferences: list[Preference],
) -> None:
    for p in preferences:
        db.add(MemoryRow(
            session_id=session_id, creator_id=creator_id, negotiation_id=negotiation_id,
            source_message_id=message_id, key=p.key.value, evidence_type=p.evidence_type,
            supporting_quote=p.supporting_quote, confidence=p.confidence, scope=p.scope,
        ))


def _latest(rows: list[MemoryRow]) -> dict[str, MemoryRow]:
    """Newest evidence wins, but a guess never replaces something the creator said."""
    kept: dict[str, MemoryRow] = {}
    for row in rows:
        old = kept.get(row.key)
        if old and old.evidence_type == "stated" and row.evidence_type == "inferred":
            continue
        kept[row.key] = row
    return kept


def recall(db: Session, session_id: str, creator_id: str, negotiation_id: str | None) -> list[Preference]:
    """What is known for this deal: its own evidence, plus general statements from others."""
    carried = (MemoryRow.scope == "general") & (MemoryRow.evidence_type == "stated")
    relevant = or_(MemoryRow.negotiation_id == negotiation_id, carried) if negotiation_id else carried
    rows = db.scalars(
        select(MemoryRow)
        .where(MemoryRow.session_id == session_id, MemoryRow.creator_id == creator_id, relevant)
        .order_by(MemoryRow.observed_at)
    ).all()
    return [
        Preference(
            key=PreferenceKey(r.key), label=LABELS[PreferenceKey(r.key)], evidence_type=r.evidence_type,
            supporting_quote=r.supporting_quote, confidence=r.confidence, scope=r.scope,
        )
        for r in _latest(list(rows)).values()
    ]


def stated_by_creator(db: Session, session_id: str) -> dict[str, set[str]]:
    rows = db.execute(
        select(MemoryRow.creator_id, MemoryRow.key).where(
            MemoryRow.session_id == session_id,
            MemoryRow.evidence_type == "stated", MemoryRow.scope == "general",
        )
    )
    found: dict[str, set[str]] = {}
    for creator_id, key in rows:
        found.setdefault(creator_id, set()).add(key)
    return found
