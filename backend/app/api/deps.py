"""Dependências comuns: configuração, autenticação, autorização (RBAC) e serviços."""
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.constants import AccountStatus
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.permissions import Perm
from app.core.security import decode_access_token
from app.database.session import get_db
from app.models.user import User, UserSession

bearer = HTTPBearer(auto_error=False)


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def client_ip(request: Request) -> str | None:
    s: Settings = request.app.state.settings
    if s.trust_proxy_headers and (fwd := request.headers.get("x-forwarded-for")):
        return fwd.split(",")[0].strip()
    return request.client.host if request.client else None


@dataclass
class AuthContext:
    user: User
    session: UserSession


def get_auth(request: Request, creds: HTTPAuthorizationCredentials | None = Depends(bearer),
             db: Session = Depends(get_db)) -> AuthContext:
    unauthorized = UnauthorizedError("Autenticação necessária.", code="UNAUTHENTICATED",
                                     headers={"WWW-Authenticate": "Bearer"})
    if creds is None or creds.scheme.lower() != "bearer":
        raise unauthorized
    claims = decode_access_token(request.app.state.settings, creds.credentials)
    try:
        user_id, session_id = uuid.UUID(claims["sub"]), uuid.UUID(claims["sid"])
    except ValueError as exc:
        raise unauthorized from exc
    session = db.get(UserSession, session_id)
    now = datetime.now(UTC)
    if (session is None or session.user_id != user_id or session.revoked_at is not None
            or session.expires_at <= now):
        raise UnauthorizedError("Sessão terminada.", code="SESSION_REVOKED", headers={"WWW-Authenticate": "Bearer"})
    user = db.get(User, user_id)
    if user is None or user.status != AccountStatus.ACTIVE:
        raise ForbiddenError("Conta indisponível.", code="ACCOUNT_DISABLED")
    if now - session.last_seen_at > timedelta(minutes=1):  # evita uma escrita por pedido
        session.last_seen_at = user.last_activity_at = now
        db.commit()
    return AuthContext(user=user, session=session)


def get_current_user(ctx: AuthContext = Depends(get_auth)) -> User:
    return ctx.user


def require_permission(perm: Perm):
    def checker(ctx: AuthContext = Depends(get_auth)) -> User:
        if perm.value not in ctx.user.permission_codes:  # verificado no servidor, a cada pedido
            raise ForbiddenError("Permissão insuficiente.", code="FORBIDDEN")
        return ctx.user
    return checker
