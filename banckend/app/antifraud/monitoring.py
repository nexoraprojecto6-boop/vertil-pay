import uuid

from sqlalchemy.orm import Session

from app.antifraud.rules import RuleResult
from app.core.constants import FraudDecision
from app.models.system import FraudAlert


def create_alert(db: Session, *, user_id: uuid.UUID, entity_type: str, entity_id: uuid.UUID | None, score: int,
                 decision: FraudDecision, results: list[RuleResult]) -> FraudAlert:
    alert = FraudAlert(user_id=user_id, entity_type=entity_type, entity_id=entity_id, score=score, decision=decision,
                       reasons=[{"code": r.code, "points": r.points, "reason": r.reason} for r in results])
    db.add(alert)
    db.flush()
    return alert
