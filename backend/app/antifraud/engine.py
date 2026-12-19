"""Motor antifraude: avalia, pontua e decide. A persistência do alerta é feita por `raise_alert`."""
from dataclasses import dataclass, field
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.antifraud.monitoring import create_alert
from app.antifraud.rules import RULES, RiskContext, RuleResult
from app.antifraud.scoring import decide, score
from app.core.config import Settings
from app.core.constants import FraudDecision
from app.models.system import FraudAlert


@dataclass
class RiskAssessment:
    score: int
    decision: FraudDecision
    results: list[RuleResult] = field(default_factory=list)

    @property
    def summary(self) -> str:
        return "; ".join(f"{r.code}: {r.reason}" for r in self.results)[:255]


class AntifraudEngine:
    def __init__(self, db: Session, settings: Settings):
        self.db, self.settings = db, settings

    def evaluate(self, ctx: RiskContext) -> RiskAssessment:
        ctx.now = ctx.now or datetime.now(UTC)
        results = [r for rule in RULES if (r := rule(self.db, self.settings, ctx))]
        value = score(results)
        return RiskAssessment(value, decide(self.settings, value), results)

    def raise_alert(self, ctx: RiskContext, assessment: RiskAssessment, entity_type: str, entity_id) -> FraudAlert | None:
        if assessment.decision == FraudDecision.ALLOW:
            return None
        return create_alert(self.db, user_id=ctx.user.id, entity_type=entity_type, entity_id=entity_id,
                            score=assessment.score, decision=assessment.decision, results=assessment.results)
