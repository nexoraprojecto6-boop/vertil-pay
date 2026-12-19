from app.antifraud.rules import RuleResult
from app.core.config import Settings
from app.core.constants import FraudDecision


def score(results: list[RuleResult]) -> int:
    return min(100, sum(r.points for r in results))


def decide(settings: Settings, value: int) -> FraudDecision:
    """HOLD é suspensão temporária que exige revisão humana; nunca bloqueio definitivo automático."""
    if value >= settings.fraud_hold_threshold:
        return FraudDecision.HOLD
    if value >= settings.fraud_review_threshold:
        return FraudDecision.REVIEW
    return FraudDecision.ALLOW
