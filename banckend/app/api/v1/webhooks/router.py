from fastapi import APIRouter, Depends, Request

from app.api.deps import client_ip
from app.api.services_di import webhook_service
from app.finance.deposits.webhooks import WebhookService

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


@router.post("/{provider}")
async def receive(provider: str, request: Request, svc: WebhookService = Depends(webhook_service)):
    """Público por natureza, mas só aceita corpos com assinatura HMAC válida e timestamp recente."""
    body = await request.body()  # bytes originais: a assinatura é calculada sobre eles
    return svc.handle(provider, dict(request.headers), body, client_ip(request))
