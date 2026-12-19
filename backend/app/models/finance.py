import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (CheckConstraint, ForeignKey, Index, Integer, JSON, Numeric, String, Text,
                        UniqueConstraint, Uuid, event)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.constants import (DepositStatus, EntryDirection, FinancialTxType, LedgerAccountKind,
                                LedgerAccountType, LedgerTxType, PaymentStatus, WalletStatus, WithdrawalStatus)
from app.database.base import Base
from app.database.types import UTCDateTime
from app.models.mixins import CreatedAt, Timestamps, UUIDPk, enum_type

MONEY = Numeric(20, 4)
CCY = String(8)  # "USDC" tem 4 letras (antes String(3))


class Wallet(Base, UUIDPk, Timestamps):
    __tablename__ = "wallets"
    __table_args__ = (UniqueConstraint("user_id", "currency", name="uq_wallets_user_currency"),)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id"), index=True, nullable=False)
    currency: Mapped[str] = mapped_column(CCY, nullable=False)
    status: Mapped[WalletStatus] = mapped_column(enum_type(WalletStatus), default=WalletStatus.ACTIVE, nullable=False)
    # Contador usado como bloqueio de linha para serializar lançamentos concorrentes. NÃO é um saldo.
    version: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class LedgerAccount(Base, UUIDPk, CreatedAt):
    __tablename__ = "ledger_accounts"
    code: Mapped[str] = mapped_column(String(96), unique=True, nullable=False)
    type: Mapped[LedgerAccountType] = mapped_column(enum_type(LedgerAccountType), nullable=False)
    kind: Mapped[LedgerAccountKind] = mapped_column(enum_type(LedgerAccountKind), nullable=False)
    currency: Mapped[str] = mapped_column(CCY, nullable=False)
    wallet_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("wallets.id"), index=True)


class LedgerTransaction(Base, UUIDPk, CreatedAt):
    __tablename__ = "ledger_transactions"
    reference: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)  # idempotência contabilística
    type: Mapped[LedgerTxType] = mapped_column(enum_type(LedgerTxType), nullable=False)
    currency: Mapped[str] = mapped_column(CCY, nullable=False)
    description: Mapped[str | None] = mapped_column(String(255))
    reverses_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("ledger_transactions.id"), unique=True)


class LedgerEntry(Base, UUIDPk, CreatedAt):
    __tablename__ = "ledger_entries"
    __table_args__ = (CheckConstraint("amount > 0", name="amount_positive"),
                      Index("ix_ledger_entries_account_created", "account_id", "created_at"))
    transaction_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("ledger_transactions.id"), index=True)
    account_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("ledger_accounts.id"), nullable=False)
    direction: Mapped[EntryDirection] = mapped_column(enum_type(EntryDirection), nullable=False)
    amount: Mapped[Decimal] = mapped_column(MONEY, nullable=False)


@event.listens_for(LedgerEntry, "before_update")
@event.listens_for(LedgerEntry, "before_delete")
@event.listens_for(LedgerTransaction, "before_update")
@event.listens_for(LedgerTransaction, "before_delete")
def _ledger_is_immutable(mapper, connection, target):  # noqa: ARG001
    raise RuntimeError("Registos do ledger são imutáveis; use lançamentos de reversão/ajuste.")


class Deposit(Base, UUIDPk, Timestamps):
    __tablename__ = "deposits"
    __table_args__ = (UniqueConstraint("user_id", "idempotency_key", name="uq_deposits_user_idem"),)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id"), index=True, nullable=False)
    wallet_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("wallets.id"), index=True, nullable=False)
    amount: Mapped[Decimal] = mapped_column(MONEY, nullable=False)
    currency: Mapped[str] = mapped_column(CCY, nullable=False)
    status: Mapped[DepositStatus] = mapped_column(enum_type(DepositStatus), default=DepositStatus.PENDING, nullable=False)
    reference: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    provider_reference: Mapped[str | None] = mapped_column(String(128))
    instructions: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    request_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    failure_reason: Mapped[str | None] = mapped_column(String(255))


