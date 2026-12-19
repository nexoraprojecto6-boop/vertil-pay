"""Interface para fornecedores de verificação de identidade (OCR, comparação facial, liveness)."""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from app.core.constants import DocumentType, IdentityStatus


class IdentityProviderError(Exception):
    """Falha do fornecedor (indisponível, timeout, resposta inválida)."""


@dataclass
class IdentityRequest:
    user_reference: str
    document_type: DocumentType
    document_front: bytes
    document_back: bytes | None
    selfie: bytes
    liveness_media: bytes | None = None


@dataclass
class IdentityAnalysis:
    outcome: IdentityStatus  # VERIFIED | REJECTED | NEEDS_REVIEW
    provider_reference: str
    extracted: dict = field(default_factory=dict)  # full_name, document_number, document_expiry (ISO), date_of_birth
    face_match_score: float | None = None  # 0..1
    liveness_passed: bool | None = None
    reasons: list[str] = field(default_factory=list)


class IdentityProvider(ABC):
    name: str
    is_mock: bool = False

    @abstractmethod
    def analyze(self, request: IdentityRequest) -> IdentityAnalysis: ...
