"""Revisão manual de verificações (operadores/administradores)."""
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit.service import record
from app.core.config import Settings
from app.core.constants import IdentityStatus, ReviewDecision
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.identity.document.storage import EncryptedFileStore
from app.models.identity import IdentityArtifact, IdentityVerification, VerificationReview
from app.models.user import User


class ReviewService:
    def __init__(self, db: Session, settings: Settings, store: EncryptedFileStore):
        self.db, self.settings, self.store = db, settings, store

    def list_pending(self) -> list[IdentityVerification]:
        return list(self.db.scalars(select(IdentityVerification).where(
            IdentityVerification.status == IdentityStatus.NEEDS_REVIEW).order_by(IdentityVerification.created_at)))

    def decide(self, reviewer: User, verification_id: uuid.UUID, decision: ReviewDecision, reason: str,
               ip: str | None = None) -> IdentityVerification:
        v = self.db.get(IdentityVerification, verification_id)
        if v is None:
            raise NotFoundError("Verificação não encontrada.")
        if v.status != IdentityStatus.NEEDS_REVIEW:
            raise ConflictError("A verificação não está pendente de revisão.", code="INVALID_STATE")
        if v.user_id == reviewer.id:
            raise ForbiddenError("Não pode rever a sua própria verificação.", code="SELF_REVIEW")
        now = datetime.now(UTC)
        user = self.db.get(User, v.user_id)
        v.status = user.identity_status = (IdentityStatus.VERIFIED if decision == ReviewDecision.APPROVED
                                           else IdentityStatus.REJECTED)
        v.decided_at, v.reason = now, reason
        v.data_delete_after = now + timedelta(days=self.settings.identity_retention_days)
        if decision == ReviewDecision.APPROVED:
            v.valid_until = now + timedelta(days=self.settings.identity_validity_days)
        self.db.add(VerificationReview(verification_id=v.id, reviewer_id=reviewer.id, decision=decision, reason=reason))
        record(self.db, action="identity.reviewed", actor_id=reviewer.id, entity_type="identity_verification",
               entity_id=v.id, ip=ip, details={"decision": decision.value})
        self.db.commit()
        return v

    def read_artifact(self, reviewer: User, verification_id: uuid.UUID, artifact_id: uuid.UUID,
                      ip: str | None = None) -> tuple[bytes, str]:
        """Acesso a dados biométricos: apenas revisores e sempre auditado."""
        art = self.db.get(IdentityArtifact, artifact_id)
        if art is None or art.verification_id != verification_id or art.purged_at is not None:
            raise NotFoundError("Ficheiro não encontrado.")
        record(self.db, action="identity.artifact_accessed", actor_id=reviewer.id, entity_type="identity_document",
               entity_id=art.id, ip=ip)
        self.db.commit()
        return self.store.read(art.storage_key), art.content_type
