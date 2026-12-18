"""Interfaces comuns dos fornecedores. Nenhum fornecedor real foi selecionado: só existem adaptadores MOCK."""
from abc import ABC, abstractmethod
from collections.abc import Mapping
from dataclasses import dataclass, field
from decimal import Decimal


class ProviderError(Exception):
    """Erro base de fornecedor."""


class ProviderTransientError(ProviderError):
    """Falha temporária (timeout, 5xx): pode ser repetida."""


class ProviderRejectedError(ProviderError):
    """O fornecedor recusou o pedido (não repetir)."""


class InvalidWebhookSignature(ProviderError):
    pass


@dataclass
class DepositInstruction:
    provider_reference: str
    instructions: dict = field(default_factory=dict)


@dataclass
class PayoutResult:
    provider_reference: str


@dataclass
class ProviderEvent:
    event_id: str
    type: str  # deposit.completed | deposit.failed | payout.completed | payout.failed
    reference: str
    amount: Decimal | None
    currency: str | None
    provider_reference: str | None
    raw: dict


class PaymentProvider(ABC):
    name: str
    is_mock: bool = False

    @abstractmethod
    def create_deposit(self, *, reference: str, amount: Decimal, currency: str) -> DepositInstruction: ...

    @abstractmethod
    def create_payout(self, *, reference: str, amount: Decimal, currency: str, destination: dict) -> PayoutResult: ...

    @abstractmethod
    def verify_webhook(self, headers: Mapping[str, str], body: bytes) -> None:
        """Valida origem/assinatura/timestamp; levanta InvalidWebhookSignature."""

    @abstractmethod
    def parse_webhook(self, body: bytes) -> ProviderEvent: ...
