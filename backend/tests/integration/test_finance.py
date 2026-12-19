import threading
import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient

from app.core.constants import RoleName
from tests.conftest import make_iban

D = Decimal
OLD = datetime.now(UTC) - timedelta(days=5)


def idem(headers):
    return {**headers, "Idempotency-Key": uuid.uuid4().hex}


def aged_verified(h, email, name="Maria Silva"):
    headers = h.verified_user(email, name)
    h.set_user(email, created_at=OLD)  # evita a regra NEW_ACCOUNT nos testes de fluxo normal
    return headers


def withdraw(h, headers, amount="20000.00", key=None, iban=None):
    w = h.wallet(headers)
    return h.client.post("/api/v1/withdrawals", headers={**headers, "Idempotency-Key": key or uuid.uuid4().hex},
                         json={"wallet_id": w["id"], "amount": amount, "iban": iban or make_iban(),
                               "holder_name": "Maria Silva"})


# ------------------------------------------------------------------ depósitos
def test_deposit_confirmed_by_signed_webhook_credits_wallet_once(h):
    headers = h.verified_user()
    w = h.wallet(headers)
    dep = h.fund(headers, "5000.00", w)
    assert h.balance(headers, w["id"]) == (D("5000.00"), D("0"))
    # webhook repetido (mesmo event_id) não credita duas vezes
    ev = {"event_id": "evt-1", "type": "deposit.completed", "reference": dep["reference"], "amount": "5000.00",
          "currency": "AOA"}
    assert h.webhook(ev).json()["status"] == "already_processed"
    assert h.webhook(ev).json()["status"] == "duplicate"
    assert h.balance(headers, w["id"])[0] == D("5000.00")
    assert h.client.get(f"/api/v1/deposits/{dep['id']}", headers=headers).json()["status"] == "COMPLETED"


def test_deposit_idempotency_key(h):
    headers = h.verified_user()
    w = h.wallet(headers)
    key = {**headers, "Idempotency-Key": "same-key-12345"}
    r1 = h.client.post("/api/v1/deposits", headers=key, json={"wallet_id": w["id"], "amount": "1000.00"})
    r2 = h.client.post("/api/v1/deposits", headers=key, json={"wallet_id": w["id"], "amount": "1000.00"})
    assert r1.status_code == 201 and r2.status_code == 200 and r1.json()["id"] == r2.json()["id"]
    r3 = h.client.post("/api/v1/deposits", headers=key, json={"wallet_id": w["id"], "amount": "2000.00"})
    assert r3.status_code == 409 and r3.json()["error"]["code"] == "IDEMPOTENCY_KEY_REUSED"
    assert h.client.post("/api/v1/deposits", headers=headers, json={"wallet_id": w["id"], "amount": "1000.00"}
                         ).json()["error"]["code"] == "IDEMPOTENCY_KEY_REQUIRED"


def test_deposit_limits_and_validation(h):
    headers = h.verified_user()
    w = h.wallet(headers)
    for amount in ("1.00", "999999999.00"):
        r = h.client.post("/api/v1/deposits", headers=idem(headers), json={"wallet_id": w["id"], "amount": amount})
        assert r.status_code == 422
    for amount in ("-5", "0", "abc", "10.123"):
        assert h.client.post("/api/v1/deposits", headers=idem(headers),
                             json={"wallet_id": w["id"], "amount": amount}).status_code == 422


def test_webhook_amount_mismatch_does_not_credit(h):
    headers = h.verified_user()
    w = h.wallet(headers)
    r = h.client.post("/api/v1/deposits", headers=idem(headers), json={"wallet_id": w["id"], "amount": "1000.00"}).json()
    res = h.webhook({"event_id": "e-mm", "type": "deposit.completed", "reference": r["reference"], "amount": "9999.00",
                     "currency": "AOA"})
    assert res.json()["status"] == "amount_mismatch"
    assert h.balance(headers, w["id"])[0] == D("0")


