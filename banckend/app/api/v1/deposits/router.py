import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Request, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import client_ip, get_current_user
from app.api.services_di import deposit_service
from app.database.session import get_db
from app.finance.deposits.service import DepositService
from app.finance.idempotency import validate_key
from app.models.finance import Deposit
from app.models.user import User
from app.schemas.common import Page, PageParams
from app.schemas.finance import DepositCreateIn, DepositOut

router = APIRouter(prefix="/deposits", tags=["deposits"])


@router.post("", response_model=DepositOut, status_code=status.HTTP_201_CREATED)
def create_deposit(body: DepositCreateIn, request: Request, response: Response,
                   idempotency_key: Annotated[str | None, Header()] = None,
                   user: User = Depends(get_current_user), svc: DepositService = Depends(deposit_service)):
    dep, created = svc.create(user, wallet_id=body.wallet_id, amount=body.amount,
                              idempotency_key=validate_key(idempotency_key), ip=client_ip(request))
    if not created:
        response.status_code = status.HTTP_200_OK  # repetição idempotente
    return dep


@router.get("", response_model=Page[DepositOut])
def list_deposits(p: PageParams = Depends(), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    total = db.scalar(select(func.count()).select_from(Deposit).where(Deposit.user_id == user.id))
    rows = db.scalars(select(Deposit).where(Deposit.user_id == user.id).order_by(Deposit.created_at.desc())
                      .offset(p.offset).limit(p.page_size)).all()
    return p.wrap([DepositOut.model_validate(r) for r in rows], total)


@router.get("/{deposit_id}", response_model=DepositOut)
def get_deposit(deposit_id: uuid.UUID, user: User = Depends(get_current_user),
                svc: DepositService = Depends(deposit_service)):
    return svc.get_owned(user, deposit_id)
