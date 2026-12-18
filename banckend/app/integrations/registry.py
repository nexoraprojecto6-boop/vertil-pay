"""Seleção de fornecedores a partir da configuração. Fornecedores reais: por implementar."""
from app.core.config import Settings
from app.integrations.base import PaymentProvider
from app.integrations.mock_provider import MockPaymentProvider
from app.integrations.resilience import ProviderGateway


def build_payment_providers(settings: Settings) -> dict[str, ProviderGateway]:
    providers: dict[str, PaymentProvider] = {}
    if settings.allow_mock_providers:
        providers["mock"] = MockPaymentProvider(settings.mock_webhook_secret, settings.webhook_tolerance_seconds)
    # Adaptadores reais (ex.: banco/operador) devem ser registados aqui quando existirem.
    if settings.payment_provider not in providers:
        raise ValueError(f"Fornecedor de pagamentos '{settings.payment_provider}' não está implementado.")
    return {name: ProviderGateway(p, retries=settings.provider_max_retries) for name, p in providers.items()}
