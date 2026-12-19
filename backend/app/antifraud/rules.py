"""Regras antifraude configuráveis (determinísticas e explicáveis)."""
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.finance import Deposit, Payment, Withdrawal
from app.models.user import User


@dataclass
class RiskContext:
    user: User
    operation: str  # WITHDRAWAL | PAYMENT
    amount: Decimal
    currency: str
    now: datetime
    destination_fingerprint: str | None = None
    persisted: bool = False  # a operação actual já está gravada e é contada em _ops_since


@dataclass
class RuleResult:
    code: str
    points: int
    reason: str


def _ops_since(db: Session, user_id: uuid.UUID, since: datetime) -> int:
    total = 0
    for model, col in ((Withdrawal, Withdrawal.user_id), (Payment, Payment.payer_user_id), (Deposit, Deposit.user_id)):
        total += db.scalar(select(func.count()).select_from(model).where(col == user_id,
                                                                         model.created_at >= since)) or 0
    return total


def rule_velocity(db: Session, s: Settings, c: RiskContext) -> RuleResult | None:
    n = _ops_since(db, c.user.id, c.now - timedelta(minutes=s.fraud_velocity_window_minutes)) - (1 if c.persisted else 0)
    if n >= s.fraud_velocity_max_ops:
        return RuleResult("VELOCITY", 40, f"{n} operações nos últimos {s.fraud_velocity_window_minutes} min")
    return None


def rule_large_amount(db: Session, s: Settings, c: RiskContext) -> RuleResult | None:
    limit = s.fraud_large_amount.get(c.currency)
    if limit is not None and c.amount >= limit:
        return RuleResult("LARGE_AMOUNT", 40, "montante elevado para a moeda")
    return None


def rule_new_account(db: Session, s: Settings, c: RiskContext) -> RuleResult | None:
    if c.now - c.user.created_at < timedelta(hours=s.fraud_new_account_hours):
        return RuleResult("NEW_ACCOUNT", 25, "conta criada há menos de 24h")
    return None


def rule_new_destination(db: Session, s: Settings, c: RiskContext) -> RuleResult | None:
    if c.operation != "WITHDRAWAL" or not c.destination_fingerprint:
        return None
    seen = db.scalar(select(func.count()).select_from(Withdrawal).where(
        Withdrawal.user_id == c.user.id, Withdrawal.destination_fingerprint == c.destination_fingerprint,
        Withdrawal.status == "COMPLETED"))
    return None if seen else RuleResult("NEW_DESTINATION", 15, "destino nunca utilizado com sucesso")


def rule_recent_security_change(db: Session, s: Settings, c: RiskContext) -> RuleResult | None:
    recent = c.now - timedelta(hours=24)
    for ts in (c.user.password_changed_at, c.user.mfa_changed_at):
        if ts and ts >= recent and c.user.created_at < ts - timedelta(minutes=1):
            return RuleResult("RECENT_SECURITY_CHANGE", 30, "palavra-passe/MFA alterados nas últimas 24h")
    return None


RULES = [rule_velocity, rule_large_amount, rule_new_account, rule_new_destination, rule_recent_security_change]
