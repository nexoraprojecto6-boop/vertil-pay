"""Fábricas de serviços (injeção por pedido)."""
from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.api.deps import get_settings
from app.core.config import Settings
from app.database.session import get_db
from app.finance.deposits.service import DepositService
from app.finance.deposits.webhooks import WebhookService
from app.finance.payments.service import PaymentService
from app.finance.wallets.service import WalletService
from app.finance.withdrawals.service import WithdrawalService
from app.identity.review.service import ReviewService
from app.identity.service import IdentityService
from app.notifications.email import NotificationService
from app.services.auth import AuthService


def auth_service(request: Request, db: Session = Depends(get_db), s: Settings = Depends(get_settings)) -> AuthService:
    st = request.app.state
    return AuthService(db, s, NotificationService(db, st.email_backend), st.cipher)


def wallet_service(db: Session = Depends(get_db), s: Settings = Depends(get_settings)) -> WalletService:
    return WalletService(db, s)


def deposit_service(request: Request, db: Session = Depends(get_db), s: Settings = Depends(get_settings)):
    return DepositService(db, s, request.app.state.payment_gateways)


def withdrawal_service(request: Request, db: Session = Depends(get_db), s: Settings = Depends(get_settings)):
    return WithdrawalService(db, s, request.app.state.payment_gateways, request.app.state.cipher)


def payment_service(db: Session = Depends(get_db), s: Settings = Depends(get_settings)) -> PaymentService:
    return PaymentService(db, s)


def webhook_service(request: Request, db: Session = Depends(get_db), s: Settings = Depends(get_settings)):
    return WebhookService(db, s, request.app.state.payment_gateways, request.app.state.cipher)


def identity_service(request: Request, db: Session = Depends(get_db), s: Settings = Depends(get_settings)):
    st = request.app.state
    return IdentityService(db, s, st.identity_provider, st.identity_store, st.cipher)


def review_service(request: Request, db: Session = Depends(get_db), s: Settings = Depends(get_settings)):
    return ReviewService(db, s, request.app.state.identity_store)
