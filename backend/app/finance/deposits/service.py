import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.audit.service import record
from app.core.config import Settings
from app.core.constants import DepositStatus, FinancialTxType, LedgerTxType
from app.core.exceptions import NotFoundError, UnprocessableError
from app.core.money import q
from app.finance.idempotency import find_existing, hash_payload
from app.finance.ledger.service import LedgerService, credit, debit
from app.finance.wallets.service import WalletService
from app.integrations.base import ProviderEvent
from app.integrations.resilience import ProviderGateway
from app.models.finance import Deposit, FinancialTransaction
from app.models.user import User
from app.repositories.finance import add_history, set_fin_status


class DepositService:
    def __init__(self, db: Session, settings: Settings, gateways: dict[str, ProviderGateway]):
        self.db, self.settings, self.gateways = db, settings, gateways
        self.ledger = LedgerService(db)

    def create(self, user: User, *, wallet_id: uuid.UUID, amount, idempotency_key: str,
               ip: str | None = None) -> tuple[Deposit, bool]:
        amount = q(amount)
        req_hash = hash_payload({"wallet_id": wallet_id, "amount": amount})
        existing = find_existing(self.db, Deposit, Deposit.user_id, user.id, idempotency_key, req_hash)
        if existing:
            return existing, False
        wallet = WalletService(self.db, self.settings).get_owned(user, wallet_id, active_only=True)
        if not (self.settings.deposit_min <= amount <= self.settings.deposit_max):
            raise UnprocessableError("Montante fora dos limites de depósito.", code="AMOUNT_OUT_OF_LIMITS",
                                     details={"min": str(self.settings.deposit_min),
                                              "max": str(self.settings.deposit_max)})
        gateway = self.gateways[self.settings.payment_provider]
        dep = Deposit(user_id=user.id, wallet_id=wallet.id, amount=amount, currency=wallet.currency,
                      reference="DEP-" + uuid.uuid4().hex[:20].upper(), provider=gateway.name,
                      idempotency_key=idempotency_key, request_hash=req_hash,
                      expires_at=datetime.now(UTC) + timedelta(hours=self.settings.deposit_expiry_hours))
        self.db.add(dep)
        self.db.flush()
        result = gateway.create_deposit(reference=dep.reference, amount=amount, currency=wallet.currency)
        dep.provider_reference, dep.instructions = result.provider_reference, result.instructions
        self.db.add(FinancialTransaction(user_id=user.id, wallet_id=wallet.id, type=FinancialTxType.DEPOSIT,
                                         amount=amount, currency=wallet.currency, status=DepositStatus.PENDING.value,
                                         reference_id=dep.id, reference=dep.reference))
        add_history(self.db, "deposit", dep.id, None, DepositStatus.PENDING.value, "created", user.id)
        record(self.db, action="deposit.created", actor_id=user.id, entity_type="deposit", entity_id=dep.id, ip=ip,
               details={"amount": str(amount), "currency": wallet.currency, "provider": gateway.name})
        try:
            self.db.commit()
        except IntegrityError:  # pedido concorrente com a mesma chave
            self.db.rollback()
            existing = find_existing(self.db, Deposit, Deposit.user_id, user.id, idempotency_key, req_hash)
            if existing:
                return existing, False
            raise
        return dep, True

    def get_owned(self, user: User, deposit_id: uuid.UUID) -> Deposit:
        dep = self.db.get(Deposit, deposit_id)
        if dep is None or dep.user_id != user.id:
            raise NotFoundError("Depósito não encontrado.")
        return dep

    def handle_event(self, event: ProviderEvent) -> str:
        """Processa eventos deposit.* (já autenticados). Devolve o resultado para o registo do webhook."""
        dep = self.db.scalar(select(Deposit).where(Deposit.reference == event.reference))
        if dep is None:
            return "unmatched"
        if event.type == "deposit.failed":
            if dep.status != DepositStatus.PENDING:
                return "ignored_state"
            self._set_status(dep, DepositStatus.FAILED, "provider_failed")
            return "processed"
        if event.type != "deposit.completed":
            return "ignored_state"
        if dep.status == DepositStatus.COMPLETED:
            return "already_processed"
        if dep.status == DepositStatus.FAILED:
            return "ignored_state"
        if event.amount is None or q(event.amount) != dep.amount or event.currency != dep.currency:
            record(self.db, action="deposit.amount_mismatch", entity_type="deposit", entity_id=dep.id,
                   details={"expected": str(dep.amount), "received": str(event.amount)})
            return "amount_mismatch"
        # PENDING ou EXPIRED (o dinheiro chegou depois do prazo): credita.
        self.ledger.lock_wallets([dep.wallet_id])
        accounts = self.ledger.wallet_accounts(dep.wallet_id)
        from app.core.constants import LedgerAccountKind
        tx = self.ledger.post(reference=f"deposit:{dep.id}", tx_type=LedgerTxType.DEPOSIT, currency=dep.currency,
                              entries=[debit(self.ledger.system_account(dep.currency), dep.amount),
                                       credit(accounts[LedgerAccountKind.WALLET_AVAILABLE], dep.amount)],
                              description=f"Depósito {dep.reference}")
        dep.completed_at = datetime.now(UTC)
        self._set_status(dep, DepositStatus.COMPLETED, "provider_confirmed", tx.id)
        record(self.db, action="deposit.completed", entity_type="deposit", entity_id=dep.id,
               details={"amount": str(dep.amount), "currency": dep.currency})
        return "processed"

    def _set_status(self, dep: Deposit, new: DepositStatus, reason: str, ledger_tx_id=None) -> None:
        add_history(self.db, "deposit", dep.id, dep.status.value, new.value, reason)
        dep.status = new
        set_fin_status(self.db, FinancialTxType.DEPOSIT, dep.id, new.value, ledger_tx_id)

    def expire_pending(self, now: datetime | None = None) -> int:
        now = now or datetime.now(UTC)
        rows = self.db.scalars(select(Deposit).where(Deposit.status == DepositStatus.PENDING,
                                                     Deposit.expires_at < now)).all()
        for dep in rows:
            self._set_status(dep, DepositStatus.EXPIRED, "expired")
        self.db.commit()
        return len(rows)