class Withdrawal(Base, UUIDPk, Timestamps):
    __tablename__ = "withdrawals"
    __table_args__ = (UniqueConstraint("user_id", "idempotency_key", name="uq_withdrawals_user_idem"),)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id"), index=True, nullable=False)
    wallet_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("wallets.id"), index=True, nullable=False)
    amount: Mapped[Decimal] = mapped_column(MONEY, nullable=False)
    currency: Mapped[str] = mapped_column(CCY, nullable=False)
    status: Mapped[WithdrawalStatus] = mapped_column(enum_type(WithdrawalStatus),
                                                     default=WithdrawalStatus.PENDING_REVIEW, nullable=False)
    reference: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    destination_type: Mapped[str] = mapped_column(String(32), nullable=False)
    destination_encrypted: Mapped[str] = mapped_column(Text, nullable=False)
    destination_masked: Mapped[str] = mapped_column(String(64), nullable=False)
    destination_fingerprint: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    provider: Mapped[str | None] = mapped_column(String(32))
    provider_reference: Mapped[str | None] = mapped_column(String(128))
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    request_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    risk_score: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    review_reason: Mapped[str | None] = mapped_column(String(255))
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id"))
    reviewed_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    rejection_reason: Mapped[str | None] = mapped_column(String(255))
    contested_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    contest_reason: Mapped[str | None] = mapped_column(String(500))
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    failure_reason: Mapped[str | None] = mapped_column(String(255))


class Payment(Base, UUIDPk, Timestamps):
    __tablename__ = "payments"
    __table_args__ = (UniqueConstraint("payer_user_id", "idempotency_key", name="uq_payments_user_idem"),
                      CheckConstraint("payer_wallet_id != payee_wallet_id", name="no_self_payment"))
    payer_user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id"), index=True, nullable=False)
    payer_wallet_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("wallets.id"), index=True, nullable=False)
    payee_wallet_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("wallets.id"), index=True, nullable=False)
    amount: Mapped[Decimal] = mapped_column(MONEY, nullable=False)
    currency: Mapped[str] = mapped_column(CCY, nullable=False)
    status: Mapped[PaymentStatus] = mapped_column(enum_type(PaymentStatus), nullable=False)
    reference: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(String(140))
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    request_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    risk_score: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    ledger_transaction_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("ledger_transactions.id"))
    reversal_ledger_transaction_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("ledger_transactions.id"))
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id"))
    reason: Mapped[str | None] = mapped_column(String(255))


class FinancialTransaction(Base, UUIDPk, CreatedAt):
    """Vista de movimentos do utilizador (feed). A verdade contabilística é o ledger."""
    __tablename__ = "financial_transactions"
    __table_args__ = (Index("ix_fintx_wallet_created", "wallet_id", "created_at"),
                      UniqueConstraint("type", "reference_id", "wallet_id", name="uq_fintx_op_wallet"))
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id"), index=True, nullable=False)
    wallet_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("wallets.id"), nullable=False)
    type: Mapped[FinancialTxType] = mapped_column(enum_type(FinancialTxType), nullable=False)
    amount: Mapped[Decimal] = mapped_column(MONEY, nullable=False)
    currency: Mapped[str] = mapped_column(CCY, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    reference_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)  # id da operação de origem
    reference: Mapped[str] = mapped_column(String(64), nullable=False)
    description: Mapped[str | None] = mapped_column(String(140))
    ledger_transaction_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("ledger_transactions.id"))


class StatusHistory(Base, UUIDPk, CreatedAt):
    __tablename__ = "status_history"
    __table_args__ = (Index("ix_status_history_entity", "entity_type", "entity_id"),)
    entity_type: Mapped[str] = mapped_column(String(32), nullable=False)
    entity_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    from_status: Mapped[str | None] = mapped_column(String(32))
    to_status: Mapped[str] = mapped_column(String(32), nullable=False)
    reason: Mapped[str | None] = mapped_column(String(255))
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
