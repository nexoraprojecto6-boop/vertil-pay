"""Enumerações e constantes partilhadas por todo o backend."""
from enum import StrEnum


class RoleName(StrEnum):
    USER = "USER"
    OPERATOR = "OPERATOR"
    ADMIN = "ADMIN"


class AccountStatus(StrEnum):
    PENDING_VERIFICATION = "PENDING_VERIFICATION"  # email por confirmar
    ACTIVE = "ACTIVE"
    SUSPENDED = "SUSPENDED"
    CLOSED = "CLOSED"


class IdentityStatus(StrEnum):
    NOT_STARTED = "NOT_STARTED"
    PENDING = "PENDING"
    PROCESSING = "PROCESSING"
    VERIFIED = "VERIFIED"
    REJECTED = "REJECTED"
    NEEDS_REVIEW = "NEEDS_REVIEW"
    EXPIRED = "EXPIRED"


class DocumentType(StrEnum):
    ANGOLA_BI = "ANGOLA_BI"
    PASSPORT = "PASSPORT"
    OTHER = "OTHER"


class IdentityArtifactKind(StrEnum):
    DOCUMENT_FRONT = "DOCUMENT_FRONT"
    DOCUMENT_BACK = "DOCUMENT_BACK"
    SELFIE = "SELFIE"
    LIVENESS = "LIVENESS"


class ReviewDecision(StrEnum):
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class WalletStatus(StrEnum):
    ACTIVE = "ACTIVE"
    FROZEN = "FROZEN"
    CLOSED = "CLOSED"


class LedgerAccountType(StrEnum):
    ASSET = "ASSET"  # saldo normal a débito
    LIABILITY = "LIABILITY"  # saldo normal a crédito


class LedgerAccountKind(StrEnum):
    PLATFORM_FEES = "PLATFORM_FEES"
    WALLET_AVAILABLE = "WALLET_AVAILABLE"
    WALLET_RESERVED = "WALLET_RESERVED"
    PROVIDER_CLEARING = "PROVIDER_CLEARING"


class EntryDirection(StrEnum):
    DEBIT = "DEBIT"
    CREDIT = "CREDIT"


class LedgerTxType(StrEnum):
    P2P_ESCROW_HOLD = "P2P_ESCROW_HOLD"
    P2P_ESCROW_RELEASE = "P2P_ESCROW_RELEASE"
    P2P_SETTLEMENT = "P2P_SETTLEMENT"
    DEPOSIT = "DEPOSIT"
    WITHDRAWAL_RESERVE = "WITHDRAWAL_RESERVE"
    WITHDRAWAL_SETTLE = "WITHDRAWAL_SETTLE"
    WITHDRAWAL_RELEASE = "WITHDRAWAL_RELEASE"
    PAYMENT = "PAYMENT"
    REVERSAL = "REVERSAL"


class DepositStatus(StrEnum):
    PENDING = "PENDING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    EXPIRED = "EXPIRED"


class WithdrawalStatus(StrEnum):
    PENDING_REVIEW = "PENDING_REVIEW"
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"


class PaymentStatus(StrEnum):
    PENDING_REVIEW = "PENDING_REVIEW"
    COMPLETED = "COMPLETED"
    REJECTED = "REJECTED"
    FAILED = "FAILED"
    REVERSED = "REVERSED"


class FinancialTxType(StrEnum):
    DEPOSIT = "DEPOSIT"
    WITHDRAWAL = "WITHDRAWAL"
    PAYMENT_SENT = "PAYMENT_SENT"
    PAYMENT_RECEIVED = "PAYMENT_RECEIVED"


class FraudDecision(StrEnum):
    ALLOW = "ALLOW"
    REVIEW = "REVIEW"
    HOLD = "HOLD"  # suspensão TEMPORÁRIA até revisão humana (nunca bloqueio definitivo)


class FraudAlertStatus(StrEnum):
    OPEN = "OPEN"
    RESOLVED = "RESOLVED"
    CONTESTED = "CONTESTED"


class WebhookStatus(StrEnum):
    RECEIVED = "RECEIVED"
    PROCESSED = "PROCESSED"
    FAILED = "FAILED"
    IGNORED = "IGNORED"


class OneTimeTokenPurpose(StrEnum):
    EMAIL_VERIFICATION = "EMAIL_VERIFICATION"
    PASSWORD_RESET = "PASSWORD_RESET"


MONEY_QUANTUM = "0.01"
