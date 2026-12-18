import time
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import jwt
import pytest
from pydantic import ValidationError

from app.antifraud.rules import RuleResult
from app.antifraud.scoring import decide, score
from app.core.config import Settings
from app.core.constants import FraudDecision
from app.core.exceptions import ProviderUnavailableError, UnauthorizedError, UnprocessableError
from app.core.logging import redact_data, redact_text
from app.core.money import q
from app.core.security import (Cipher, create_access_token, decode_access_token, generate_totp_secret, hash_password,
                               hash_token, totp_code, validate_password_policy, verify_password, verify_totp)
from app.finance.withdrawals.service import iban_is_valid
from app.identity.document.storage import EncryptedFileStore
from app.identity.document.validation import validate_image
from app.integrations.base import ProviderRejectedError, ProviderTransientError
from app.integrations.mock_provider import MockPaymentProvider
from app.integrations.resilience import CircuitBreaker, ProviderGateway
from tests.conftest import make_iban, make_settings, png_bytes


def test_argon2id_hash_and_verify():
    h = hash_password("Str0ngPassw0rd!")
    assert h.startswith("$argon2id$")
    assert verify_password(h, "Str0ngPassw0rd!") and not verify_password(h, "wrong")


@pytest.mark.parametrize("pwd", ["short1A", "alllowercase123", "ALLUPPERCASE123", "NoDigitsHereAtAll"])
def test_password_policy_rejects_weak(pwd):
    with pytest.raises(UnprocessableError):
        validate_password_policy(pwd)


def test_jwt_roundtrip_and_tampering(tmp_path):
    s = make_settings(tmp_path)
    import uuid
    token, _ = create_access_token(s, user_id=uuid.uuid4(), session_id=uuid.uuid4())
    assert decode_access_token(s, token)["typ"] == "access"
    with pytest.raises(UnauthorizedError):
        decode_access_token(s, token[:-3] + "abc")
    none_token = jwt.encode({"sub": "x"}, key=None, algorithm="none")
    with pytest.raises(UnauthorizedError):
        decode_access_token(s, none_token)
    expired = jwt.encode({"sub": "x", "sid": "y", "jti": "z", "typ": "access", "iss": s.jwt_issuer,
                          "aud": s.jwt_audience, "iat": datetime.now(UTC) - timedelta(hours=2),
                          "exp": datetime.now(UTC) - timedelta(hours=1)}, s.secret_key, algorithm="HS256")
    with pytest.raises(UnauthorizedError):
        decode_access_token(s, expired)


def test_totp_rfc6238_vector():
    # Vetor RFC 6238 (SHA1, segredo "12345678901234567890", T=59 => 94287082; 6 dígitos => 287082)
    import base64
    secret = base64.b32encode(b"12345678901234567890").decode()
    assert totp_code(secret, for_time=59) == "287082"
    s = generate_totp_secret()
    assert verify_totp(s, totp_code(s)) and not verify_totp(s, "000000" if totp_code(s) != "000000" else "111111")


def test_cipher_roundtrip_and_rotation(tmp_path):
    from cryptography.fernet import Fernet
    k1, k2 = Fernet.generate_key().decode(), Fernet.generate_key().decode()
    old = Cipher(make_settings(tmp_path, data_encryption_keys=k1))
    rotated = Cipher(make_settings(tmp_path, data_encryption_keys=f"{k2},{k1}"))
    assert rotated.decrypt_str(old.encrypt_str("segredo")) == "segredo"


def test_hash_token_is_deterministic_and_not_plain():
    assert hash_token("abc") == hash_token("abc") and "abc" not in hash_token("abc")


def test_log_redaction():
    assert "hunter2" not in redact_text('password="hunter2" ok')
    assert "eyJhbGciOi" not in redact_text("Bearer eyJhbGciOiJIUzI1.eyJzdWIiOiIxMjM0NTY.abcdefghijklmnop")
    out = redact_data({"password": "x", "nested": {"refresh_token": "y", "ok": 1}})
    assert out["password"] == "[REDACTED]" and out["nested"]["refresh_token"] == "[REDACTED]" and out["nested"]["ok"] == 1


def test_money_uses_decimal():
    assert q("10.005") == Decimal("10.00") and isinstance(q(1), Decimal)
    assert sum([Decimal("0.1")] * 3) == Decimal("0.3")


def test_iban_validation():
    assert iban_is_valid(make_iban())
    assert not iban_is_valid("AO00123")
    assert not iban_is_valid(make_iban()[:-1] + "0")


def test_scoring_thresholds(tmp_path):
    s = make_settings(tmp_path)
    assert decide(s, 10) == FraudDecision.ALLOW
    assert decide(s, 40) == FraudDecision.REVIEW
    assert decide(s, 95) == FraudDecision.HOLD
    assert score([RuleResult("a", 70, ""), RuleResult("b", 70, "")]) == 100


def test_production_config_rejects_insecure_defaults():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, environment="production")


def test_circuit_breaker_opens_and_recovers():
    now = [0.0]
    b = CircuitBreaker(failure_threshold=2, reset_timeout=10, clock=lambda: now[0])
    b.record_failure(); b.record_failure()
    assert b.is_open
    now[0] = 11
    assert not b.is_open


def test_gateway_retries_then_maps_errors():
    p = MockPaymentProvider("s" * 20)
    gw = ProviderGateway(p, retries=2, sleep=lambda _: None)
    p.fail_payout = "transient"
    with pytest.raises(ProviderUnavailableError):
        gw.create_payout(reference="R1", amount=Decimal("1"), currency="AOA", destination={})
    assert len([c for c in p.calls if c[0] == "payout"]) == 3  # 1 + 2 retentativas
    p.fail_payout = "rejected"
    with pytest.raises(UnprocessableError):
        gw.create_payout(reference="R2", amount=Decimal("1"), currency="AOA", destination={})


def test_image_validation(tmp_path):
    s = make_settings(tmp_path)
    assert validate_image(png_bytes(500, 500), s)[0] == "image/png"
    for bad, code in ((b"not an image", "UNSUPPORTED_FILE_TYPE"), (png_bytes(100, 100), "IMAGE_TOO_SMALL"),
                      (b"", "EMPTY_FILE")):
        with pytest.raises(UnprocessableError) as e:
            validate_image(bad, s)
        assert e.value.code == code


def test_file_store_encrypts_and_blocks_traversal(tmp_path):
    s = make_settings(tmp_path)
    store = EncryptedFileStore(str(tmp_path / "files"), Cipher(s))
    key = store.save(b"dados biometricos")
    assert b"dados biometricos" not in (tmp_path / "files" / key).read_bytes()
    assert store.read(key) == b"dados biometricos"
    for evil in ("../secret", "../../etc/passwd", "a/b", "x" * 32 + "/.."):
        with pytest.raises(ValueError):
            store.read(evil)
