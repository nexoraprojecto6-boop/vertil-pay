import json
import re
import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.antifraud.engine import AntifraudEngine
from app.antifraud.rules import RiskContext
from app.audit.service import record
from app.core.config import Settings
from app.core.constants import (FinancialTxType, FraudAlertStatus, IdentityStatus, LedgerAccountKind, LedgerTxType,
                                WithdrawalStatus)
from app.core.exceptions import AppError, ConflictError, ForbiddenError, NotFoundError, UnprocessableError
from app.core.money import q
from app.core.security import Cipher, fingerprint
from app.finance.idempotency import find_existing, hash_payload
from app.finance.ledger.service import LedgerService, credit, debit
from app.finance.wallets.service import WalletService
from app.integrations.base import ProviderEvent
from app.integrations.resilience import ProviderGateway
from app.models.finance import FinancialTransaction, Withdrawal
from app.models.system import FraudAlert
from app.models.user import User
from app.repositories.finance import add_history, set_fin_status, sum_amount

_IBAN_RE = re.compile(r"^[A-Z]{2}\d{2}[A-Z0-9]{11,30}$")


def iban_is_valid(iban: str) -> bool:
    iban = iban.replace(" ", "").upper()
    if not _IBAN_RE.match(iban):
        return False
    rearranged = iban[4:] + iban[:4]
    return int("".join(str(int(c, 36)) for c in rearranged)) % 97 == 1


