import uuid
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.audit.service import record
from app.core.config import Settings
from app.core.constants import WalletStatus
from app.core.exceptions import ConflictError, NotFoundError, UnprocessableError
from app.finance.ledger.service import LedgerService
from app.models.finance import Wallet
from app.models.user import User


class WalletService:
    def __init__(self, db: Session, settings: Settings):
        self.db, self.settings = db, settings
        self.ledger = LedgerService(db)

    def create_wallet(self, user: User, currency: str, ip: str | None = None) -> Wallet:
        currency = currency.upper()
        if currency not in self.settings.supported_currencies:
            raise UnprocessableError("Moeda não suportada.", code="UNSUPPORTED_CURRENCY")
        wallet = Wallet(user_id=user.id, currency=currency)
        try:
            with self.db.begin_nested():
                self.db.add(wallet)
                self.db.flush()
        except IntegrityError as exc:
            raise ConflictError("Já possui uma carteira nesta moeda.", code="WALLET_EXISTS") from exc
        self.ledger.create_wallet_accounts(wallet)
        record(self.db, action="wallet.created", actor_id=user.id, entity_type="wallet", entity_id=wallet.id, ip=ip,
               details={"currency": currency})
        self.db.commit()
        return wallet

    def get_owned(self, user: User, wallet_id: uuid.UUID, *, active_only: bool = False) -> Wallet:
        """Devolve 404 (não 403) quando a carteira é de outro utilizador: evita enumeração/IDOR."""
        wallet = self.db.get(Wallet, wallet_id)
        if wallet is None or wallet.user_id != user.id:
            raise NotFoundError("Carteira não encontrada.")
        if active_only and wallet.status != WalletStatus.ACTIVE:
            raise UnprocessableError("Carteira não está ativa.", code="WALLET_NOT_ACTIVE")
        return wallet

    def list_for_user(self, user: User) -> list[Wallet]:
        return list(self.db.scalars(select(Wallet).where(Wallet.user_id == user.id).order_by(Wallet.created_at)))

    def balances(self, wallet: Wallet) -> tuple[Decimal, Decimal]:
        return self.ledger.wallet_balances(wallet.id)
