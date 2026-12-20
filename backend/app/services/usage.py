"""Counts LLM calls so a public link can't run up the bill."""

from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.tables import UsageRow


def _count(db: Session, key: str) -> int:
    bump = update(UsageRow).where(UsageRow.key == key).values(calls=UsageRow.calls + 1)
    if db.execute(bump).rowcount == 0:
        try:
            with db.begin_nested():
                db.add(UsageRow(key=key, calls=1))
        except IntegrityError:
            db.execute(bump)
    return db.get(UsageRow, key, populate_existing=True).calls


def spend(db: Session, session_id: str) -> None:
    settings = get_settings()
    day = datetime.now(UTC).date().isoformat()
    over_session = _count(db, f"session:{session_id}") > settings.session_llm_limit
    over_day = _count(db, f"day:{day}") > settings.daily_llm_limit
    db.commit()
    if over_session:
        raise HTTPException(429, "You've reached this demo's limit for AI requests.")
    if over_day:
        raise HTTPException(429, "The demo has reached today's limit for AI requests. Try again tomorrow.")
