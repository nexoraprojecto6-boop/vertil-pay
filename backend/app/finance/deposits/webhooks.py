"""Receção segura de webhooks de fornecedores: assinatura -> deduplicação -> processamento."""
from datetime import UTC, datetime
from collections.abc import Mapping

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.audit.service import record
from app.core.config import Settings
from app.core.constants import WebhookStatus
from app.core.exceptions import NotFoundError, UnauthorizedError
from app.core.security import Cipher
from app.finance.deposits.service import DepositService
from app.finance.withdrawals.service import WithdrawalService
from app.integrations.base import InvalidWebhookSignature
from app.integrations.resilience import ProviderGateway
from app.models.system import WebhookEvent


class WebhookService:
    def __init__(self, db: Session, settings: Settings, gateways: dict[str, ProviderGateway], cipher: Cipher):
        self.db, self.settings, self.gateways, self.cipher = db, settings, gateways, cipher

    def handle(self, provider_name: str, headers: Mapping[str, str], body: bytes, ip: str | None = None) -> dict:
        gateway = self.gateways.get(provider_name)
        if gateway is None:
            raise NotFoundError("Fornecedor desconhecido.")
        provider = gateway.provider
        try:
            provider.verify_webhook(headers, body)
            event = provider.parse_webhook(body)
        except InvalidWebhookSignature as exc:
            record(self.db, action="webhook.rejected", ip=ip, entity_type="provider", entity_id=provider_name,
                   details={"reason": str(exc)})
            self.db.commit()
            raise UnauthorizedError("Webhook inválido.", code="INVALID_WEBHOOK") from exc

        row = self.db.scalar(select(WebhookEvent).where(WebhookEvent.provider == provider_name,
                                                        WebhookEvent.event_id == event.event_id))
        if row is not None and row.status in (WebhookStatus.PROCESSED, WebhookStatus.IGNORED):
            return {"status": "duplicate"}
        if row is None:
            row = WebhookEvent(provider=provider_name, event_id=event.event_id, event_type=event.type,
                               payload=event.raw)
            try:
                with self.db.begin_nested():
                    self.db.add(row)
            except IntegrityError:
                return {"status": "duplicate"}  # corrida: outro pedido inseriu primeiro
        try:
            with self.db.begin_nested():  # savepoint: falha parcial não deixa lançamentos a meio
                if event.type.startswith("deposit."):
                    outcome = DepositService(self.db, self.settings, self.gateways).handle_event(event)
                elif event.type.startswith("payout."):
                    outcome = WithdrawalService(self.db, self.settings, self.gateways, self.cipher).handle_event(event)
                else:
                    outcome = "ignored_type"
        except Exception as exc:  # noqa: BLE001
            row.status, row.error = WebhookStatus.FAILED, type(exc).__name__
            self.db.commit()
            return {"status": "failed"}
        row.status = (WebhookStatus.PROCESSED if outcome in ("processed", "already_processed")
                      else WebhookStatus.IGNORED if outcome.startswith("ignored")
                      else WebhookStatus.FAILED)
        row.error = None if row.status != WebhookStatus.FAILED else outcome
        row.processed_at = datetime.now(UTC)
        self.db.commit()
        return {"status": outcome}
