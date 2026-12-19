import uuid
from datetime import datetime

from app.core.constants import IdentityStatus, ReviewDecision
from app.schemas.common import ORMModel, StrictModel
from pydantic import Field


class ConsentIn(StrictModel):
    accepted: bool


class IdentityOut(ORMModel):
    id: uuid.UUID
    status: IdentityStatus
    reason: str | None
    submitted_at: datetime | None
    decided_at: datetime | None
    valid_until: datetime | None
    uploaded: list[str] = []


class ReviewIn(StrictModel):
    decision: ReviewDecision
    reason: str = Field(min_length=3, max_length=255)


class AdminIdentityOut(IdentityOut):
    user_id: uuid.UUID
    risk_flags: list[str]
    artifacts: list[dict] = []
