"""Pagamentos internos entre carteiras VERTIL (mesma moeda). Não são transferências bancárias."""
import uuid
from datetime import UTC, datetime

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.antifraud.engine import AntifraudEngine
from app.antifraud.rules import RiskContext
from app.audit.service import record
from app.core.config import Settings
from app.core.constants import (AccountStatus, FinancialTxType, IdentityStatus, LedgerAccountKind, LedgerTxType,
                                PaymentStatus, WalletStatus)
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError, UnprocessableError
from app.core.money import q
from app.finance.idempotency import find_existing, hash_payload
from app.finance.ledger.service import LedgerService, credit, debit
from app.finance.wallets.service import WalletService
from app.models.finance import FinancialTransaction, Payment, Wallet
from app.models.user import User
from app.repositories.finance import add_history, set_fin_status


class PaymentService:
    def __init__(self, db: Session, settings: Settings):
        self.db, self.settings = db, settings
        self.ledger = LedgerService(db)
        self.antifraud = AntifraudEngine(db, settings)

    def create(self, user: User, *, payer_wallet_id: uuid.UUID, payee_wallet_id: uuid.UUID, amount,
               description: str | None, idempotency_key: str, ip: str | None = None) -> tuple[Payment, bool]:
        amount = q(amount)
        req_hash = hash_payload({"from": payer_wallet_id, "to": payee_wallet_id, "amount": amount,
                                 "description": description})
        existing = find_existing(self.db, Payment, Payment.payer_user_id, user.id, idempotency_key, req_hash)
        if existing:
            return existing, False
        if user.identity_status != IdentityStatus.VERIFIED:
            raise ForbiddenError("Verificação de identidade necessária para pagamentos.", code="IDENTITY_REQUIRED")
        payer = WalletService(self.db, self.settings).get_owned(user, payer_wallet_id, active_only=True)
        s = self.settings
        if not (s.payment_min <= amount <= s.payment_max):
            raise UnprocessableError("Montante fora dos limites de pagamento.", code="AMOUNT_OUT_OF_LIMITS")
        payee = self.db.get(Wallet, payee_wallet_id)
        payee_user = self.db.get(User, payee.user_id) if payee else None
        if (payee is None or payee.id == payer.id or payee.status != WalletStatus.ACTIVE
                or payee.currency != payer.currency or payee_user is None
                or payee_user.status != AccountStatus.ACTIVE):
            # Mensagem única para não revelar se a carteira existe (enumeração).
            raise UnprocessableError("Destinatário inválido.", code="INVALID_RECIPIENT")
        self.ledger.lock_wallets([payer.id, payee.id])
        available, _ = self.ledger.wallet_balances(payer.id)
        if available < amount:
            raise UnprocessableError("Saldo disponível insuficiente.", code="INSUFFICIENT_FUNDS")

        p = Payment(payer_user_id=user.id, payer_wallet_id=payer.id, payee_wallet_id=payee.id, amount=amount,
                    currency=payer.currency, status=PaymentStatus.PENDING_REVIEW, description=description,
                    reference="PAY-" + uuid.uuid4().hex[:20].upper(), idempotency_key=idempotency_key,
                    request_hash=req_hash)
        self.db.add(p)
        self.db.flush()
        self.db.add(FinancialTransaction(user_id=user.id, wallet_id=payer.id, type=FinancialTxType.PAYMENT_SENT,
                                         amount=amount, currency=payer.currency, status=p.status.value,
                                         reference_id=p.id, reference=p.reference, description=description))
        add_history(self.db, "payment", p.id, None, p.status.value, "created", user.id)
        ctx = RiskContext(user=user, operation="PAYMENT", amount=amount, currency=payer.currency,
                          now=datetime.now(UTC), persisted=True)
        assessment = self.antifraud.evaluate(ctx)
        self.antifraud.raise_alert(ctx, assessment, "payment", p.id)
        p.risk_score = assessment.score
        if assessment.decision.value == "ALLOW":
            self._execute(p, payee_user, actor_id=user.id)
        else:
            p.reason = assessment.summary  # fica em PENDING_REVIEW, sem movimentos no ledger
            record(self.db, action="payment.held_for_review", actor_id=user.id, entity_type="payment",
                   entity_id=p.id, ip=ip, details={"score": assessment.score})
        record(self.db, action="payment.created", actor_id=user.id, entity_type="payment", entity_id=p.id, ip=ip,
               details={"amount": str(amount), "currency": payer.currency})
        try:
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            existing = find_existing(self.db, Payment, Payment.payer_user_id, user.id, idempotency_key, req_hash)
            if existing:
                return existing, False
            raise
        return p, True

    def _execute(self, p: Payment, payee_user: User, actor_id: uuid.UUID | None) -> None:
        payer_acc = self.ledger.wallet_accounts(p.payer_wallet_id)[LedgerAccountKind.WALLET_AVAILABLE]
        payee_acc = self.ledger.wallet_accounts(p.payee_wallet_id)[LedgerAccountKind.WALLET_AVAILABLE]
        tx = self.ledger.post(reference=f"payment:{p.id}", tx_type=LedgerTxType.PAYMENT, currency=p.currency,
                              entries=[debit(payer_acc, p.amount), credit(payee_acc, p.amount)],
                              description=f"Pagamento {p.reference}")
        p.ledger_transaction_id = tx.id
        add_history(self.db, "payment", p.id, p.status.value, PaymentStatus.COMPLETED.value, "executed", actor_id)
        p.status = PaymentStatus.COMPLETED
        set_fin_status(self.db, FinancialTxType.PAYMENT_SENT, p.id, p.status.value, tx.id)
        self.db.add(FinancialTransaction(user_id=payee_user.id, wallet_id=p.payee_wallet_id,
                                         type=FinancialTxType.PAYMENT_RECEIVED, amount=p.amount,
                                         currency=p.currency, status=p.status.value, reference_id=p.id,
                                         reference=p.reference, description=p.description,
                                         ledger_transaction_id=tx.id))

    def _load(self, payment_id: uuid.UUID) -> Payment:
        p = self.db.get(Payment, payment_id)
        if p is None:
            raise NotFoundError("Pagamento não encontrado.")
        self.ledger.lock_wallets([p.payer_wallet_id, p.payee_wallet_id])
        self.db.refresh(p)
        return p

    def get_visible(self, user: User, payment_id: uuid.UUID) -> Payment:
        p = self.db.get(Payment, payment_id)
        if p is not None:
            payee = self.db.get(Wallet, p.payee_wallet_id)
            if p.payer_user_id == user.id or (payee and payee.user_id == user.id and p.status == PaymentStatus.COMPLETED):
                return p
        raise NotFoundError("Pagamento não encontrado.")

    def approve(self, reviewer: User, payment_id: uuid.UUID, ip: str | None = None) -> Payment:
        p = self._load(payment_id)
        if p.status != PaymentStatus.PENDING_REVIEW:
            raise ConflictError("Pagamento não está pendente de revisão.", code="INVALID_STATE")
        if p.payer_user_id == reviewer.id:
            raise ForbiddenError("Não pode aprovar os seus próprios pagamentos.", code="SELF_APPROVAL")
        p.reviewed_by = reviewer.id
        available, _ = self.ledger.wallet_balances(p.payer_wallet_id)
        if available < p.amount:
            add_history(self.db, "payment", p.id, p.status.value, PaymentStatus.FAILED.value,
                        "insufficient_funds_at_approval", reviewer.id)
            p.status, p.reason = PaymentStatus.FAILED, "INSUFFICIENT_FUNDS"
            set_fin_status(self.db, FinancialTxType.PAYMENT_SENT, p.id, p.status.value)
        else:
            payee = self.db.get(Wallet, p.payee_wallet_id)
            self._execute(p, self.db.get(User, payee.user_id), reviewer.id)
        record(self.db, action="payment.approved", actor_id=reviewer.id, entity_type="payment", entity_id=p.id, ip=ip)
        self.db.commit()
        return p

    def reject(self, reviewer: User, payment_id: uuid.UUID, reason: str, ip: str | None = None) -> Payment:
        p = self._load(payment_id)
        if p.status != PaymentStatus.PENDING_REVIEW:
            raise ConflictError("Pagamento não está pendente de revisão.", code="INVALID_STATE")
        add_history(self.db, "payment", p.id, p.status.value, PaymentStatus.REJECTED.value, reason, reviewer.id)
        p.status, p.reason, p.reviewed_by = PaymentStatus.REJECTED, reason, reviewer.id
        set_fin_status(self.db, FinancialTxType.PAYMENT_SENT, p.id, p.status.value)
        record(self.db, action="payment.rejected", actor_id=reviewer.id, entity_type="payment", entity_id=p.id, ip=ip,
               details={"reason": reason})
        self.db.commit()
        return p

    def reverse(self, admin: User, payment_id: uuid.UUID, reason: str, ip: str | None = None) -> Payment:
        p = self._load(payment_id)
        if p.status != PaymentStatus.COMPLETED:
            raise ConflictError("Só é possível reverter pagamentos concluídos.", code="INVALID_STATE")
        payee_available, _ = self.ledger.wallet_balances(p.payee_wallet_id)
        if payee_available < p.amount:
            raise ConflictError("O destinatário já não tem saldo para a reversão; é necessário um ajuste manual.",
                                code="REVERSAL_INSUFFICIENT_FUNDS")
        from app.models.finance import LedgerTransaction
        original = self.db.get(LedgerTransaction, p.ledger_transaction_id)
        rev = self.ledger.reverse(original, reference=f"payment:{p.id}:reversal", description=f"Reversão {p.reference}")
        p.reversal_ledger_transaction_id, p.reason = rev.id, reason
        add_history(self.db, "payment", p.id, p.status.value, PaymentStatus.REVERSED.value, reason, admin.id)
        p.status = PaymentStatus.REVERSED
        set_fin_status(self.db, FinancialTxType.PAYMENT_SENT, p.id, p.status.value)
        set_fin_status(self.db, FinancialTxType.PAYMENT_RECEIVED, p.id, p.status.value)
        record(self.db, action="payment.reversed", actor_id=admin.id, entity_type="payment", entity_id=p.id, ip=ip,
               details={"reason": reason})
        self.db.commit()
        return p
