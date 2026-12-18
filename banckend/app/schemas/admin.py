import uuid
from datetime import datetime

from app.core.constants import AccountStatus, FraudAlertStatus, FraudDecision, RoleName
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
