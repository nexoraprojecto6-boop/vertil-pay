import uuid

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, client_ip, get_auth
from app.api.services_di import auth_service
from app.audit.service import record
from app.core.exceptions import NotFoundError
from app.core.permissions import Perm
from app.database.session import get_db
from app.models.user import User, UserSession
from app.schemas.common import Message
from app.schemas.user import ProfileUpdateIn, SessionOut, UserOut, user_out
from app.services.auth import AuthService

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=UserOut)
def me(ctx: AuthContext = Depends(get_auth)):
    return user_out(ctx.user)


@router.patch("/me", response_model=UserOut)
def update_me(body: ProfileUpdateIn, request: Request, ctx: AuthContext = Depends(get_auth),
              db: Session = Depends(get_db)):
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(ctx.user, field, value)
    record(db, action="user.profile_updated", actor_id=ctx.user.id, ip=client_ip(request),
           details={"fields": list(body.model_dump(exclude_unset=True))})
    db.commit()
    return user_out(ctx.user)


@router.get("/me/sessions", response_model=list[SessionOut])
def sessions(ctx: AuthContext = Depends(get_auth), db: Session = Depends(get_db)):
    rows = db.scalars(select(UserSession).where(UserSession.user_id == ctx.user.id,
                                                UserSession.revoked_at.is_(None)).order_by(
        UserSession.created_at.desc())).all()
    return [SessionOut(id=s.id, created_at=s.created_at, last_seen_at=s.last_seen_at, ip_address=s.ip_address,
                       user_agent=s.user_agent, current=s.id == ctx.session.id) for s in rows]


@router.delete("/me/sessions/{session_id}", response_model=Message)
def revoke_session(session_id: uuid.UUID, request: Request, ctx: AuthContext = Depends(get_auth),
                   svc: AuthService = Depends(auth_service)):
    if not svc.revoke_one(ctx.user, session_id, client_ip(request)):
        raise NotFoundError("Sessão não encontrada.")
    return Message(message="Sessão revogada.")


@router.get("/{user_id}", response_model=UserOut)
def get_user(user_id: uuid.UUID, ctx: AuthContext = Depends(get_auth), db: Session = Depends(get_db)):
    """O próprio utilizador ou quem tem `users:read_any`. Caso contrário 404 (sem revelar existência)."""
    if user_id != ctx.user.id and Perm.USERS_READ_ANY.value not in ctx.user.permission_codes:
        raise NotFoundError("Utilizador não encontrado.")
    user = db.get(User, user_id)
    if user is None:
        raise NotFoundError("Utilizador não encontrado.")
    return user_out(user)
