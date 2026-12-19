"""Fornecedor de identidade MOCK. NÃO faz OCR, comparação facial nem liveness reais."""
import uuid

from app.core.constants import IdentityStatus
from app.identity.providers.base import IdentityAnalysis, IdentityProvider, IdentityProviderError, IdentityRequest


class MockIdentityProvider(IdentityProvider):
    name = "mock"
    is_mock = True

    def __init__(self):
        self.next_analysis: IdentityAnalysis | None = None  # controlado pelos testes
        self.fail = False

    def analyze(self, request: IdentityRequest) -> IdentityAnalysis:
        if self.fail:
            raise IdentityProviderError("mock: fornecedor indisponível")
        if self.next_analysis is not None:
            return self.next_analysis
        return IdentityAnalysis(outcome=IdentityStatus.NEEDS_REVIEW, provider_reference=f"mock-id-{uuid.uuid4().hex[:10]}",
                                reasons=["MOCK: nenhuma análise biométrica/OCR real foi efetuada"])