def test_expire_pending_deposits(h, app, db):
    from app.finance.deposits.service import DepositService
    headers = h.verified_user()
    w = h.wallet(headers)
    h.client.post("/api/v1/deposits", headers=idem(headers), json={"wallet_id": w["id"], "amount": "1000.00"})
    svc = DepositService(db, app.state.settings, app.state.payment_gateways)
    assert svc.expire_pending(datetime.now(UTC) + timedelta(days=2)) == 1


# ------------------------------------------------------------------ levantamentos
def test_withdrawal_requires_verified_identity(h):
    headers, _ = h.signup()
    h.fund(headers, "10000.00")
    assert withdraw(h, headers).json()["error"]["code"] == "IDENTITY_REQUIRED"


def test_withdrawal_auto_flow_reserve_then_settle(h):
    headers = aged_verified(h, "w1@example.com")
    w = h.wallet(headers)
    h.fund(headers, "100000.00", w)
    r = withdraw(h, headers, "20000.00")
    assert r.status_code == 201 and r.json()["status"] == "PROCESSING"
    assert "*" in r.json()["destination_masked"] and "iban" not in r.text.lower().replace("destination", "")
    assert h.balance(headers, w["id"]) == (D("80000.00"), D("20000.00"))
    ev = {"event_id": "p-1", "type": "payout.completed", "reference": r.json()["reference"]}
    assert h.webhook(ev).json()["status"] == "processed"
    assert h.balance(headers, w["id"]) == (D("80000.00"), D("0.00"))
    assert h.client.get(f"/api/v1/withdrawals/{r.json()['id']}", headers=headers).json()["status"] == "COMPLETED"
    admin = h.staff("adm@example.com", RoleName.ADMIN)
    assert h.client.post("/api/v1/admin/reconciliation/run", headers=admin).json()["ok"] is True


def test_withdrawal_payout_failed_releases_funds(h):
    headers = aged_verified(h, "w2@example.com")
    w = h.wallet(headers)
    h.fund(headers, "50000.00", w)
    r = withdraw(h, headers, "10000.00").json()
    assert h.webhook({"event_id": "pf-1", "type": "payout.failed", "reference": r["reference"]}).json()["status"] == "processed"
    assert h.balance(headers, w["id"]) == (D("50000.00"), D("0.00"))


def test_withdrawal_idempotency_reserves_once(h):
    headers = aged_verified(h, "w3@example.com")
    w = h.wallet(headers)
    h.fund(headers, "50000.00", w)
    iban = make_iban()
    r1, r2 = withdraw(h, headers, "10000.00", "idem-key-0001", iban), withdraw(h, headers, "10000.00", "idem-key-0001", iban)
    assert r1.status_code == 201 and r2.status_code == 200 and r1.json()["id"] == r2.json()["id"]
    assert h.balance(headers, w["id"])[1] == D("10000.00")


def test_withdrawal_validations(h):
    headers = aged_verified(h, "w4@example.com")
    h.fund(headers, "10000.00")
    assert withdraw(h, headers, "999999.00").json()["error"]["code"] == "INSUFFICIENT_FUNDS"
    assert withdraw(h, headers, "1000.00", iban="AO00INVALID000000000000").json()["error"]["code"] == "INVALID_DESTINATION"
    assert withdraw(h, headers, "1.00").json()["error"]["code"] == "AMOUNT_OUT_OF_LIMITS"


def test_withdrawal_provider_rejection_and_outage(h, app):
    gw = app.state.payment_gateways["mock"]
    gw.sleep = lambda _: None
    headers = aged_verified(h, "w5@example.com")
    w = h.wallet(headers)
    h.fund(headers, "50000.00", w)
    gw.provider.fail_payout = "rejected"
    r = withdraw(h, headers, "10000.00")
    assert r.status_code == 201 and r.json()["status"] == "FAILED"
    assert h.balance(headers, w["id"]) == (D("50000.00"), D("0.00"))
    gw.provider.fail_payout = "transient"
    assert withdraw(h, headers, "10000.00").status_code == 503
    assert h.balance(headers, w["id"]) == (D("50000.00"), D("0.00"))  # nada ficou reservado


