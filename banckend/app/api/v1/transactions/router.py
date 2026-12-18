import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.constants import FinancialTxType
from app.database.session import get_db
from app.models.finance import FinancialTransaction
from app.models.user import User
from app.schemas.common import Page, PageParams
from app.schemas.finance import TransactionOut

router = APIRouter(prefix="/transactions", tags=["transactions"])


@router.get("", response_model=Page[TransactionOut])
def list_transactions(p: PageParams = Depends(), wallet_id: uuid.UUID | None = None,
                      type: FinancialTxType | None = None, status: str | None = Query(default=None, max_length=32),
                      date_from: datetime | None = None, date_to: datetime | None = None,
                      user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    conds = [FinancialTransaction.user_id == user.id]  # filtro de posse SEMPRE aplicado
    if wallet_id:
        conds.append(FinancialTransaction.wallet_id == wallet_id)
    if type:
        conds.append(FinancialTransaction.type == type)
    if status:
        conds.append(FinancialTransaction.status == status.upper())
    if date_from:
        conds.append(FinancialTransaction.created_at >= date_from)
    if date_to:
        conds.append(FinancialTransaction.created_at <= date_to)
    total = db.scalar(select(func.count()).select_from(FinancialTransaction).where(*conds))
    rows = db.scalars(select(FinancialTransaction).where(*conds).order_by(FinancialTransaction.created_at.desc())
                      .offset(p.offset).limit(p.page_size)).all()
    return p.wrap([TransactionOut.model_validate(r) for r in rows], total)