class WithdrawalService:
    def __init__(self, db: Session, settings: Settings, gateways: dict[str, ProviderGateway], cipher: Cipher):
        self.db, self.settings, self.gateways, self.cipher = db, settings, gateways, cipher
        self.ledger = LedgerService(db)
        self.antifraud = AntifraudEngine(db, settings)

    # ------------------------------------------------------------------ criação
    def create(self, user: User, *, wallet_id: uuid.UUID, amount, iban: str, holder_name: str,
               idempotency_key: str, ip: str | None = None) -> tuple[Withdrawal, bool]:
        amount = q(amount)
        iban = iban.replace(" ", "").upper()
        req_hash = hash_payload({"wallet_id": wallet_id, "amount": amount, "iban": iban, "holder": holder_name})
        existing = find_existing(self.db, Withdrawal, Withdrawal.user_id, user.id, idempotency_key, req_hash)
        if existing:
            return existing, False
        if user.identity_status != IdentityStatus.VERIFIED:
            raise ForbiddenError("Verificação de identidade necessária para levantamentos.",
                                 code="IDENTITY_REQUIRED")
        if not iban_is_valid(iban):
            raise UnprocessableError("IBAN inválido.", code="INVALID_DESTINATION")
        wallet = WalletService(self.db, self.settings).get_owned(user, wallet_id, active_only=True)
        s = self.settings
        if not (s.withdrawal_min <= amount <= s.withdrawal_max):
            raise UnprocessableError("Montante fora dos limites de levantamento.", code="AMOUNT_OUT_OF_LIMITS",
                                     details={"min": str(s.withdrawal_min), "max": str(s.withdrawal_max)})
        self.ledger.lock_wallets([wallet.id])  # serializa tudo o que segue para esta carteira
        today = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
        used = sum_amount(self.db, Withdrawal, Withdrawal.amount, Withdrawal.wallet_id == wallet.id,
                          Withdrawal.created_at >= today,
                          Withdrawal.status.in_([WithdrawalStatus.PENDING_REVIEW, WithdrawalStatus.PROCESSING,
                                                 WithdrawalStatus.COMPLETED]))
        if used + amount > s.withdrawal_daily_limit:
            raise UnprocessableError("Limite diário de levantamentos excedido.", code="DAILY_LIMIT_EXCEEDED")
        available, _ = self.ledger.wallet_balances(wallet.id)
        if available < amount:
            raise UnprocessableError("Saldo disponível insuficiente.", code="INSUFFICIENT_FUNDS")

        fp = fingerprint(s, iban)
        w = Withdrawal(user_id=user.id, wallet_id=wallet.id, amount=amount, currency=wallet.currency,
                       reference="WDR-" + uuid.uuid4().hex[:20].upper(), destination_type="BANK_ACCOUNT",
                       destination_encrypted=self.cipher.encrypt_str(json.dumps({"iban": iban, "holder_name": holder_name})),
                       destination_masked=f"{iban[:4]}****{iban[-4:]}", destination_fingerprint=fp,
                       idempotency_key=idempotency_key, request_hash=req_hash)
        self.db.add(w)
        self.db.flush()
        self._reserve(w)
        self.db.add(FinancialTransaction(user_id=user.id, wallet_id=wallet.id, type=FinancialTxType.WITHDRAWAL,
                                         amount=amount, currency=wallet.currency,
                                         status=WithdrawalStatus.PENDING_REVIEW.value, reference_id=w.id,
                                         reference=w.reference))
        add_history(self.db, "withdrawal", w.id, None, WithdrawalStatus.PENDING_REVIEW.value, "created", user.id)

        ctx = RiskContext(user=user, operation="WITHDRAWAL", amount=amount, currency=wallet.currency,
                          now=datetime.now(UTC), destination_fingerprint=fp, persisted=True)
        assessment = self.antifraud.evaluate(ctx)
        self.antifraud.raise_alert(ctx, assessment, "withdrawal", w.id)
        w.risk_score = assessment.score
        reasons = []
        if assessment.results:
            reasons.append(assessment.summary)
        if amount >= s.withdrawal_approval_threshold:
            reasons.append("APPROVAL_THRESHOLD: montante exige aprovação adicional")
        if assessment.decision.value != "ALLOW" or amount >= s.withdrawal_approval_threshold:
            w.review_reason = " | ".join(reasons)[:255]
            record(self.db, action="withdrawal.held_for_review", actor_id=user.id, entity_type="withdrawal",
                   entity_id=w.id, ip=ip, details={"score": assessment.score, "decision": assessment.decision.value})
        else:
            self._submit(w, actor_id=None)
        record(self.db, action="withdrawal.created", actor_id=user.id, entity_type="withdrawal", entity_id=w.id,
               ip=ip, details={"amount": str(amount), "currency": wallet.currency, "dest": w.destination_masked})
        try:
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            existing = find_existing(self.db, Withdrawal, Withdrawal.user_id, user.id, idempotency_key, req_hash)
            if existing:
                return existing, False
            raise
        return w, True

    # ------------------------------------------------------------------ revisão
    def _load_for_update(self, withdrawal_id: uuid.UUID) -> Withdrawal:
        w = self.db.get(Withdrawal, withdrawal_id)
        if w is None:
            raise NotFoundError("Levantamento não encontrado.")
        self.ledger.lock_wallets([w.wallet_id])
        self.db.refresh(w)
        return w

    def approve(self, reviewer: User, withdrawal_id: uuid.UUID, ip: str | None = None) -> Withdrawal:
        w = self._load_for_update(withdrawal_id)
        if w.status != WithdrawalStatus.PENDING_REVIEW:
            raise ConflictError("Levantamento não está pendente de revisão.", code="INVALID_STATE")
        if w.user_id == reviewer.id:
            raise ForbiddenError("Não pode aprovar os seus próprios levantamentos.", code="SELF_APPROVAL")
        w.reviewed_by, w.reviewed_at = reviewer.id, datetime.now(UTC)
        self._resolve_alerts(w.id, reviewer.id, "approved")
        self._submit(w, actor_id=reviewer.id)
        record(self.db, action="withdrawal.approved", actor_id=reviewer.id, entity_type="withdrawal",
               entity_id=w.id, ip=ip)
        self.db.commit()
        return w

    def reject(self, reviewer: User, withdrawal_id: uuid.UUID, reason: str, ip: str | None = None) -> Withdrawal:
        w = self._load_for_update(withdrawal_id)
        if w.status != WithdrawalStatus.PENDING_REVIEW:
            raise ConflictError("Levantamento não está pendente de revisão.", code="INVALID_STATE")
        w.reviewed_by, w.reviewed_at, w.rejection_reason = reviewer.id, datetime.now(UTC), reason
        self._release(w)
        self._transition(w, WithdrawalStatus.REJECTED, reason, reviewer.id)
        self._resolve_alerts(w.id, reviewer.id, "rejected: " + reason)
        record(self.db, action="withdrawal.rejected", actor_id=reviewer.id, entity_type="withdrawal",
               entity_id=w.id, ip=ip, details={"reason": reason})
        self.db.commit()
        return w

    def cancel(self, user: User, withdrawal_id: uuid.UUID, ip: str | None = None) -> Withdrawal:
        w = self.get_owned(user, withdrawal_id)
        w = self._load_for_update(w.id)
        if w.status != WithdrawalStatus.PENDING_REVIEW:
            raise ConflictError("Só é possível cancelar levantamentos pendentes de revisão.", code="INVALID_STATE")
        self._release(w)
        self._transition(w, WithdrawalStatus.CANCELLED, "cancelled_by_user", user.id)
        self._resolve_alerts(w.id, user.id, "cancelled by user")
        record(self.db, action="withdrawal.cancelled", actor_id=user.id, entity_type="withdrawal", entity_id=w.id, ip=ip)
        self.db.commit()
        return w

    def contest(self, user: User, withdrawal_id: uuid.UUID, reason: str, ip: str | None = None) -> Withdrawal:
        """Contestação de uma recusa: reabre o caso para revisão humana (não altera o estado financeiro)."""
        w = self.get_owned(user, withdrawal_id)
        if w.status != WithdrawalStatus.REJECTED:
            raise ConflictError("Só é possível contestar levantamentos recusados.", code="INVALID_STATE")
        if w.contested_at:
            raise ConflictError("Este levantamento já foi contestado.", code="ALREADY_CONTESTED")
        w.contested_at, w.contest_reason = datetime.now(UTC), reason
        for alert in self.db.scalars(select(FraudAlert).where(FraudAlert.entity_id == w.id)):
            alert.status = FraudAlertStatus.CONTESTED
        record(self.db, action="withdrawal.contested", actor_id=user.id, entity_type="withdrawal", entity_id=w.id,
               ip=ip)
        self.db.commit()
        return w

    def get_owned(self, user: User, withdrawal_id: uuid.UUID) -> Withdrawal:
        w = self.db.get(Withdrawal, withdrawal_id)
        if w is None or w.user_id != user.id:
            raise NotFoundError("Levantamento não encontrado.")
        return w

    # ------------------------------------------------------------------ eventos do fornecedor
    def handle_event(self, event: ProviderEvent) -> str:
        w = self.db.scalar(select(Withdrawal).where(Withdrawal.reference == event.reference))
        if w is None:
            return "unmatched"
        w = self._load_for_update(w.id)
        if event.type == "payout.completed":
            if w.status == WithdrawalStatus.COMPLETED:
                return "already_processed"
            if w.status != WithdrawalStatus.PROCESSING:
                return "ignored_state"
            acc = self.ledger.wallet_accounts(w.wallet_id)
            tx = self.ledger.post(reference=f"wd:{w.id}:settle", tx_type=LedgerTxType.WITHDRAWAL_SETTLE,
                                  currency=w.currency,
                                  entries=[debit(acc[LedgerAccountKind.WALLET_RESERVED], w.amount),
                                           credit(self.ledger.system_account(w.currency), w.amount)],
                                  description=f"Liquidação {w.reference}")
            w.completed_at = datetime.now(UTC)
            self._transition(w, WithdrawalStatus.COMPLETED, "provider_confirmed", None, tx.id)
            record(self.db, action="withdrawal.completed", entity_type="withdrawal", entity_id=w.id)
            return "processed"
        if event.type == "payout.failed":
            if w.status in (WithdrawalStatus.FAILED, WithdrawalStatus.COMPLETED):
                return "already_processed" if w.status == WithdrawalStatus.FAILED else "ignored_state"
            if w.status != WithdrawalStatus.PROCESSING:
                return "ignored_state"
            self._release(w)
            w.failure_reason = "provider_failed"
            self._transition(w, WithdrawalStatus.FAILED, "provider_failed", None)
            record(self.db, action="withdrawal.failed", entity_type="withdrawal", entity_id=w.id)
            return "processed"
        return "ignored_state"

    # ------------------------------------------------------------------ interno
    def _reserve(self, w: Withdrawal) -> None:
        acc = self.ledger.wallet_accounts(w.wallet_id)
        self.ledger.post(reference=f"wd:{w.id}:reserve", tx_type=LedgerTxType.WITHDRAWAL_RESERVE, currency=w.currency,
                         entries=[debit(acc[LedgerAccountKind.WALLET_AVAILABLE], w.amount),
                                  credit(acc[LedgerAccountKind.WALLET_RESERVED], w.amount)],
                         description=f"Reserva {w.reference}")

    def _release(self, w: Withdrawal) -> None:
        acc = self.ledger.wallet_accounts(w.wallet_id)
        self.ledger.post(reference=f"wd:{w.id}:release", tx_type=LedgerTxType.WITHDRAWAL_RELEASE, currency=w.currency,
                         entries=[debit(acc[LedgerAccountKind.WALLET_RESERVED], w.amount),
                                  credit(acc[LedgerAccountKind.WALLET_AVAILABLE], w.amount)],
                         description=f"Libertação {w.reference}")

    def _submit(self, w: Withdrawal, actor_id: uuid.UUID | None) -> None:
        gateway = self.gateways[self.settings.payment_provider]
        destination = json.loads(self.cipher.decrypt_str(w.destination_encrypted))
        try:
            result = gateway.create_payout(reference=w.reference, amount=w.amount, currency=w.currency,
                                           destination=destination)
        except UnprocessableError:  # recusado pelo fornecedor: devolve os fundos e regista a falha
            self._release(w)
            w.failure_reason = "provider_rejected"
            self._transition(w, WithdrawalStatus.FAILED, "provider_rejected", actor_id)
            return
        # AppError de indisponibilidade propaga-se: a transação é revertida e pode repetir-se.
        w.provider, w.provider_reference = gateway.name, result.provider_reference
        self._transition(w, WithdrawalStatus.PROCESSING, "submitted_to_provider", actor_id)

    def _transition(self, w: Withdrawal, new: WithdrawalStatus, reason: str, actor_id, ledger_tx_id=None) -> None:
        add_history(self.db, "withdrawal", w.id, w.status.value, new.value, reason, actor_id)
        w.status = new
        set_fin_status(self.db, FinancialTxType.WITHDRAWAL, w.id, new.value, ledger_tx_id)

    def _resolve_alerts(self, entity_id: uuid.UUID, actor_id: uuid.UUID, note: str) -> None:
        for alert in self.db.scalars(select(FraudAlert).where(FraudAlert.entity_id == entity_id,
                                                              FraudAlert.status == FraudAlertStatus.OPEN)):
            alert.status, alert.resolved_by, alert.resolution_note = FraudAlertStatus.RESOLVED, actor_id, note[:500]
