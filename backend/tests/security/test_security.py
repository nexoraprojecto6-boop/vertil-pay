import json
import uuid

import jwt
import pytest
from fastapi.testclient import TestClient

from app.core.constants import RoleName
from app.integrations.mock_provider import sign_mock_webhook
from tests.conftest import PASSWORD, build_app, make_iban, png_bytes

PROTECTED = [("get", "/api/v1/users/me"), ("patch", "/api/v1/users/me"), ("get", "/api/v1/wallets"),
             ("post", "/api/v1/wallets"), ("post", "/api/v1/deposits"), ("get", "/api/v1/deposits"),
             ("post", "/api/v1/withdrawals"), ("post", "/api/v1/payments"), ("get", "/api/v1/transactions"),
             ("post", "/api/v1/identity/consent"), ("post", "/api/v1/identity/submit"),
             ("get", "/api/v1/admin/users"), ("get", "/api/v1/admin/audit-logs"),
             ("post", "/api/v1/admin/reconciliation/run"), ("get", "/api/v1/admin/fraud-alerts")]


@pytest.mark.parametrize("method,path", PROTECTED)
def test_private_routes_require_authentication(client, method, path):
    assert client.request(method.upper(), path, json={}).status_code == 401


@pytest.mark.parametrize("path", ["/api/v1/admin/users", "/api/v1/admin/audit-logs", "/api/v1/admin/fraud-alerts",
                                  "/api/v1/admin/identity/pending", "/api/v1/admin/withdrawals"])
def test_regular_user_has_no_admin_access(h, path):
    headers, _ = h.signup()
    assert h.client.get(path, headers=headers).status_code == 403


def test_operator_lacks_admin_only_permissions(h):
    op = h.staff("op@example.com")
    victim, _ = h.signup("v@example.com")
    vid = h.client.get("/api/v1/users/me", headers=victim).json()["id"]
    assert h.client.patch(f"/api/v1/admin/users/{vid}/role", headers=op, json={"role": "ADMIN"}).status_code == 403
    assert h.client.get("/api/v1/admin/audit-logs", headers=op).status_code == 403
    assert h.client.post("/api/v1/admin/reconciliation/run", headers=op).status_code == 403


def test_admin_cannot_change_own_role_and_suspension_revokes_sessions(h):
    admin = h.staff("adm@example.com", RoleName.ADMIN)
    my_id = h.client.get("/api/v1/users/me", headers=admin).json()["id"]
    assert h.client.patch(f"/api/v1/admin/users/{my_id}/role", headers=admin, json={"role": "USER"}).status_code == 403
    user, _ = h.signup("sus@example.com")
    uid = h.client.get("/api/v1/users/me", headers=user).json()["id"]
    r = h.client.patch(f"/api/v1/admin/users/{uid}/status", headers=admin,
                       json={"status": "SUSPENDED", "reason": "fraude"})
    assert r.status_code == 200
    assert h.client.get("/api/v1/users/me", headers=user).status_code == 401
    assert h.client.post("/api/v1/auth/login", json={"email": "sus@example.com", "password": PASSWORD}).status_code == 403


def test_idor_on_financial_resources(h):
    a = h.verified_user("ia@example.com")
    b = h.verified_user("ib@example.com")
    wa = h.wallet(a)
    dep = h.fund(a, "5000.00", wa)
    assert h.client.get(f"/api/v1/wallets/{wa['id']}", headers=b).status_code == 404
    assert h.client.get(f"/api/v1/deposits/{dep['id']}", headers=b).status_code == 404
    assert h.client.post("/api/v1/deposits", headers={**b, "Idempotency-Key": uuid.uuid4().hex},
                         json={"wallet_id": wa["id"], "amount": "1000.00"}).status_code == 404
    assert h.client.post("/api/v1/withdrawals", headers={**b, "Idempotency-Key": uuid.uuid4().hex},
                         json={"wallet_id": wa["id"], "amount": "1000.00", "iban": make_iban(),
                               "holder_name": "Ladrao"}).status_code == 404
    assert h.client.post("/api/v1/payments", headers={**b, "Idempotency-Key": uuid.uuid4().hex},
                         json={"from_wallet_id": wa["id"], "to_wallet_id": h.wallet(b)["id"],
                               "amount": "100.00"}).status_code == 404
    assert h.client.get("/api/v1/transactions", headers=b).json()["total"] == 0
    assert h.client.get(f"/api/v1/transactions?wallet_id={wa['id']}", headers=b).json()["total"] == 0


