import uuid
from datetime import datetime

from sqlalchemy import Boolean, ForeignKey, Index, Integer, JSON, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.constants import FraudAlertStatus, FraudDecision, WebhookStatus
from app.database.base import Base
from app.database.types import UTCDateTime
from app.models.mixins import CreatedAt, Timestamps, UUIDPk, enum_type


class ProviderIntegration(Base, UUIDPk, Timestamps):
    """Registo informativo dos fornecedores configurados (credenciais NUNCA ficam aqui)."""
    __tablename__ = "provider_integrations"
    name: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    kind: Mapped[str] = mapped_column(String(32), nullable=False)  # PAYMENT | IDENTITY
    environment: Mapped[str] = mapped_column(String(16), nullable=False)  # MOCK | SANDBOX | PRODUCTION
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class WebhookEvent(Base, UUIDPk, CreatedAt):
    __tablename__ = "webhook_events"
    __table_args__ = (UniqueConstraint("provider", "event_id", name="uq_webhook_provider_event"),)
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    event_id: Mapped[str] = mapped_column(String(128), nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    payload: Mapped[dict] = mapped_column(JSON, nullable=False)
    status: Mapped[WebhookStatus] = mapped_column(enum_type(WebhookStatus), default=WebhookStatus.RECEIVED,
                                                  nullable=False)
    processed_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    error: Mapped[str | None] = mapped_column(String(255))


class FraudAlert(Base, UUIDPk, Timestamps):
    __tablename__ = "fraud_alerts"
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id"), index=True, nullable=False)
    entity_type: Mapped[str] = mapped_column(String(32), nullable=False)
    entity_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    score: Mapped[int] = mapped_column(Integer, nullable=False)
    decision: Mapped[FraudDecision] = mapped_column(enum_type(FraudDecision), nullable=False)
    reasons: Mapped[list] = mapped_column(JSON, nullable=False)
    status: Mapped[FraudAlertStatus] = mapped_column(enum_type(FraudAlertStatus), default=FraudAlertStatus.OPEN,
                                                     nullable=False)
    resolved_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id"))
    resolution_note: Mapped[str | None] = mapped_column(String(500))


class AuditLog(Base, UUIDPk, CreatedAt):
    __tablename__ = "audit_logs"
    __table_args__ = (Index("ix_audit_entity", "entity_type", "entity_id"),)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, index=True)
    action: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    entity_type: Mapped[str | None] = mapped_column(String(32))
    entity_id: Mapped[str | None] = mapped_column(String(64))
    ip_address: Mapped[str | None] = mapped_column(String(64))
    request_id: Mapped[str | None] = mapped_column(String(64))
    details: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)


class Notification(Base, UUIDPk, CreatedAt):
    __tablename__ = "notifications"
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(48), nullable=False)
    channel: Mapped[str] = mapped_column(String(16), default="EMAIL", nullable=False)
    subject: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="SENT", nullable=False)


class ReconciliationRun(Base, UUIDPk, CreatedAt):
    __tablename__ = "reconciliation_runs"
    triggered_by: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    ok: Mapped[bool] = mapped_column(Boolean, nullable=False)
    checked: Mapped[dict] = mapped_column(JSON, nullable=False)
    discrepancies: Mapped[list] = mapped_column(JSON, nullable=False)
