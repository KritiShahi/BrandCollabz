"""Loads and updates policies. The base policy is read-only: each visitor's
closed deals update their own copy."""

import json
import logging

from sqlalchemy.orm import Session

from app.config import DATA_DIR, get_settings
from app.database.tables import BanditFeedbackRow, BanditStateRow, now
from app.ml.features import FEATURE_VERSION
from app.ml.linucb import LinUCB, PolicyMismatch
from app.ml.reward import Outcome, compute_reward, credits
from app.schemas import Strategy

BASE = "base"
log = logging.getLogger(__name__)


def _save(db: Session, owner: str, policy: LinUCB) -> None:
    row = db.get(BanditStateRow, owner) or BanditStateRow(owner=owner)
    row.policy, row.updated_at = policy.to_dict(), now()
    row.feature_version, row.policy_version = FEATURE_VERSION, policy.version
    db.add(row)


def install_base(db: Session) -> None:
    """Puts the trained policy in the database at startup."""
    path = DATA_DIR / "base_policy.json"
    policy = LinUCB()
    if path.exists():
        try:
            policy = LinUCB.from_dict(json.loads(path.read_text()))
        except PolicyMismatch as error:
            log.error("Ignoring the trained policy: %s", error)
    _save(db, BASE, policy)


def load(db: Session, session_id: str, lock: bool = False) -> LinUCB:
    """The visitor's copy, or the base policy if they have none from the current training.
    Uses the live exploration setting, not the one the policy was trained with."""
    base = db.get(BanditStateRow, BASE)
    for owner in (session_id, BASE):
        row = db.get(BanditStateRow, owner, with_for_update=lock and owner != BASE)
        if row is None:
            continue
        if base and row.policy_version.split("+")[0] != base.policy_version:
            continue  # learned on top of an older base policy
        try:
            policy = LinUCB.from_dict(row.policy)
            policy.alpha = get_settings().live_alpha
            return policy
        except PolicyMismatch as error:
            log.warning("Skipping policy for %s: %s", "base" if owner == BASE else "session", error)
    return LinUCB(alpha=get_settings().live_alpha)


def learn(
    db: Session, session_id: str, negotiation_id: str, creator_id: str, decisions: list[dict], outcome: Outcome,
) -> float:
    """Updates the visitor's policy from a closed deal. Runs in the caller's transaction."""
    reward, parts = compute_reward(outcome)
    policy = load(db, session_id, lock=True)
    base_version = policy.version.split("+")[0]
    for decision, credit in zip(decisions, credits(len(decisions), reward), strict=True):
        policy.update(decision["context"], Strategy(decision["strategy"]), credit)
        db.add(BanditFeedbackRow(
            session_id=session_id, negotiation_id=negotiation_id, creator_id=creator_id,
            action=decision["strategy"], context=decision["context"], reward=credit, components=parts,
            outcome="accepted" if outcome.accepted else "declined",
            feature_version=FEATURE_VERSION, policy_version=policy.version,
        ))
    policy.version = f"{base_version}+{policy.updates}"
    _save(db, session_id, policy)
    return reward
