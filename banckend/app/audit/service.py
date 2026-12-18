"""Registos de auditoria (append-only por convenção; detalhes sempre redigidos)."""
import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.core.logging import redact_data, request_id_ctx
from app.models.system import AuditLog


def record(db: Session, *, action: str, actor_id: uuid.UUID | None = None, entity_type: str | None = None,
           entity_id: Any = None, ip: str | None = None, details: dict | None = None) -> AuditLog:
    entry = AuditLog(actor_user_id=actor_id, action=action, entity_type=entity_type,
                     entity_id=str(entity_id) if entity_id is not None else None, ip_address=ip,
                     request_id=request_id_ctx.get(), details=redact_data(details or {}))
    db.add(entry)
    return entry
