import uuid
from datetime import datetime
from decimal import Decimal

from app.core.constants import (AccountStatus, FraudAlertStatus, FraudDecision, PaymentStatus, RoleName,
                                WithdrawalStatus)
from app.schemas.common import ORMModel, StrictModel
from pydantic import Field


class StatusUpdateIn(StrictModel):
    status: AccountStatus
    reason: str = Field(min_length=3, max_length=255)


class RoleUpdateIn(StrictModel):
    role: RoleName


class FraudAlertOut(ORMModel):
    id: uuid.UUID
    user_id: uuid.UUID
    entity_type: str
    entity_id: uuid.UUID | None
    score: int
    decision: FraudDecision
    reasons: list
    status: FraudAlertStatus
    resolution_note: str | None
    created_at: datetime


class ResolveAlertIn(StrictModel):
    note: str = Field(min_length=3, max_length=500)


class AuditLogOut(ORMModel):
    id: uuid.UUID
    actor_user_id: uuid.UUID | None
    action: str
    entity_type: str | None
    entity_id: str | None
    ip_address: str | None
    request_id: str | None
    details: dict
    created_at: datetime


class ReconciliationOut(ORMModel):
    id: uuid.UUID
    ok: bool
    checked: dict
    discrepancies: list
    created_at: datetime


class AdminWithdrawalOut(ORMModel):
    """Vista de revisão: inclui utilizador, risco e motivo da retenção (nunca o destino completo)."""
    id: uuid.UUID
    user_id: uuid.UUID
    wallet_id: uuid.UUID
    amount: Decimal
    currency: str
    status: WithdrawalStatus
    reference: str
    destination_masked: str
    risk_score: int
    review_reason: str | None
    reviewed_by: uuid.UUID | None
    rejection_reason: str | None
    contested_at: datetime | None
    contest_reason: str | None
    created_at: datetime


class AdminPaymentOut(ORMModel):
    id: uuid.UUID
    reference: str
    payer_user_id: uuid.UUID
    payer_wallet_id: uuid.UUID
    payee_wallet_id: uuid.UUID
    amount: Decimal
    currency: str
    status: PaymentStatus
    description: str | None
    risk_score: int
    reason: str | None
    created_at: datetime
