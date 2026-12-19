"""Envio de email. Backends: console (dev), memory (testes) e resend (API HTTP)."""
import json
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.system import Notification
from app.models.user import User

RESEND_URL = "https://api.resend.com/emails"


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


class ResendEmailBackend(EmailBackend):
    """Envia por API HTTP do Resend. Uma falha de envio nunca rebenta o pedido do utilizador."""

    def __init__(self, api_key: str, sender: str, timeout: float = 10.0):
        self.api_key, self.sender, self.timeout = api_key, sender, timeout

    def send(self, message: EmailMessage) -> None:
        payload = json.dumps({
            "from": self.sender,
            "to": [message.to],
            "subject": message.subject,
            "text": message.body,
        }).encode("utf-8")
        request = urllib.request.Request(
            RESEND_URL, data=payload, method="POST",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
                "User-Agent": "vertil-pay/1.0",  # sem User-Agent próprio o Resend/Cloudflare pode devolver 403
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                response.read()
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:300]
            print(f"[EMAIL-ERRO] resend status={exc.code} to={message.to} detalhe={detail}", file=sys.stderr)
        except Exception as exc:  # rede, timeout, DNS...
            print(f"[EMAIL-ERRO] resend falhou to={message.to}: {type(exc).__name__}", file=sys.stderr)


def build_email_backend(settings: Settings) -> EmailBackend:
    if settings.email_backend == "memory":
        return MemoryEmailBackend()
    if settings.email_backend == "console":
        return ConsoleEmailBackend()
    if settings.email_backend == "resend":
        if not settings.email_api_key:
            raise ValueError("EMAIL_API_KEY em falta para EMAIL_BACKEND=resend.")
        return ResendEmailBackend(settings.email_api_key, settings.email_from)
    raise ValueError(f"EMAIL_BACKEND '{settings.email_backend}' não suportado (use console, memory ou resend).")


class NotificationService:
    def __init__(self, db: Session, backend: EmailBackend):
        self.db, self.backend = db, backend

    def send_email(self, user: User, kind: str, subject: str, body: str) -> None:
        self.db.add(Notification(user_id=user.id, kind=kind, subject=subject))  # o corpo (tokens) não é guardado
        self.backend.send(EmailMessage(to=user.email, subject=subject, body=body))
