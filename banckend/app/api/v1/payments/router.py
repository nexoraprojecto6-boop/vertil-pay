import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Request, Response, status

from app.api.deps import client_ip, get_current_user
from app.api.services_di import payment_service
from app.finance.idempotency import validate_key
from app.finance.payments.service import PaymentService
from app.models.user import User
from app.schemas.finance import PaymentCreateIn, PaymentOut

router = APIRouter(prefix="/payments", tags=["payments"])


@router.post("", response_model=PaymentOut, status_code=status.HTTP_201_CREATED)
def create_payment(body: PaymentCreateIn, request: Request, response: Response,
                   idempotency_key: Annotated[str | None, Header()] = None,
                   user: User = Depends(get_current_user), svc: PaymentService = Depends(payment_service)):
    p, created = svc.create(user, payer_wallet_id=body.from_wallet_id, payee_wallet_id=body.to_wallet_id,
                            amount=body.amount, description=body.description,
                            idempotency_key=validate_key(idempotency_key), ip=client_ip(request))
    if not created:
        response.status_code = status.HTTP_200_OK
    return p


@router.get("/{payment_id}", response_model=PaymentOut)
def get_payment(payment_id: uuid.UUID, user: User = Depends(get_current_user),
                svc: PaymentService = Depends(payment_service)):
    return svc.get_visible(user, payment_id)
