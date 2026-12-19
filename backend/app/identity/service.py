"""VERTIL IDENTITY: consentimento, recolha cifrada, análise por fornecedor, retenção e expiração."""
import hashlib
import json
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit.service import record
from app.core.config import Settings
from app.core.constants import DocumentType, IdentityArtifactKind, IdentityStatus
from app.core.exceptions import ConflictError, NotFoundError, UnprocessableError
from app.core.security import Cipher
from app.identity.document.rules import names_match, parse_expiry
from app.identity.document.storage import EncryptedFileStore
from app.identity.document.validation import validate_image
from app.identity.facial.policy import face_flags
from app.identity.liveness.policy import liveness_flags
from app.identity.providers.base import IdentityProvider, IdentityProviderError, IdentityRequest
from app.models.identity import IdentityArtifact, IdentityVerification
from app.models.user import User

OPEN_STATES = (IdentityStatus.NOT_STARTED, IdentityStatus.PENDING, IdentityStatus.PROCESSING,
               IdentityStatus.NEEDS_REVIEW)


class IdentityService:
    def __init__(self, db: Session, settings: Settings, provider: IdentityProvider, store: EncryptedFileStore,
                 cipher: Cipher):
        self.db, self.settings, self.provider, self.store, self.cipher = db, settings, provider, store, cipher

    # ---------------------------------------------------------------- consulta
    def latest(self, user: User) -> IdentityVerification | None:
        return self.db.scalar(select(IdentityVerification).where(IdentityVerification.user_id == user.id)
                              .order_by(IdentityVerification.created_at.desc()).limit(1))

    # ---------------------------------------------------------------- consentimento
    def give_consent(self, user: User, accepted: bool, ip: str | None) -> IdentityVerification:
        if not accepted:
            raise UnprocessableError("É necessário aceitar o tratamento de dados biométricos.", code="CONSENT_REQUIRED")
        if user.identity_status == IdentityStatus.VERIFIED:
            raise ConflictError("Identidade já verificada.", code="ALREADY_VERIFIED")
        current = self.latest(user)
        if current and current.status in OPEN_STATES:
            return current
        now = datetime.now(UTC)
        v = IdentityVerification(user_id=user.id, status=IdentityStatus.NOT_STARTED, consent_at=now,
                                 consent_version=self.settings.identity_consent_version, provider=self.provider.name,
                                 data_delete_after=now + timedelta(days=self.settings.identity_retention_days))
        self.db.add(v)
        record(self.db, action="identity.consent_given", actor_id=user.id, entity_type="identity_verification",
               entity_id=v.id, ip=ip, details={"version": v.consent_version})
        self.db.commit()
        return v

    # ---------------------------------------------------------------- upload
    def upload(self, user: User, kind: IdentityArtifactKind, document_type: DocumentType | None, data: bytes,
               ip: str | None) -> IdentityArtifact:
        v = self._open_verification(user)
        if v.status not in (IdentityStatus.NOT_STARTED, IdentityStatus.PENDING):
            raise ConflictError("A verificação já foi submetida.", code="INVALID_STATE")
        content_type, _ = validate_image(data, self.settings)
        for old in [a for a in v.artifacts if a.kind == kind and a.purged_at is None]:
            self.store.delete(old.storage_key)
            self.db.delete(old)
        self.db.flush()
        art = IdentityArtifact(verification_id=v.id, kind=kind, storage_key=self.store.save(data),
                               content_type=content_type, size_bytes=len(data),
                               sha256=hashlib.sha256(data).hexdigest())
        self.db.add(art)
        if document_type and kind in (IdentityArtifactKind.DOCUMENT_FRONT, IdentityArtifactKind.DOCUMENT_BACK):
            v.document_type = document_type
        v.status = user.identity_status = IdentityStatus.PENDING
        record(self.db, action="identity.artifact_uploaded", actor_id=user.id, entity_type="identity_verification",
               entity_id=v.id, ip=ip, details={"kind": kind.value, "size": len(data)})
        self.db.commit()
        self.db.refresh(v)
        return art

    # ---------------------------------------------------------------- submissão
    def submit(self, user: User, ip: str | None) -> IdentityVerification:
        v = self._open_verification(user)
        if v.status != IdentityStatus.PENDING:
            raise ConflictError("Envie primeiro os documentos.", code="INVALID_STATE")
        arts = {a.kind: a for a in v.artifacts if a.purged_at is None}
        if IdentityArtifactKind.DOCUMENT_FRONT not in arts or IdentityArtifactKind.SELFIE not in arts:
            raise UnprocessableError("São necessários a frente do documento e uma selfie.", code="MISSING_ARTIFACTS")
        v.status = user.identity_status = IdentityStatus.PROCESSING
        v.submitted_at = datetime.now(UTC)
        self.db.flush()

        def load(kind):
            return self.store.read(arts[kind].storage_key) if kind in arts else None

        req = IdentityRequest(user_reference=str(user.id), document_type=v.document_type or DocumentType.OTHER,
                              document_front=load(IdentityArtifactKind.DOCUMENT_FRONT),
                              document_back=load(IdentityArtifactKind.DOCUMENT_BACK),
                              selfie=load(IdentityArtifactKind.SELFIE),
                              liveness_media=load(IdentityArtifactKind.LIVENESS))
        flags: list[str] = []
        status, reason = IdentityStatus.NEEDS_REVIEW, None
        try:
            analysis = self.provider.analyze(req)
        except IdentityProviderError:
            flags.append("PROVIDER_FAILURE")
            reason = "Falha do fornecedor; encaminhado para revisão manual."
        else:
            v.provider_reference = analysis.provider_reference
            arts[IdentityArtifactKind.DOCUMENT_FRONT].extracted_data_encrypted = self.cipher.encrypt_str(
                json.dumps(analysis.extracted))
            expiry = parse_expiry(analysis.extracted.get("document_expiry"))
            flags += face_flags(analysis.face_match_score) + liveness_flags(analysis.liveness_passed)
            if not names_match(user.full_name, analysis.extracted.get("full_name")):
                flags.append("NAME_MISMATCH")
            if expiry and expiry < datetime.now(UTC).date():
                status, reason = IdentityStatus.REJECTED, "Documento expirado."
            elif analysis.outcome == IdentityStatus.REJECTED:
                status, reason = IdentityStatus.REJECTED, "; ".join(analysis.reasons)[:255] or "Rejeitado pelo fornecedor."
            elif analysis.outcome == IdentityStatus.VERIFIED and not flags:
                status = IdentityStatus.VERIFIED
            else:
                reason = "; ".join(analysis.reasons)[:255] or "Revisão manual necessária."
        self._finalize(user, v, status, reason, flags)
        record(self.db, action="identity.submitted", actor_id=user.id, entity_type="identity_verification",
               entity_id=v.id, ip=ip, details={"result": status.value, "flags": flags})
        self.db.commit()
        return v

    def _finalize(self, user: User, v: IdentityVerification, status: IdentityStatus, reason: str | None,
                  flags: list[str]) -> None:
        now = datetime.now(UTC)
        v.status = user.identity_status = status
        v.reason, v.risk_flags = reason, flags
        if status in (IdentityStatus.VERIFIED, IdentityStatus.REJECTED):
            v.decided_at = now
            v.data_delete_after = now + timedelta(days=self.settings.identity_retention_days)
        if status == IdentityStatus.VERIFIED:
            v.valid_until = now + timedelta(days=self.settings.identity_validity_days)

    def _open_verification(self, user: User) -> IdentityVerification:
        v = self.latest(user)
        if v is None or v.status not in OPEN_STATES:
            raise ConflictError("Aceite primeiro o consentimento.", code="CONSENT_REQUIRED")
        return v

    # ---------------------------------------------------------------- política de retenção
    def purge_expired_data(self, now: datetime | None = None) -> int:
        now = now or datetime.now(UTC)
        rows = self.db.scalars(select(IdentityVerification).where(
            IdentityVerification.data_purged_at.is_(None), IdentityVerification.data_delete_after < now,
            IdentityVerification.status.not_in([IdentityStatus.PROCESSING, IdentityStatus.NEEDS_REVIEW]))).all()
        for v in rows:
            for art in v.artifacts:
                if art.purged_at is None:
                    self.store.delete(art.storage_key)
                    art.purged_at, art.extracted_data_encrypted = now, None
            v.data_purged_at = now
            record(self.db, action="identity.data_purged", entity_type="identity_verification", entity_id=v.id)
        self.db.commit()
        return len(rows)

    def expire_verifications(self, now: datetime | None = None) -> int:
        now = now or datetime.now(UTC)
        rows = self.db.scalars(select(IdentityVerification).where(
            IdentityVerification.status == IdentityStatus.VERIFIED, IdentityVerification.valid_until < now)).all()
        for v in rows:
            v.status = IdentityStatus.EXPIRED
            user = self.db.get(User, v.user_id)
            user.identity_status = IdentityStatus.EXPIRED
            record(self.db, action="identity.expired", entity_type="identity_verification", entity_id=v.id)
        self.db.commit()
        return len(rows)
