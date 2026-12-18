"""Envio de email. SMTP/fornecedor real: NÃO implementado (ver docs/DEPLOYMENT.md)."""
import sys
from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.system import Notification
from app.models.user import User


@dataclass
class EmailMessage:
    to: str
    subject: str
    body: str


class EmailBackend:
    def send(self, message: EmailMessage) -> None:  # pragma: no cover - interface
        raise NotImplementedError


class ConsoleEmailBackend(EmailBackend):
    """Apenas desenvolvimento: imprime a mensagem (inclui tokens) no stderr."""

    def send(self, message: EmailMessage) -> None:
        print(f"[DEV-EMAIL] to={message.to} subject={message.subject}\n{message.body}", file=sys.stderr)


@dataclass
class MemoryEmailBackend(EmailBackend):
    outbox: list[EmailMessage] = field(default_factory=list)

    def send(self, message: EmailMessage) -> None:
        self.outbox.append(message)


def build_email_backend(settings: Settings) -> EmailBackend:
    if settings.email_backend == "memory":
        return MemoryEmailBackend()
    if settings.email_backend == "console":
        return ConsoleEmailBackend()
    raise ValueError(f"EMAIL_BACKEND '{settings.email_backend}' não suportado (SMTP/fornecedor por implementar).")


class NotificationService:
    def __init__(self, db: Session, backend: EmailBackend):
        self.db, self.backend = db, backend

    def send_email(self, user: User, kind: str, subject: str, body: str) -> None:
        self.db.add(Notification(user_id=user.id, kind=kind, subject=subject))  # o corpo (tokens) não é guardado
        self.backend.send(EmailMessage(to=user.email, subject=subject, body=body))
