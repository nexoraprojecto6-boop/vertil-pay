"""Fornecedor de pagamentos MOCK/SANDBOX. SIMULAÇÃO: nenhum dinheiro real é movimentado."""
import hashlib
import hmac
import json
import time
import uuid
from collections.abc import Mapping
from decimal import Decimal

from app.integrations.base import (DepositInstruction, InvalidWebhookSignature, PaymentProvider, PayoutResult,
                                   ProviderEvent, ProviderRejectedError, ProviderTransientError)

SIGNATURE_HEADER = "x-vertil-signature"
TIMESTAMP_HEADER = "x-vertil-timestamp"


def sign_mock_webhook(secret: str, body: bytes, timestamp: int | None = None) -> dict[str, str]:
    ts = str(timestamp if timestamp is not None else int(time.time()))
    sig = hmac.new(secret.encode(), ts.encode() + b"." + body, hashlib.sha256).hexdigest()
    return {TIMESTAMP_HEADER: ts, SIGNATURE_HEADER: sig, "content-type": "application/json"}


class MockPaymentProvider(PaymentProvider):
    name = "mock"
    is_mock = True

    def __init__(self, webhook_secret: str, tolerance_seconds: int = 300):
        self.secret = webhook_secret
        self.tolerance = tolerance_seconds
        self.fail_payout: str | None = None  # "transient" | "rejected" (injeção de falhas em testes)
        self.fail_deposit: str | None = None
        self.calls: list[tuple[str, str]] = []

    def create_deposit(self, *, reference: str, amount: Decimal, currency: str) -> DepositInstruction:
        self.calls.append(("deposit", reference))
        self._maybe_fail(self.fail_deposit)
        return DepositInstruction(
            provider_reference=f"mock-dep-{uuid.uuid4().hex[:12]}",
            instructions={"provider": "MOCK", "simulated": True, "pay_reference": reference,
                          "note": "SIMULAÇÃO - nenhum pagamento real. Confirme via webhook assinado."})

    def create_payout(self, *, reference: str, amount: Decimal, currency: str, destination: dict) -> PayoutResult:
        self.calls.append(("payout", reference))
        self._maybe_fail(self.fail_payout)
        return PayoutResult(provider_reference=f"mock-pay-{uuid.uuid4().hex[:12]}")

    @staticmethod
    def _maybe_fail(mode: str | None) -> None:
        if mode == "transient":
            raise ProviderTransientError("mock: falha temporária")
        if mode == "rejected":
            raise ProviderRejectedError("mock: pedido recusado")

    def verify_webhook(self, headers: Mapping[str, str], body: bytes) -> None:
        h = {k.lower(): v for k, v in headers.items()}
        ts, sig = h.get(TIMESTAMP_HEADER), h.get(SIGNATURE_HEADER)
        if not ts or not sig or not ts.isdigit():
            raise InvalidWebhookSignature("cabeçalhos de assinatura em falta")
        if abs(time.time() - int(ts)) > self.tolerance:
            raise InvalidWebhookSignature("timestamp fora da tolerância (possível replay)")
        expected = hmac.new(self.secret.encode(), ts.encode() + b"." + body, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, sig):
            raise InvalidWebhookSignature("assinatura inválida")

    def parse_webhook(self, body: bytes) -> ProviderEvent:
        try:
            data = json.loads(body)
            amount = Decimal(str(data["amount"])) if data.get("amount") is not None else None
            return ProviderEvent(event_id=str(data["event_id"]), type=str(data["type"]),
                                 reference=str(data["reference"]), amount=amount, currency=data.get("currency"),
                                 provider_reference=data.get("provider_reference"), raw=data)
        except (KeyError, ValueError, TypeError, ArithmeticError) as exc:
            raise InvalidWebhookSignature("payload inválido") from exc