def test_new_account_withdrawal_held_then_operator_approves_or_rejects(h):
    headers = h.verified_user("w6@example.com")  # conta nova => NEW_ACCOUNT + NEW_DESTINATION => revisão
    w = h.wallet(headers)
    h.fund(headers, "50000.00", w)
    held = withdraw(h, headers, "10000.00").json()
    assert held["status"] == "PENDING_REVIEW"
    assert h.balance(headers, w["id"]) == (D("40000.00"), D("10000.00"))
    op = h.staff("op@example.com")
    assert h.client.get("/api/v1/admin/fraud-alerts", headers=op).json()["total"] == 1
    ok = h.client.post(f"/api/v1/admin/withdrawals/{held['id']}/approve", headers=op)
    assert ok.json()["status"] == "PROCESSING"
    second = withdraw(h, headers, "5000.00").json()
    rej = h.client.post(f"/api/v1/admin/withdrawals/{second['id']}/reject", headers=op, json={"reason": "suspeito"})
    assert rej.json()["status"] == "REJECTED"
    assert h.balance(headers, w["id"]) == (D("40000.00"), D("10000.00"))
    c1 = h.client.post(f"/api/v1/withdrawals/{second['id']}/contest", headers=headers, json={"reason": "fui eu"})
    assert c1.status_code == 200 and c1.json()["contested_at"]
    assert h.client.post(f"/api/v1/withdrawals/{second['id']}/contest", headers=headers,
                         json={"reason": "outra vez"}).status_code == 409


def test_user_can_cancel_pending_withdrawal(h):
    headers = h.verified_user("w7@example.com")
    w = h.wallet(headers)
    h.fund(headers, "50000.00", w)
    held = withdraw(h, headers, "10000.00").json()
    assert h.client.post(f"/api/v1/withdrawals/{held['id']}/cancel", headers=headers).json()["status"] == "CANCELLED"
    assert h.balance(headers, w["id"]) == (D("50000.00"), D("0.00"))


def test_large_withdrawal_needs_approval_even_for_old_account(h):
    headers = aged_verified(h, "w8@example.com")
    h.fund(headers, "2000000.00")
    assert withdraw(h, headers, "1500000.00").json()["status"] == "PENDING_REVIEW"


# ------------------------------------------------------------------ pagamentos
def two_users(h):
    a = aged_verified(h, "pa@example.com", "Ana Costa")
    b = aged_verified(h, "pb@example.com", "Bruno Dias")
    return a, b, h.wallet(a), h.wallet(b)


def pay(h, headers, src, dst, amount="1000.00", key=None):
    return h.client.post("/api/v1/payments", headers={**headers, "Idempotency-Key": key or uuid.uuid4().hex},
                         json={"from_wallet_id": src, "to_wallet_id": dst, "amount": amount})


def test_payment_moves_funds_and_is_reversible(h):
    a, b, wa, wb = two_users(h)
    h.fund(a, "10000.00", wa)
    r = pay(h, a, wa["id"], wb["id"], "2500.00")
    assert r.status_code == 201 and r.json()["status"] == "COMPLETED"
    assert h.balance(a, wa["id"])[0] == D("7500.00") and h.balance(b, wb["id"])[0] == D("2500.00")
    txs = h.client.get("/api/v1/transactions?type=PAYMENT_RECEIVED", headers=b).json()
    assert txs["total"] == 1 and txs["items"][0]["amount"] == "2500.0000"
    op = h.staff("op@example.com")
    assert h.client.post(f"/api/v1/admin/payments/{r.json()['id']}/reverse", headers=op,
                         json={"reason": "erro"}).status_code == 403  # só administradores
    admin = h.staff("adm@example.com", RoleName.ADMIN)
    rev = h.client.post(f"/api/v1/admin/payments/{r.json()['id']}/reverse", headers=admin, json={"reason": "erro"})
    assert rev.json()["status"] == "REVERSED"
    assert h.balance(a, wa["id"])[0] == D("10000.00") and h.balance(b, wb["id"])[0] == D("0.00")
    assert h.client.post(f"/api/v1/admin/payments/{r.json()['id']}/reverse", headers=admin,
                         json={"reason": "outra vez"}).status_code == 409