def test_forged_tokens_rejected(h, settings):
    headers, _ = h.signup()
    uid = h.client.get("/api/v1/users/me", headers=headers).json()["id"]
    forged = jwt.encode({"sub": uid, "sid": str(uuid.uuid4()), "jti": "x", "typ": "access", "iss": settings.jwt_issuer,
                         "aud": settings.jwt_audience, "iat": 1, "exp": 9999999999}, "wrong-secret-0123456789-0123456789",
                        algorithm="HS256")
    assert h.client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {forged}"}).status_code == 401
    unsigned = jwt.encode({"sub": uid}, key=None, algorithm="none")
    assert h.client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {unsigned}"}).status_code == 401
    # token com sessão inexistente (assinado com a chave certa)
    no_session = jwt.encode({"sub": uid, "sid": str(uuid.uuid4()), "jti": "x", "typ": "access", "iss": settings.jwt_issuer,
                             "aud": settings.jwt_audience, "iat": 1, "exp": 9999999999}, settings.secret_key, algorithm="HS256")
    assert h.client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {no_session}"}).status_code == 401


def test_webhook_authentication(h):
    body = json.dumps({"event_id": "x1", "type": "deposit.completed", "reference": "DEP-X", "amount": "1",
                       "currency": "AOA"}).encode()
    assert h.client.post("/api/v1/webhooks/mock", content=body).status_code == 401
    bad = sign_mock_webhook("outro-segredo-qualquer-123", body)
    assert h.client.post("/api/v1/webhooks/mock", content=body, headers=bad).status_code == 401
    old = sign_mock_webhook(h.app.state.settings.mock_webhook_secret, body, timestamp=1_000_000)
    assert h.client.post("/api/v1/webhooks/mock", content=body, headers=old).status_code == 401  # replay antigo
    good = sign_mock_webhook(h.app.state.settings.mock_webhook_secret, body)
    tampered = body.replace(b'"1"', b'"999"')
    assert h.client.post("/api/v1/webhooks/mock", content=tampered, headers=good).status_code == 401
    assert h.client.post("/api/v1/webhooks/unknown", content=body, headers=good).status_code == 404


def test_upload_attacks(h):
    headers, _ = h.signup()
    h.client.post("/api/v1/identity/consent", headers=headers, json={"accepted": True})
    for name, data in (("../../etc/passwd.png", b"root:x:0:0"), ("shell.php", b"<?php system($_GET[1]);"),
                       ("a.png", b"GIF89a" + b"0" * 100)):
        r = h.client.post("/api/v1/identity/documents", headers=headers, data={"kind": "SELFIE"},
                          files={"file": (name, data, "image/png")})
        assert r.status_code == 422
    big = b"\x89PNG\r\n\x1a\n" + b"0" * (6 * 1024 * 1024)
    assert h.client.post("/api/v1/identity/documents", headers=headers, data={"kind": "SELFIE"},
                         files={"file": ("big.png", big, "image/png")}).status_code in (413, 422)


def test_validation_unsupported_methods_and_body_limit(h):
    assert h.client.delete("/api/v1/auth/login").status_code == 405
    assert h.client.put("/api/v1/wallets").status_code == 405
    assert h.client.post("/api/v1/auth/login", content=b"x" * 2_000_000,
                         headers={"content-type": "application/json"}).status_code == 413
    assert h.client.post("/api/v1/auth/login", json={"email": "not-an-email", "password": "x"}).status_code == 422
    assert h.client.post("/api/v1/auth/login", json={"email": "a@b.co", "password": "x", "admin": True}).status_code == 422


def test_sql_injection_and_xss_payloads_are_inert(h):
    headers, _ = h.signup()
    r = h.client.get("/api/v1/admin/users", headers=h.staff("op@example.com"), params={"email": "' OR 1=1 --"})
    assert r.status_code == 200 and r.json()["total"] == 0
    r = h.client.patch("/api/v1/users/me", headers=headers, json={"full_name": "<script>alert(1)</script>"})
    assert r.status_code == 200  # guardado como texto; a API só devolve JSON (Content-Type application/json)
    assert r.headers["content-type"].startswith("application/json")
    assert h.client.get("/api/v1/transactions", headers=headers, params={"status": "x'; DROP TABLE users;--"}).status_code == 200


def test_security_headers_and_request_id(h):
    r = h.client.get("/api/v1/health", headers={"X-Request-ID": "<script>bad</script>"})
    assert r.headers["x-content-type-options"] == "nosniff" and r.headers["x-frame-options"] == "DENY"
    assert r.headers["cache-control"] == "no-store"
    assert "<script>" not in r.headers["x-request-id"]
    assert h.client.get("/api/v1/nope").json()["error"]["code"] == "NOT_FOUND"


def test_rate_limit_on_auth_endpoints(tmp_path):
    app = build_app(tmp_path, rate_limit_enabled=True, rate_limit_auth_requests=3)
    c = TestClient(app)
    codes = [c.post("/api/v1/auth/login", json={"email": "x@example.com", "password": "Wrong-pass1"}).status_code
             for _ in range(5)]
    assert codes[:3] == [401, 401, 401] and codes[3] == codes[4] == 429
    assert c.get("/api/v1/health").status_code == 200  # health não é limitado


def test_errors_do_not_leak_internals(h):
    r = h.client.post("/api/v1/auth/login", json={"email": "a@b.co"})
    assert r.status_code == 422 and "input" not in r.text  # não ecoa valores submetidos
    assert "Traceback" not in h.client.get("/api/v1/users/not-a-uuid").text
