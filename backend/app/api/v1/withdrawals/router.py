import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Request, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import client_ip, get_current_user
from app.api.services_di import withdrawal_service
from app.database.session import get_db
from app.finance.idempotency import validate_key
from app.finance.withdrawals.service import WithdrawalService
from app.models.finance import Withdrawal
from app.models.user import User
from app.schemas.common import Page, PageParams
from app.schemas.finance import ReasonIn, WithdrawalCreateIn, WithdrawalOut

router = APIRouter(prefix="/withdrawals", tags=["withdrawals"])


@router.post("", response_model=WithdrawalOut, status_code=status.HTTP_201_CREATED)
def create_withdrawal(body: WithdrawalCreateIn, request: Request, response: Response,
                      idempotency_key: Annotated[str | None, Header()] = None,
                      user: User = Depends(get_current_user), svc: WithdrawalService = Depends(withdrawal_service)):
    w, created = svc.create(user, wallet_id=body.wallet_id, amount=body.amount, iban=body.iban,
                            holder_name=body.holder_name, idempotency_key=validate_key(idempotency_key),
                            ip=client_ip(request))
    if not created:
        response.status_code = status.HTTP_200_OK
    return w


@router.get("", response_model=Page[WithdrawalOut])
def list_withdrawals(p: PageParams = Depends(), user: User = Depends(get_current_user),
                     db: Session = Depends(get_db)):
    total = db.scalar(select(func.count()).select_from(Withdrawal).where(Withdrawal.user_id == user.id))
    rows = db.scalars(select(Withdrawal).where(Withdrawal.user_id == user.id)
                      .order_by(Withdrawal.created_at.desc()).offset(p.offset).limit(p.page_size)).all()
    return p.wrap([WithdrawalOut.model_validate(r) for r in rows], total)


@router.get("/{withdrawal_id}", response_model=WithdrawalOut)
def get_withdrawal(withdrawal_id: uuid.UUID, user: User = Depends(get_current_user),
                   svc: WithdrawalService = Depends(withdrawal_service)):
    return svc.get_owned(user, withdrawal_id)


@router.post("/{withdrawal_id}/cancel", response_model=WithdrawalOut)
def cancel(withdrawal_id: uuid.UUID, request: Request, user: User = Depends(get_current_user),
           svc: WithdrawalService = Depends(withdrawal_service)):
    return svc.cancel(user, withdrawal_id, client_ip(request))


@router.post("/{withdrawal_id}/contest", response_model=WithdrawalOut)
def contest(withdrawal_id: uuid.UUID, body: ReasonIn, request: Request, user: User = Depends(get_current_user),
            svc: WithdrawalService = Depends(withdrawal_service)):
    return svc.contest(user, withdrawal_id, body.reason, client_ip(request))