def test_payment_rules(h):
    a, b, wa, wb = two_users(h)
    h.fund(a, "1000.00", wa)
    assert pay(h, a, wa["id"], wa["id"]).json()["error"]["code"] == "INVALID_RECIPIENT"
    assert pay(h, a, wa["id"], str(uuid.uuid4())).json()["error"]["code"] == "INVALID_RECIPIENT"
    assert pay(h, a, wa["id"], wb["id"], "5000.00").json()["error"]["code"] == "INSUFFICIENT_FUNDS"
    assert pay(h, b, wb["id"], wa["id"], "1.00").json()["error"]["code"] == "INSUFFICIENT_FUNDS"
    same = pay(h, a, wa["id"], wb["id"], "10.00", "payment-key-1")
    again = pay(h, a, wa["id"], wb["id"], "10.00", "payment-key-1")
    assert same.json()["id"] == again.json()["id"] and h.balance(a, wa["id"])[0] == D("990.00")


def test_velocity_rule_holds_payment_for_review(h):
    a, b, wa, wb = two_users(h)
    h.fund(a, "100000.00", wa)  # 1 operação
    for _ in range(4):
        assert pay(h, a, wa["id"], wb["id"], "100.00").json()["status"] == "COMPLETED"
    held = pay(h, a, wa["id"], wb["id"], "100.00").json()
    assert held["status"] == "PENDING_REVIEW"
    assert h.balance(a, wa["id"])[0] == D("99600.00")  # sem movimento enquanto em revisão
    op = h.staff("op@example.com")
    assert h.client.post(f"/api/v1/admin/payments/{held['id']}/approve", headers=op).json()["status"] == "COMPLETED"
    assert h.balance(a, wa["id"])[0] == D("99500.00")


def test_concurrent_payments_never_overdraw(h, app):
    a, b, wa, wb = two_users(h)
    h.fund(a, "100000.00", wa)
    results = []

    def attempt():
        c = TestClient(app)
        results.append(pay_with(c, a, wa["id"], wb["id"]).status_code)

    def pay_with(c, headers, src, dst):
        return c.post("/api/v1/payments", headers={**headers, "Idempotency-Key": uuid.uuid4().hex},
                      json={"from_wallet_id": src, "to_wallet_id": dst, "amount": "30000.00"})

    threads = [threading.Thread(target=attempt) for _ in range(8)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    available = h.balance(a, wa["id"])[0]
    received = h.balance(b, wb["id"])[0]
    assert available >= 0 and available + received == D("100000.00")
    assert received <= D("90000.00")  # no máximo 3 pagamentos de 30 000
    admin = h.staff("adm@example.com", RoleName.ADMIN)
    assert h.client.post("/api/v1/admin/reconciliation/run", headers=admin).json()["ok"] is True


def test_wallet_creation_rules(h):
    headers, _ = h.signup()
    assert h.client.post("/api/v1/wallets", headers=headers, json={"currency": "AOA"}).status_code == 409
    assert h.client.post("/api/v1/wallets", headers=headers, json={"currency": "USD"}).status_code == 201
    assert h.client.post("/api/v1/wallets", headers=headers, json={"currency": "XYZ"}).status_code == 422


def test_reconciliation_detects_tampering(h, db):
    from sqlalchemy import text
    headers = h.verified_user()
    h.fund(headers, "1000.00")
    db.execute(text("UPDATE ledger_entries SET amount = 1 WHERE direction = 'CREDIT'"))  # adulteração direta
    db.commit()
    admin = h.staff("adm@example.com", RoleName.ADMIN)
    run = h.client.post("/api/v1/admin/reconciliation/run", headers=admin).json()
    assert run["ok"] is False and any(d["check"] == "UNBALANCED_TRANSACTION" for d in run["discrepancies"])
