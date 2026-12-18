"""Timeouts/retentativas com backoff e circuit breaker para chamadas a fornecedores."""
import threading
import time
from collections.abc import Callable
from decimal import Decimal
from typing import TypeVar

from app.core.exceptions import ProviderUnavailableError, UnprocessableError
from app.integrations.base import (DepositInstruction, PaymentProvider, PayoutResult, ProviderRejectedError,
                                   ProviderTransientError)

T = TypeVar("T")


class CircuitBreaker:
    def __init__(self, failure_threshold: int = 5, reset_timeout: float = 30.0, clock=time.monotonic):
        self.failure_threshold, self.reset_timeout, self.clock = failure_threshold, reset_timeout, clock
        self.failures = 0
        self.opened_at: float | None = None
        self._lock = threading.Lock()

    @property
    def is_open(self) -> bool:
        with self._lock:
            if self.opened_at is None:
                return False
            if self.clock() - self.opened_at >= self.reset_timeout:
                return False  # half-open: deixa passar uma tentativa
            return True

    def record_success(self) -> None:
        with self._lock:
            self.failures, self.opened_at = 0, None

    def record_failure(self) -> None:
        with self._lock:
            self.failures += 1
            if self.failures >= self.failure_threshold:
                self.opened_at = self.clock()


def call_with_retries(fn: Callable[[], T], *, retries: int, backoff: float = 0.2,
                      sleep: Callable[[float], None] = time.sleep) -> T:
    attempt = 0
    while True:
        try:
            return fn()
        except ProviderTransientError:
            if attempt >= retries:
                raise
            sleep(backoff * (2 ** attempt))
            attempt += 1


class ProviderGateway:
    """Envolve um PaymentProvider com circuit breaker + retentativas. A `reference` serve de chave de idempotência."""

    def __init__(self, provider: PaymentProvider, *, retries: int = 2, breaker: CircuitBreaker | None = None,
                 sleep: Callable[[float], None] = time.sleep):
        self.provider, self.retries, self.sleep = provider, retries, sleep
        self.breaker = breaker or CircuitBreaker()

    @property
    def name(self) -> str:
        return self.provider.name

    def _run(self, fn: Callable[[], T]) -> T:
        if self.breaker.is_open:
            raise ProviderUnavailableError("Fornecedor temporariamente indisponível.", code="PROVIDER_CIRCUIT_OPEN")
        try:
            result = call_with_retries(fn, retries=self.retries, sleep=self.sleep)
        except ProviderTransientError as exc:
            self.breaker.record_failure()
            raise ProviderUnavailableError("Fornecedor indisponível. Tente mais tarde.") from exc
        except ProviderRejectedError as exc:
            self.breaker.record_success()  # o fornecedor respondeu; não é falha de disponibilidade
            raise UnprocessableError("Operação recusada pelo fornecedor.", code="PROVIDER_REJECTED") from exc
        self.breaker.record_success()
        return result

    def create_deposit(self, *, reference: str, amount: Decimal, currency: str) -> DepositInstruction:
        return self._run(lambda: self.provider.create_deposit(reference=reference, amount=amount, currency=currency))

    def create_payout(self, *, reference: str, amount: Decimal, currency: str, destination: dict) -> PayoutResult:
        return self._run(lambda: self.provider.create_payout(reference=reference, amount=amount,
                                                             currency=currency, destination=destination))
