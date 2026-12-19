"""Autenticação: registo, login, sessões, refresh com rotação, recuperação de palavra-passe, MFA."""
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.audit.service import record
from app.core.config import Settings
from app.core.constants import AccountStatus, OneTimeTokenPurpose, RoleName
from app.core.exceptions import AppError, ForbiddenError, UnauthorizedError
from app.core.security import (DUMMY_HASH, Cipher, create_access_token, generate_opaque_token, generate_totp_secret,
                               hash_password, hash_token, password_needs_rehash, validate_password_policy,
                               verify_password, verify_totp)
from app.finance.wallets.service import WalletService
from app.models.user import OneTimeToken, RefreshToken, User, UserSession
from app.notifications.email import NotificationService
from app.services.rbac import get_role


@dataclass
class TokenPair:
    access_token: str
    refresh_token: str
    expires_in: int
    session_id: uuid.UUID


class AuthService:
    def __init__(self, db: Session, settings: Settings, notifier: NotificationService, cipher: Cipher):
        self.db, self.settings, self.notifier, self.cipher = db, settings, notifier, cipher

    # ------------------------------------------------------------ registo
    def register(self, *, email: str, password: str, full_name: str, phone: str | None, country: str,
                 ip: str | None) -> None:
        """Resposta sempre igual (202), exista ou não o email: evita enumeração de utilizadores."""
        validate_password_policy(password)
        email = email.strip().lower()
        pwd_hash = hash_password(password)  # custo constante independentemente do email existir
        user = self.db.scalar(select(User).where(User.email == email))
        if user is not None:
            self.notifier.send_email(user, "register_existing", "Tentativa de registo com o seu email",
                                     "Alguém tentou registar uma conta com este email. Se foi você, "
                                     "utilize 'Recuperar palavra-passe'. Caso contrário, ignore esta mensagem.")
            record(self.db, action="auth.register_existing_email", actor_id=user.id, ip=ip)
            self.db.commit()
            return
        user = User(email=email, password_hash=pwd_hash, full_name=full_name.strip(), phone=phone,
                    country=country.upper(), role_id=get_role(self.db, RoleName.USER).id,
                    password_changed_at=None)
        self.db.add(user)
        self.db.flush()
        token = self._issue_one_time_token(user, OneTimeTokenPurpose.EMAIL_VERIFICATION,
                                           timedelta(hours=self.settings.email_verification_ttl_hours))
        self.notifier.send_email(user, "email_verification", "Confirme o seu email",
                                 f"Código de confirmação: {token}")
        record(self.db, action="auth.registered", actor_id=user.id, entity_type="user", entity_id=user.id, ip=ip)
        self.db.commit()

    def verify_email(self, token: str, ip: str | None) -> None:
        ott = self._consume_token(token, OneTimeTokenPurpose.EMAIL_VERIFICATION)
        user = self.db.get(User, ott.user_id)
        user.email_verified_at = datetime.now(UTC)
        if user.status == AccountStatus.PENDING_VERIFICATION:
            user.status = AccountStatus.ACTIVE
            if not WalletService(self.db, self.settings).list_for_user(user):
                self._create_default_wallet(user)
        record(self.db, action="auth.email_verified", actor_id=user.id, ip=ip)
        self.db.commit()

    def _create_default_wallet(self, user: User) -> None:
        from app.models.finance import Wallet
        from app.finance.ledger.service import LedgerService
        wallet = Wallet(user_id=user.id, currency=self.settings.default_currency)
        self.db.add(wallet)
        self.db.flush()
        LedgerService(self.db).create_wallet_accounts(wallet)

    # ------------------------------------------------------------ login
    def login(self, *, email: str, password: str, mfa_code: str | None, ip: str | None,
              user_agent: str | None) -> TokenPair:
        now = datetime.now(UTC)
        user = self.db.scalar(select(User).where(User.email == email.strip().lower()))
        invalid = UnauthorizedError("Credenciais inválidas.", code="INVALID_CREDENTIALS")
        if user is None:
            verify_password(DUMMY_HASH, password)  # igualar tempos de resposta
            raise invalid
        locked = user.locked_until is not None and user.locked_until > now
        ok = verify_password(user.password_hash, password)
        if locked or not ok:
            if not locked:
                self._register_failure(user, ip)
            raise invalid
        if user.mfa_enabled:
            if not mfa_code:
                raise UnauthorizedError("Código MFA necessário.", code="MFA_REQUIRED")
            if not verify_totp(self.cipher.decrypt_str(user.mfa_secret_encrypted), mfa_code):
                self._register_failure(user, ip)
                raise UnauthorizedError("Código MFA inválido.", code="INVALID_MFA_CODE")
        if user.email_verified_at is None:
            raise ForbiddenError("Confirme o seu email antes de iniciar sessão.", code="EMAIL_NOT_VERIFIED")
        if user.status != AccountStatus.ACTIVE:
            raise ForbiddenError("Conta indisponível.", code="ACCOUNT_DISABLED")
        user.failed_login_attempts, user.locked_until, user.last_activity_at = 0, None, now
        if password_needs_rehash(user.password_hash):
            user.password_hash = hash_password(password)
        pair = self._create_session(user, ip, user_agent)
        record(self.db, action="auth.login", actor_id=user.id, ip=ip, details={"session": str(pair.session_id)})
        self.db.commit()
        return pair

    def _register_failure(self, user: User, ip: str | None) -> None:
        user.failed_login_attempts += 1
        record(self.db, action="auth.login_failed", actor_id=user.id, ip=ip,
               details={"attempts": user.failed_login_attempts})
        if user.failed_login_attempts >= self.settings.max_failed_logins:
            user.locked_until = datetime.now(UTC) + timedelta(minutes=self.settings.lockout_minutes)
            user.failed_login_attempts = 0
            record(self.db, action="auth.account_locked", actor_id=user.id, ip=ip)
            self.notifier.send_email(user, "account_locked", "Conta temporariamente bloqueada",
                                     "Detetámos várias tentativas de acesso falhadas. A conta foi bloqueada "
                                     f"durante {self.settings.lockout_minutes} minutos.")
        self.db.commit()  # persiste o contador mesmo que o pedido falhe a seguir

    # ------------------------------------------------------------ sessões e refresh
    def _create_session(self, user: User, ip: str | None, user_agent: str | None) -> TokenPair:
        now = datetime.now(UTC)
        session = UserSession(user_id=user.id, last_seen_at=now, ip_address=ip,
                              user_agent=(user_agent or "")[:256] or None,
                              expires_at=now + timedelta(days=self.settings.refresh_token_ttl_days))
        self.db.add(session)
        self.db.flush()
        return self._issue_tokens(user, session)

    def _issue_tokens(self, user: User, session: UserSession) -> TokenPair:
        refresh = generate_opaque_token()
        self.db.add(RefreshToken(session_id=session.id, token_hash=hash_token(refresh),
                                 expires_at=session.expires_at))
        access, _ = create_access_token(self.settings, user_id=user.id, session_id=session.id)
        return TokenPair(access, refresh, self.settings.access_token_ttl_minutes * 60, session.id)

    def refresh(self, refresh_token: str, ip: str | None, user_agent: str | None) -> TokenPair:
        now = datetime.now(UTC)
        bad = UnauthorizedError("Refresh token inválido.", code="INVALID_REFRESH_TOKEN")
        rt = self.db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_token(refresh_token)))
        if rt is None:
            raise bad
        session = self.db.get(UserSession, rt.session_id)
        if rt.used_at is not None:  # reutilização => token roubado: revoga toda a sessão
            self._revoke_session(session, "refresh_reuse_detected")
            record(self.db, action="auth.refresh_reuse_detected", actor_id=session.user_id, ip=ip)
            self.db.commit()
            raise bad
        if rt.revoked_at or rt.expires_at <= now or session.revoked_at or session.expires_at <= now:
            raise bad
        user = self.db.get(User, session.user_id)
        if user.status != AccountStatus.ACTIVE:
            raise bad
        # marca como usado de forma atómica (corrida entre dois pedidos com o mesmo token)
        res = self.db.execute(update(RefreshToken).where(RefreshToken.id == rt.id, RefreshToken.used_at.is_(None))
                              .values(used_at=now))
        if res.rowcount != 1:
            self._revoke_session(session, "refresh_reuse_detected")
            self.db.commit()
            raise bad
        session.last_seen_at = now
        pair = self._issue_tokens(user, session)
        self.db.commit()
        return pair

    def _revoke_session(self, session: UserSession, reason: str) -> None:
        now = datetime.now(UTC)
        if session.revoked_at is None:
            session.revoked_at, session.revoked_reason = now, reason
        self.db.execute(update(RefreshToken).where(RefreshToken.session_id == session.id,
                                                   RefreshToken.revoked_at.is_(None)).values(revoked_at=now))

    def revoke_user_sessions(self, user_id: uuid.UUID, reason: str, except_session: uuid.UUID | None = None) -> int:
        n = 0
        for s in self.db.scalars(select(UserSession).where(UserSession.user_id == user_id,
                                                           UserSession.revoked_at.is_(None))):
            if s.id != except_session:
                self._revoke_session(s, reason)
                n += 1
        return n

    def logout(self, user: User, session_id: uuid.UUID, ip: str | None) -> None:
        session = self.db.get(UserSession, session_id)
        if session and session.user_id == user.id:
            self._revoke_session(session, "logout")
        record(self.db, action="auth.logout", actor_id=user.id, ip=ip)
        self.db.commit()

    def revoke_one(self, user: User, session_id: uuid.UUID, ip: str | None) -> bool:
        session = self.db.get(UserSession, session_id)
        if session is None or session.user_id != user.id:  # nunca revela sessões de outros
            return False
        self._revoke_session(session, "revoked_by_user")
        record(self.db, action="auth.session_revoked", actor_id=user.id, ip=ip, entity_id=session_id)
        self.db.commit()
        return True

    # ------------------------------------------------------------ palavras-passe
    def forgot_password(self, email: str, ip: str | None) -> None:
        user = self.db.scalar(select(User).where(User.email == email.strip().lower()))
        if user is not None and user.status == AccountStatus.ACTIVE:
            token = self._issue_one_time_token(user, OneTimeTokenPurpose.PASSWORD_RESET,
                                               timedelta(minutes=self.settings.password_reset_ttl_minutes))
            self.notifier.send_email(user, "password_reset", "Recuperação de palavra-passe",
                                     f"Código de recuperação (válido {self.settings.password_reset_ttl_minutes} min): "
                                     f"{token}")
            record(self.db, action="auth.password_reset_requested", actor_id=user.id, ip=ip)
        else:
            hash_token("noop")  # sem diferença percetível de trabalho
        self.db.commit()

    def reset_password(self, token: str, new_password: str, ip: str | None) -> None:
        validate_password_policy(new_password)
        ott = self._consume_token(token, OneTimeTokenPurpose.PASSWORD_RESET)
        user = self.db.get(User, ott.user_id)
        user.password_hash, user.password_changed_at = hash_password(new_password), datetime.now(UTC)
        user.failed_login_attempts, user.locked_until = 0, None
        self.revoke_user_sessions(user.id, "password_reset")
        self.notifier.send_email(user, "password_changed", "A sua palavra-passe foi alterada",
                                 "Se não foi você, contacte o suporte imediatamente.")
        record(self.db, action="auth.password_reset", actor_id=user.id, ip=ip)
        self.db.commit()

    def change_password(self, user: User, current: str, new: str, session_id: uuid.UUID, ip: str | None) -> None:
        if not verify_password(user.password_hash, current):
            raise UnauthorizedError("Palavra-passe atual incorreta.", code="INVALID_CREDENTIALS")
        validate_password_policy(new)
        user.password_hash, user.password_changed_at = hash_password(new), datetime.now(UTC)
        self.revoke_user_sessions(user.id, "password_changed", except_session=session_id)
        self.notifier.send_email(user, "password_changed", "A sua palavra-passe foi alterada",
                                 "Se não foi você, contacte o suporte imediatamente.")
        record(self.db, action="auth.password_changed", actor_id=user.id, ip=ip)
        self.db.commit()

    # ------------------------------------------------------------ MFA (TOTP)
    def mfa_setup(self, user: User) -> tuple[str, str]:
        if user.mfa_enabled:
            raise AppError("MFA já ativo.", code="MFA_ALREADY_ENABLED")
        secret = generate_totp_secret()
        user.mfa_secret_encrypted = self.cipher.encrypt_str(secret)
        self.db.commit()
        return secret, f"otpauth://totp/VERTIL%20PAY:{user.email}?secret={secret}&issuer=VERTIL%20PAY"

    def mfa_enable(self, user: User, code: str, ip: str | None) -> None:
        if not user.mfa_secret_encrypted or user.mfa_enabled:
            raise AppError("Inicie primeiro a configuração de MFA.", code="MFA_NOT_PENDING")
        if not verify_totp(self.cipher.decrypt_str(user.mfa_secret_encrypted), code):
            raise UnauthorizedError("Código MFA inválido.", code="INVALID_MFA_CODE")
        user.mfa_enabled, user.mfa_changed_at = True, datetime.now(UTC)
        record(self.db, action="auth.mfa_enabled", actor_id=user.id, ip=ip)
        self.db.commit()

    # ------------------------------------------------------------ tokens de uso único
    def _issue_one_time_token(self, user: User, purpose: OneTimeTokenPurpose, ttl: timedelta) -> str:
        now = datetime.now(UTC)
        for old in self.db.scalars(select(OneTimeToken).where(
                OneTimeToken.user_id == user.id, OneTimeToken.purpose == purpose, OneTimeToken.used_at.is_(None))):
            old.used_at = now  # invalida pedidos anteriores
        token = generate_opaque_token()
        self.db.add(OneTimeToken(user_id=user.id, purpose=purpose, token_hash=hash_token(token), expires_at=now + ttl))
        return token

    def _consume_token(self, token: str, purpose: OneTimeTokenPurpose) -> OneTimeToken:
        ott = self.db.scalar(select(OneTimeToken).where(OneTimeToken.token_hash == hash_token(token),
                                                        OneTimeToken.purpose == purpose))
        now = datetime.now(UTC)
        if ott is None or ott.used_at is not None or ott.expires_at <= now:
            raise AppError("Token inválido ou expirado.", code="INVALID_TOKEN")
        res = self.db.execute(update(OneTimeToken).where(OneTimeToken.id == ott.id, OneTimeToken.used_at.is_(None))
                              .values(used_at=now))
        if res.rowcount != 1:
            raise AppError("Token inválido ou expirado.", code="INVALID_TOKEN")
        return ott
