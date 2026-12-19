"""Primitivas de segurança: Argon2id, JWT, tokens opacos, cifra de dados, TOTP."""
import base64
import hashlib
import hmac
import re
import secrets
import struct
import time
import uuid
from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2 import Type as Argon2Type
from argon2.exceptions import InvalidHashError, VerificationError
from cryptography.fernet import Fernet, InvalidToken, MultiFernet

from app.core.config import Settings
from app.core.exceptions import UnauthorizedError, UnprocessableError

_hasher = PasswordHasher(type=Argon2Type.ID)
# Hash fictício para igualar o tempo de resposta quando o utilizador não existe.
DUMMY_HASH = _hasher.hash("vertil-dummy-password-for-timing")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def password_needs_rehash(password_hash: str) -> bool:
    return _hasher.check_needs_rehash(password_hash)


def validate_password_policy(password: str) -> None:
    problems = []
    if len(password) < 10:
        problems.append("mínimo de 10 caracteres")
    if len(password) > 128:
        problems.append("máximo de 128 caracteres")
    if not re.search(r"[a-z]", password):
        problems.append("uma letra minúscula")
    if not re.search(r"[A-Z]", password):
        problems.append("uma letra maiúscula")
    if not re.search(r"\d", password):
        problems.append("um dígito")
    if problems:
        raise UnprocessableError("Palavra-passe fraca.", code="WEAK_PASSWORD", details=problems)


# ---------------- Tokens opacos (refresh, email, reset) ----------------
def generate_opaque_token() -> str:
    return secrets.token_urlsafe(48)


def hash_token(token: str) -> str:
    """Só o hash SHA-256 é guardado; o token em claro nunca é persistido."""
    return hashlib.sha256(token.encode()).hexdigest()


# ---------------- JWT ----------------
def create_access_token(settings: Settings, *, user_id: uuid.UUID, session_id: uuid.UUID) -> tuple[str, datetime]:
    now = datetime.now(UTC)
    exp = now + timedelta(minutes=settings.access_token_ttl_minutes)
    claims = {"sub": str(user_id), "sid": str(session_id), "jti": uuid.uuid4().hex, "typ": "access",
              "iss": settings.jwt_issuer, "aud": settings.jwt_audience, "iat": now, "exp": exp}
    return jwt.encode(claims, settings.secret_key, algorithm="HS256"), exp


def decode_access_token(settings: Settings, token: str) -> dict:
    try:
        claims = jwt.decode(
            token, settings.secret_key, algorithms=["HS256"],  # lista fixa: sem "alg=none"
            audience=settings.jwt_audience, issuer=settings.jwt_issuer,
            options={"require": ["exp", "iat", "iss", "aud", "sub", "sid", "jti", "typ"]},
        )
    except jwt.PyJWTError as exc:
        raise UnauthorizedError("Token inválido ou expirado.", code="INVALID_TOKEN",
                                headers={"WWW-Authenticate": "Bearer"}) from exc
    if claims.get("typ") != "access":
        raise UnauthorizedError("Tipo de token inválido.", code="INVALID_TOKEN",
                                headers={"WWW-Authenticate": "Bearer"})
    return claims


# ---------------- Cifra de dados sensíveis ----------------
class Cipher:
    """Fernet (AES-128-CBC + HMAC). Suporta rotação: a primeira chave cifra, todas decifram."""

    def __init__(self, settings: Settings):
        if settings.data_encryption_keys:
            keys = [k.strip().encode() for k in settings.data_encryption_keys.split(",") if k.strip()]
        else:  # apenas desenvolvimento/testes (validação de config impede isto em produção)
            digest = hashlib.sha256(("dev-enc:" + settings.secret_key).encode()).digest()
            keys = [base64.urlsafe_b64encode(digest)]
        self._f = MultiFernet([Fernet(k) for k in keys])

    def encrypt(self, data: bytes) -> bytes:
        return self._f.encrypt(data)

    def decrypt(self, token: bytes) -> bytes:
        try:
            return self._f.decrypt(token)
        except InvalidToken as exc:
            raise ValueError("Falha ao decifrar dados.") from exc

    def encrypt_str(self, text: str) -> str:
        return self.encrypt(text.encode()).decode()

    def decrypt_str(self, token: str) -> str:
        return self.decrypt(token.encode()).decode()


def fingerprint(settings: Settings, value: str) -> str:
    """HMAC determinístico (para detetar destinos repetidos sem guardar o valor em claro)."""
    return hmac.new(settings.secret_key.encode(), value.strip().upper().encode(), hashlib.sha256).hexdigest()


# ---------------- TOTP (RFC 6238) ----------------
def generate_totp_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode().rstrip("=")


def totp_code(secret_b32: str, for_time: float | None = None, step: int = 30, digits: int = 6) -> str:
    key = base64.b32decode(secret_b32 + "=" * (-len(secret_b32) % 8), casefold=True)
    counter = int((for_time if for_time is not None else time.time()) // step)
    digest = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    value = (struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF) % (10 ** digits)
    return f"{value:0{digits}d}"


def verify_totp(secret_b32: str, code: str, window: int = 1) -> bool:
    now = time.time()
    return any(hmac.compare_digest(totp_code(secret_b32, now + d * 30), code.strip())
               for d in range(-window, window + 1))
