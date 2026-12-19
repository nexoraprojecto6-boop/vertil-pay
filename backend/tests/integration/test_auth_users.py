from datetime import UTC, datetime, timedelta

import jwt

from app.core.security import totp_code
from tests.conftest import PASSWORD, outbox_token


def test_register_is_generic_and_does_not_duplicate(h, db):
    r1, r2 = h.register("dup@example.com"), h.register("dup@example.com")
    assert r1.status_code == r2.status_code == 202 and r1.json() == r2.json()
    from sqlalchemy import func, select
    from app.models.user import User
    assert db.scalar(select(func.count()).select_from(User).where(User.email == "dup@example.com")) == 1


def test_weak_password_rejected(h):
    r = h.register("w@example.com", password="weak")
    assert r.status_code == 422 and r.json()["error"]["code"] == "WEAK_PASSWORD"


def test_login_requires_verified_email(h):
    h.register("nv@example.com")
    r = h.client.post("/api/v1/auth/login", json={"email": "nv@example.com", "password": PASSWORD})
    assert r.status_code == 403 and r.json()["error"]["code"] == "EMAIL_NOT_VERIFIED"


def test_login_errors_do_not_reveal_user_existence(h):
    h.signup("real@example.com")
    bad_pwd = h.client.post("/api/v1/auth/login", json={"email": "real@example.com", "password": "Wrong-pass1"})
    unknown = h.client.post("/api/v1/auth/login", json={"email": "ghost@example.com", "password": "Wrong-pass1"})
    assert bad_pwd.status_code == unknown.status_code == 401
    assert bad_pwd.json()["error"]["code"] == unknown.json()["error"]["code"] == "INVALID_CREDENTIALS"


def test_account_lockout_after_repeated_failures(h):
    h.signup("lock@example.com")
    for _ in range(5):
        h.client.post("/api/v1/auth/login", json={"email": "lock@example.com", "password": "Wrong-pass1"})
    r = h.client.post("/api/v1/auth/login", json={"email": "lock@example.com", "password": PASSWORD})
    assert r.status_code == 401  # bloqueada mesmo com a palavra-passe certa


def test_refresh_rotation_and_reuse_detection(h):
    _, tokens = h.signup("rt@example.com")
    r1 = h.client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert r1.status_code == 200
    new = r1.json()
    assert new["refresh_token"] != tokens["refresh_token"]
    reuse = h.client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert reuse.status_code == 401
    # a reutilização revoga a sessão inteira, incluindo o token novo
    assert h.client.post("/api/v1/auth/refresh", json={"refresh_token": new["refresh_token"]}).status_code == 401
    assert h.client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {new['access_token']}"}).status_code == 401


def test_logout_revokes_session(h):
    headers, _ = h.signup("lo@example.com")
    assert h.client.post("/api/v1/auth/logout", headers=headers).status_code == 200
    assert h.client.get("/api/v1/users/me", headers=headers).status_code == 401


def test_invalid_and_expired_tokens(h, settings):
    assert h.client.get("/api/v1/users/me", headers={"Authorization": "Bearer garbage"}).status_code == 401
    expired = jwt.encode({"sub": "x", "exp": datetime.now(UTC) - timedelta(minutes=1)}, settings.secret_key,
                         algorithm="HS256")
    assert h.client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {expired}"}).status_code == 401


def test_password_reset_flow_revokes_sessions(h, app):
    headers, _ = h.signup("pr@example.com")
    assert h.client.post("/api/v1/auth/password/forgot", json={"email": "pr@example.com"}).status_code == 202
    assert h.client.post("/api/v1/auth/password/forgot", json={"email": "nobody@example.com"}).status_code == 202
    token = outbox_token(app, "pr@example.com")
    new_pwd = "An0ther-Str0ng-Pass"
    assert h.client.post("/api/v1/auth/password/reset", json={"token": token, "new_password": new_pwd}).status_code == 200
    assert h.client.post("/api/v1/auth/password/reset", json={"token": token, "new_password": new_pwd}).status_code == 400
    assert h.client.get("/api/v1/users/me", headers=headers).status_code == 401
    assert h.client.post("/api/v1/auth/login", json={"email": "pr@example.com", "password": new_pwd}).status_code == 200


def test_change_password_keeps_current_session_only(h):
    headers, _ = h.signup("cp@example.com")
    other_headers, _ = h.login("cp@example.com")
    r = h.client.post("/api/v1/auth/password/change", headers=headers,
                      json={"current_password": PASSWORD, "new_password": "N3w-Str0ng-Password"})
    assert r.status_code == 200
    assert h.client.get("/api/v1/users/me", headers=headers).status_code == 200
    assert h.client.get("/api/v1/users/me", headers=other_headers).status_code == 401


def test_mfa_flow(h):
    headers, _ = h.signup("mfa@example.com")
    secret = h.client.post("/api/v1/auth/mfa/setup", headers=headers).json()["secret"]
    assert h.client.post("/api/v1/auth/mfa/enable", headers=headers, json={"code": "000000"}).status_code in (401,)
    assert h.client.post("/api/v1/auth/mfa/enable", headers=headers, json={"code": totp_code(secret)}).status_code == 200
    r = h.client.post("/api/v1/auth/login", json={"email": "mfa@example.com", "password": PASSWORD})
    assert r.status_code == 401 and r.json()["error"]["code"] == "MFA_REQUIRED"
    h.login("mfa@example.com", mfa_code=totp_code(secret))


def test_profile_is_private_and_mass_assignment_blocked(h):
    a, _ = h.signup("a@example.com")
    b, _ = h.signup("b@example.com")
    b_id = h.client.get("/api/v1/users/me", headers=b).json()["id"]
    assert h.client.get(f"/api/v1/users/{b_id}", headers=a).status_code == 404  # IDOR
    me = h.client.get("/api/v1/users/me", headers=a)
    assert me.status_code == 200 and "password" not in me.text and "mfa_secret" not in me.text
    assert h.client.patch("/api/v1/users/me", headers=a, json={"role": "ADMIN"}).status_code == 422
    assert h.client.patch("/api/v1/users/me", headers=a, json={"status": "ACTIVE"}).status_code == 422
    assert h.client.patch("/api/v1/users/me", headers=a, json={"full_name": "Ana Maria"}).json()["full_name"] == "Ana Maria"


def test_sessions_list_and_revoke_only_own(h):
    a, _ = h.signup("sa@example.com")
    b, _ = h.signup("sb@example.com")
    b_session = h.client.get("/api/v1/users/me/sessions", headers=b).json()[0]["id"]
    assert h.client.delete(f"/api/v1/users/me/sessions/{b_session}", headers=a).status_code == 404
    other, _ = h.login("sa@example.com")
    sessions = h.client.get("/api/v1/users/me/sessions", headers=a).json()
    assert len(sessions) == 2 and sum(s["current"] for s in sessions) == 1
    target = next(s for s in sessions if not s["current"])["id"]
    assert h.client.delete(f"/api/v1/users/me/sessions/{target}", headers=a).status_code == 200
    assert h.client.get("/api/v1/users/me", headers=other).status_code == 401
