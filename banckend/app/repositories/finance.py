"""Consultas reutilizáveis (histórico de estados, feed de transações, idempotência)."""
import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.finance import FinancialTransaction, StatusHistory


def add_history(db: Session, entity_type: str, entity_id: uuid.UUID, from_status: str | None, to_status: str,
                reason: str | None = None, actor_id: uuid.UUID | None = None) -> None:
    db.add(StatusHistory(entity_type=entity_type, entity_id=entity_id, from_status=from_status,
                         to_status=to_status, reason=reason, actor_user_id=actor_id))


def set_fin_status(db: Session, fin_type, reference_id: uuid.UUID, status: str, ledger_tx_id=None) -> None:
    rows = db.scalars(select(FinancialTransaction).where(FinancialTransaction.type == fin_type,
                                                         FinancialTransaction.reference_id == reference_id)).all()
    for row in rows:
        row.status = status
        if ledger_tx_id is not None:
            row.ledger_transaction_id = ledger_tx_id


def count_recent(db: Session, model, user_col, user_id: uuid.UUID, since: datetime) -> int:
    return db.scalar(select(func.count()).select_from(model).where(user_col == user_id, model.created_at >= since)) or 0


def sum_amount(db: Session, model, amount_col, *conds) -> Decimal:
    return Decimal(str(db.scalar(select(func.coalesce(func.sum(amount_col), 0)).where(*conds))))
