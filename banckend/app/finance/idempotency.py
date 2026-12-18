"""Idempotência de operações financeiras (cabeçalho Idempotency-Key)."""
import hashlib
import json
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, UnprocessableError


def hash_payload(payload: dict) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()


def validate_key(key: str | None) -> str:
    if not key or not (8 <= len(key) <= 128) or not key.isascii() or not key.replace("-", "").replace("_", "").isalnum():
        raise UnprocessableError("Cabeçalho Idempotency-Key obrigatório (8-128 caracteres alfanuméricos, - ou _).",
                                 code="IDEMPOTENCY_KEY_REQUIRED")
    return key


def find_existing(db: Session, model, user_col, user_id: uuid.UUID, key: str, request_hash: str):
    row = db.scalar(select(model).where(user_col == user_id, model.idempotency_key == key))
    if row is None:
        return None
    if row.request_hash != request_hash:
        raise ConflictError("Idempotency-Key já utilizada com um pedido diferente.", code="IDEMPOTENCY_KEY_REUSED")
    return row
