import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import Field, field_validator

from app.core.constants import (DepositStatus, FinancialTxType, PaymentStatus, WalletStatus, WithdrawalStatus)
from app.schemas.common import Money, ORMModel, StrictModel


class WalletCreateIn(StrictModel):
    currency: str = Field(pattern=r"^[A-Za-z]{3}$")


class WalletOut(ORMModel):
    id: uuid.UUID
    currency: str
    status: WalletStatus
    available_balance: Decimal
    reserved_balance: Decimal
    created_at: datetime


class DepositCreateIn(StrictModel):
    wallet_id: uuid.UUID
    amount: Money


class DepositOut(ORMModel):
    id: uuid.UUID
    wallet_id: uuid.UUID
    amount: Decimal
    currency: str
    status: DepositStatus
    reference: str
    provider: str
    instructions: dict
    expires_at: datetime
    completed_at: datetime | None
    created_at: datetime


class WithdrawalCreateIn(StrictModel):
    wallet_id: uuid.UUID
    amount: Money
    iban: str = Field(min_length=15, max_length=42)
    holder_name: str = Field(min_length=2, max_length=140)


class WithdrawalOut(ORMModel):
    id: uuid.UUID
    wallet_id: uuid.UUID
    amount: Decimal
    currency: str
    status: WithdrawalStatus
    reference: str
    destination_masked: str
    rejection_reason: str | None
    contested_at: datetime | None
    created_at: datetime
    completed_at: datetime | None


class ReasonIn(StrictModel):
    reason: str = Field(min_length=3, max_length=255)


class PaymentCreateIn(StrictModel):
    from_wallet_id: uuid.UUID
    to_wallet_id: uuid.UUID
    amount: Money
    description: str | None = Field(default=None, max_length=140)


class PaymentOut(ORMModel):
    id: uuid.UUID
    reference: str
    amount: Decimal
    currency: str
    status: PaymentStatus
    description: str | None
    created_at: datetime


class TransactionOut(ORMModel):
    id: uuid.UUID
    wallet_id: uuid.UUID
    type: FinancialTxType
    amount: Decimal
    currency: str
    status: str
    reference: str
    description: str | None
    created_at: datetime
