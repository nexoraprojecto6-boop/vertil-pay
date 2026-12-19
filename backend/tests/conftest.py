import json
import re
import struct
import uuid
import zlib
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import Settings
from app.core.constants import AccountStatus, IdentityStatus, RoleName
from app.core.security import hash_password
from app.database.base import Base
from app.integrations.mock_provider import sign_mock_webhook
from app.main import create_app
from app.models.user import User
from app.services.rbac import get_role

PASSWORD = "Str0ngPassw0rd!"


def make_settings(tmp_path, **overrides) -> Settings:
    base = dict(environment="test", database_url=f"sqlite:///{tmp_path}/test.db", email_backend="memory",
                identity_storage_dir=str(tmp_path / "identity"), rate_limit_enabled=False, redis_url=None,
                secret_key="test-secret-key-0123456789-0123456789-abcdef")
    base.update(overrides)
    return Settings(_env_file=None, **base)


@pytest.fixture
def settings(tmp_path):
    return make_settings(tmp_path)


@pytest.fixture
def app(settings):
    application = create_app(settings)
    Base.metadata.create_all(application.state.engine)
    with application.state.session_factory() as db:
        from app.services.rbac import seed_reference_data
        seed_reference_data(db, settings)
    yield application
    application.state.engine.dispose()


@pytest.fixture
def client(app):
    return TestClient(app)


@pytest.fixture
def db(app):
    with app.state.session_factory() as session:
        yield session


def outbox_token(app, to: str) -> str:
    for msg in reversed(app.state.email_backend.outbox):
        if msg.to == to:
            return msg.body.rsplit(": ", 1)[1].strip()
    raise AssertionError("email não encontrado")


class Helpers:
    def __init__(self, app, client):
        self.app, self.client = app, client

    def register(self, email, password=PASSWORD, name="Maria Silva"):
        return self.client.post("/api/v1/auth/register", json={"email": email, "password": password,
                                                               "full_name": name, "country": "AO"})

    def signup(self, email="user@example.com", name="Maria Silva"):
        """Registo + confirmação de email + login. Devolve (headers, tokens)."""
        assert self.register(email, name=name).status_code == 202
        r = self.client.post("/api/v1/auth/verify-email", json={"token": outbox_token(self.app, email)})
        assert r.status_code == 200, r.text
        return self.login(email)

    def login(self, email, password=PASSWORD, **extra):
        r = self.client.post("/api/v1/auth/login", json={"email": email, "password": password, **extra})
        assert r.status_code == 200, r.text
        tokens = r.json()
        return {"Authorization": f"Bearer {tokens['access_token']}"}, tokens

    def staff(self, email, role=RoleName.OPERATOR):
        with self.app.state.session_factory() as db:
            db.add(User(email=email, password_hash=hash_password(PASSWORD), full_name="Staff Member", country="AO",
                        status=AccountStatus.ACTIVE, role_id=get_role(db, role).id,
                        email_verified_at=__import__("datetime").datetime.now(__import__("datetime").UTC)))
            db.commit()
        return self.login(email)[0]

    def set_user(self, email, **fields):
        with self.app.state.session_factory() as db:
            u = db.scalar(select(User).where(User.email == email))
            for k, v in fields.items():
                setattr(u, k, v)
            db.commit()

    def verified_user(self, email="user@example.com", name="Maria Silva"):
        headers, _ = self.signup(email, name)
        self.set_user(email, identity_status=IdentityStatus.VERIFIED)
        return headers

    def wallet(self, headers, currency=None):
        ws = self.client.get("/api/v1/wallets", headers=headers).json()
        if currency is None:
            return ws[0]
        return next((w for w in ws if w["currency"] == currency), None) or self.client.post(
            "/api/v1/wallets", headers=headers, json={"currency": currency}).json()

    def webhook(self, event: dict, secret=None, **kw):
        body = json.dumps(event).encode()
        headers = sign_mock_webhook(secret or self.app.state.settings.mock_webhook_secret, body, **kw)
        return self.client.post("/api/v1/webhooks/mock", content=body, headers=headers)

    def fund(self, headers, amount="100000.00", wallet=None):
        wallet = wallet or self.wallet(headers)
        r = self.client.post("/api/v1/deposits", headers={**headers, "Idempotency-Key": uuid.uuid4().hex},
                             json={"wallet_id": wallet["id"], "amount": amount})
        assert r.status_code == 201, r.text
        dep = r.json()
        w = self.webhook({"event_id": uuid.uuid4().hex, "type": "deposit.completed", "reference": dep["reference"],
                          "amount": amount, "currency": dep["currency"]})
        assert w.status_code == 200 and w.json()["status"] == "processed", w.text
        return dep

    def balance(self, headers, wallet_id):
        r = self.client.get(f"/api/v1/wallets/{wallet_id}", headers=headers).json()
        return Decimal(r["available_balance"]), Decimal(r["reserved_balance"])


@pytest.fixture
def h(app, client):
    return Helpers(app, client)


def png_bytes(w=500, h=500) -> bytes:
    def chunk(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    raw = b"".join(b"\x00" + b"\x80" * (w * 3) for _ in range(h))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def make_iban(country="AO", bban="000600000123456789012") -> str:
    check = 98 - int("".join(str(int(c, 36)) for c in bban + country + "00")) % 97
    return f"{country}{check:02d}{bban}"


def build_app(tmp_path, **overrides):
    """Cria uma app isolada com definições próprias (ex.: rate limit ativo)."""
    s = make_settings(tmp_path, **overrides)
    application = create_app(s)
    Base.metadata.create_all(application.state.engine)
    with application.state.session_factory() as session:
        from app.services.rbac import seed_reference_data
        seed_reference_data(session, s)
    return application
