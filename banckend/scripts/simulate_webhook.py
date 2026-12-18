"""SANDBOX: simula a confirmação de um depósito pelo fornecedor MOCK (assina o webhook com HMAC).
Uso: python scripts/simulate_webhook.py <reference> <amount> [currency] [type]"""
import json
import os
import sys
import urllib.request
import uuid

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from app.integrations.mock_provider import sign_mock_webhook  # noqa: E402


def main() -> None:
    reference, amount = sys.argv[1], sys.argv[2]
    currency = sys.argv[3] if len(sys.argv) > 3 else "AOA"
    etype = sys.argv[4] if len(sys.argv) > 4 else "deposit.completed"
    base = os.environ.get("API_URL", "http://localhost:8000")
    body = json.dumps({"event_id": uuid.uuid4().hex, "type": etype, "reference": reference, "amount": amount,
                       "currency": currency}).encode()
    headers = sign_mock_webhook(os.environ["MOCK_WEBHOOK_SECRET"], body)
    req = urllib.request.Request(f"{base}/api/v1/webhooks/mock", data=body, headers=headers, method="POST")
    print(urllib.request.urlopen(req, timeout=10).read().decode())


if __name__ == "__main__":
    main()
