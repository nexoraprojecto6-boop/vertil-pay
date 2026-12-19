import uuid

from fastapi import APIRouter, Depends, Request, status

from app.api.deps import client_ip, get_current_user
from app.api.services_di import wallet_service
from app.finance.wallets.service import WalletService
from app.models.user import User
from app.schemas.finance import WalletCreateIn, WalletOut

router = APIRouter(prefix="/wallets", tags=["wallets"])


def _out(svc: WalletService, w) -> WalletOut:
    avail, reserved = svc.balances(w)
    return WalletOut(id=w.id, currency=w.currency, status=w.status, available_balance=avail,
                     reserved_balance=reserved, created_at=w.created_at)


@router.post("", response_model=WalletOut, status_code=status.HTTP_201_CREATED)
def create_wallet(body: WalletCreateIn, request: Request, user: User = Depends(get_current_user),
                  svc: WalletService = Depends(wallet_service)):
    return _out(svc, svc.create_wallet(user, body.currency, client_ip(request)))


@router.get("", response_model=list[WalletOut])
def list_wallets(user: User = Depends(get_current_user), svc: WalletService = Depends(wallet_service)):
    return [_out(svc, w) for w in svc.list_for_user(user)]


@router.get("/{wallet_id}", response_model=WalletOut)
def get_wallet(wallet_id: uuid.UUID, user: User = Depends(get_current_user),
               svc: WalletService = Depends(wallet_service)):
    return _out(svc, svc.get_owned(user, wallet_id))
