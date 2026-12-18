import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, Integer, JSON, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.constants import DocumentType, IdentityArtifactKind, IdentityStatus, ReviewDecision
from app.database.base import Base
from app.database.types import UTCDateTime
from app.models.mixins import CreatedAt, Timestamps, UUIDPk, enum_type


class IdentityVerification(Base, UUIDPk, Timestamps):
    __tablename__ = "identity_verifications"
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    status: Mapped[IdentityStatus] = mapped_column(enum_type(IdentityStatus), default=IdentityStatus.NOT_STARTED,
                                                   nullable=False)
    document_type: Mapped[DocumentType | None] = mapped_column(enum_type(DocumentType))
    provider: Mapped[str | None] = mapped_column(String(32))
    provider_reference: Mapped[str | None] = mapped_column(String(128))
    consent_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    consent_version: Mapped[str] = mapped_column(String(32), nullable=False)
    submitted_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    decided_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    valid_until: Mapped[datetime | None] = mapped_column(UTCDateTime)
    data_delete_after: Mapped[datetime | None] = mapped_column(UTCDateTime)  # política de retenção
    data_purged_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    reason: Mapped[str | None] = mapped_column(String(255))
    risk_flags: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    artifacts: Mapped[list["IdentityArtifact"]] = relationship(back_populates="verification", lazy="selectin",
                                                               cascade="all, delete-orphan")


class IdentityArtifact(Base, UUIDPk, CreatedAt):
    """Ficheiro cifrado (documento/selfie). Só metadados ficam na BD; o conteúdo está cifrado em disco."""
    __tablename__ = "identity_documents"
    verification_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("identity_verifications.id", ondelete="CASCADE"), index=True)
    kind: Mapped[IdentityArtifactKind] = mapped_column(enum_type(IdentityArtifactKind), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    content_type: Mapped[str] = mapped_column(String(64), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    extracted_data_encrypted: Mapped[str | None] = mapped_column(Text)
    purged_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    verification: Mapped[IdentityVerification] = relationship(back_populates="artifacts")


class VerificationReview(Base, UUIDPk, CreatedAt):
    __tablename__ = "verification_reviews"
    verification_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("identity_verifications.id", ondelete="CASCADE"), index=True)
    reviewer_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id"), nullable=False)
    decision: Mapped[ReviewDecision] = mapped_column(enum_type(ReviewDecision), nullable=False)
    reason: Mapped[str] = mapped_column(String(255), nullable=False)
