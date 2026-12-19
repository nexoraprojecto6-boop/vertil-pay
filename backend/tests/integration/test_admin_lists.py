from app.core.constants import RoleName
from tests.integration.test_finance import aged_verified, pay, two_users, withdraw


def test_admin_withdrawal_list_exposes_risk_and_user(h):
    headers = h.verified_user("aw@example.com")  # conta nova => retenção para revisão
    h.fund(headers, "50000.00")
    withdraw(h, headers, "10000.00")
    op = h.staff("op@example.com")
    item = h.client.get("/api/v1/admin/withdrawals?status=PENDING_REVIEW", headers=op).json()["items"][0]
    assert item["risk_score"] >= 40 and item["user_id"] and item["review_reason"]
    assert "iban" not in item and "destination_encrypted" not in item


def test_admin_payments_list_requires_permission_and_shows_held(h):
    a, b, wa, wb = two_users(h)
    h.fund(a, "100000.00", wa)
    for _ in range(5):
        pay(h, a, wa["id"], wb["id"], "100.00")
    op = h.staff("op@example.com")
    res = h.client.get("/api/v1/admin/payments?status=PENDING_REVIEW", headers=op).json()
    assert res["total"] == 1 and res["items"][0]["risk_score"] >= 40
    assert h.client.get("/api/v1/admin/payments", headers=a).status_code == 403
