"""Endpoints administrativos: cada rota exige uma permissão RBAC específica."""
import uuid

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import client_ip, require_permission
from app.api.services_di import payment_service, review_service, withdrawal_service
from app.audit.service import record
from app.core.constants import AccountStatus, FraudAlertStatus, IdentityStatus, PaymentStatus, WithdrawalStatus
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.core.permissions import Perm
from app.database.session import get_db
from app.finance.payments.service import PaymentService
from app.finance.reconciliation.service import ReconciliationService
from app.finance.withdrawals.service import WithdrawalService
from app.identity.review.service import ReviewService
from app.models.finance import Payment, Withdrawal
from app.models.identity import IdentityVerification
from app.models.system import AuditLog, FraudAlert
from app.models.user import User
from app.schemas.admin import (AdminPaymentOut, AdminWithdrawalOut, AuditLogOut, FraudAlertOut, ReconciliationOut,
                               ResolveAlertIn, RoleUpdateIn, StatusUpdateIn)
from app.schemas.common import Page, PageParams
from app.schemas.finance import PaymentOut, ReasonIn, WithdrawalOut
from app.schemas.identity import AdminIdentityOut, ReviewIn
from app.schemas.user import UserOut, user_out
from app.services.auth import AuthService
from app.api.services_di import auth_service
from app.services.rbac import get_role

router = APIRouter(prefix="/admin", tags=["admin"])


# ---------------- utilizadores ----------------
@router.get("/users", response_model=Page[UserOut])
def list_users(p: PageParams = Depends(), status: AccountStatus | None = None,
               identity_status: IdentityStatus | None = None, email: str | None = Query(None, max_length=100),
               _: User = Depends(require_permission(Perm.USERS_READ_ANY)), db: Session = Depends(get_db)):
    conds = []
    if status:
        conds.append(User.status == status)
    if identity_status:
        conds.append(User.identity_status == identity_status)
    if email:
        conds.append(User.email.ilike(f"%{email.lower()}%"))
    total = db.scalar(select(func.count()).select_from(User).where(*conds))
    rows = db.scalars(select(User).where(*conds).order_by(User.created_at.desc()).offset(p.offset)
                      .limit(p.page_size)).all()
    return p.wrap([user_out(u) for u in rows], total)


@router.patch("/users/{user_id}/status", response_model=UserOut)
def set_status(user_id: uuid.UUID, body: StatusUpdateIn, request: Request,
               actor: User = Depends(require_permission(Perm.USERS_UPDATE_STATUS)), db: Session = Depends(get_db),
               auth: AuthService = Depends(auth_service)):
    user = db.get(User, user_id)
    if user is None:
        raise NotFoundError("Utilizador não encontrado.")
    if user.id == actor.id:
        raise ForbiddenError("Não pode alterar o seu próprio estado.", code="SELF_ACTION")
    old, user.status = user.status, body.status
    if body.status != AccountStatus.ACTIVE:
        auth.revoke_user_sessions(user.id, f"account_{body.status.value.lower()}")
    record(db, action="admin.user_status_changed", actor_id=actor.id, entity_type="user", entity_id=user.id,
           ip=client_ip(request), details={"from": old.value, "to": body.status.value, "reason": body.reason})
    db.commit()
    return user_out(user)


@router.patch("/users/{user_id}/role", response_model=UserOut)
def set_role(user_id: uuid.UUID, body: RoleUpdateIn, request: Request,
             actor: User = Depends(require_permission(Perm.USERS_SET_ROLE)), db: Session = Depends(get_db)):
    user = db.get(User, user_id)
    if user is None:
        raise NotFoundError("Utilizador não encontrado.")
    if user.id == actor.id:
        raise ForbiddenError("Não pode alterar a sua própria função.", code="SELF_ACTION")
    old = user.role.name
    role = get_role(db, body.role)
    user.role_id, user.role = role.id, role
    record(db, action="admin.user_role_changed", actor_id=actor.id, entity_type="user", entity_id=user.id,
           ip=client_ip(request), details={"from": old, "to": body.role.value})
    db.commit()
    return user_out(user)


# ---------------- identidade ----------------
@router.get("/identity/pending", response_model=list[AdminIdentityOut])
def pending_identity(_: User = Depends(require_permission(Perm.IDENTITY_REVIEW)),
                     svc: ReviewService = Depends(review_service)):
    return [AdminIdentityOut(id=v.id, user_id=v.user_id, status=v.status, reason=v.reason,
                             submitted_at=v.submitted_at, decided_at=v.decided_at, valid_until=v.valid_until,
                             risk_flags=v.risk_flags,
                             artifacts=[{"id": str(a.id), "kind": a.kind.value} for a in v.artifacts
                                        if a.purged_at is None]) for v in svc.list_pending()]


@router.post("/identity/{verification_id}/review", response_model=AdminIdentityOut)
def review_identity(verification_id: uuid.UUID, body: ReviewIn, request: Request,
                    reviewer: User = Depends(require_permission(Perm.IDENTITY_REVIEW)),
                    svc: ReviewService = Depends(review_service)):
    v = svc.decide(reviewer, verification_id, body.decision, body.reason, client_ip(request))
    return AdminIdentityOut(id=v.id, user_id=v.user_id, status=v.status, reason=v.reason,
                            submitted_at=v.submitted_at, decided_at=v.decided_at, valid_until=v.valid_until,
                            risk_flags=v.risk_flags)


@router.get("/identity/{verification_id}/artifacts/{artifact_id}")
def read_artifact(verification_id: uuid.UUID, artifact_id: uuid.UUID, request: Request,
                  reviewer: User = Depends(require_permission(Perm.IDENTITY_REVIEW)),
                  svc: ReviewService = Depends(review_service)):
    data, ctype = svc.read_artifact(reviewer, verification_id, artifact_id, client_ip(request))
    return Response(content=data, media_type=ctype, headers={"Cache-Control": "no-store",
                                                             "Content-Disposition": "attachment"})


# ---------------- levantamentos ----------------
@router.get("/withdrawals", response_model=Page[AdminWithdrawalOut])
def list_withdrawals(p: PageParams = Depends(), status: WithdrawalStatus | None = None,
                     _: User = Depends(require_permission(Perm.WITHDRAWALS_REVIEW)), db: Session = Depends(get_db)):
    conds = [Withdrawal.status == status] if status else []
    total = db.scalar(select(func.count()).select_from(Withdrawal).where(*conds))
    rows = db.scalars(select(Withdrawal).where(*conds).order_by(Withdrawal.created_at).offset(p.offset)
                      .limit(p.page_size)).all()
    return p.wrap([AdminWithdrawalOut.model_validate(r) for r in rows], total)


@router.post("/withdrawals/{withdrawal_id}/approve", response_model=WithdrawalOut)
def approve_withdrawal(withdrawal_id: uuid.UUID, request: Request,
                       reviewer: User = Depends(require_permission(Perm.WITHDRAWALS_REVIEW)),
                       svc: WithdrawalService = Depends(withdrawal_service)):
    return svc.approve(reviewer, withdrawal_id, client_ip(request))


@router.post("/withdrawals/{withdrawal_id}/reject", response_model=WithdrawalOut)
def reject_withdrawal(withdrawal_id: uuid.UUID, body: ReasonIn, request: Request,
                      reviewer: User = Depends(require_permission(Perm.WITHDRAWALS_REVIEW)),
                      svc: WithdrawalService = Depends(withdrawal_service)):
    return svc.reject(reviewer, withdrawal_id, body.reason, client_ip(request))


# ---------------- pagamentos ----------------
@router.get("/payments", response_model=Page[AdminPaymentOut])
def list_payments(p: PageParams = Depends(), status: PaymentStatus | None = None,
                  _: User = Depends(require_permission(Perm.PAYMENTS_REVIEW)), db: Session = Depends(get_db)):
    conds = [Payment.status == status] if status else []
    total = db.scalar(select(func.count()).select_from(Payment).where(*conds))
    rows = db.scalars(select(Payment).where(*conds).order_by(Payment.created_at.desc()).offset(p.offset)
                      .limit(p.page_size)).all()
    return p.wrap([AdminPaymentOut.model_validate(r) for r in rows], total)


@router.post("/payments/{payment_id}/approve", response_model=PaymentOut)
def approve_payment(payment_id: uuid.UUID, request: Request,
                    reviewer: User = Depends(require_permission(Perm.PAYMENTS_REVIEW)),
                    svc: PaymentService = Depends(payment_service)):
    return svc.approve(reviewer, payment_id, client_ip(request))


@router.post("/payments/{payment_id}/reject", response_model=PaymentOut)
def reject_payment(payment_id: uuid.UUID, body: ReasonIn, request: Request,
                   reviewer: User = Depends(require_permission(Perm.PAYMENTS_REVIEW)),
                   svc: PaymentService = Depends(payment_service)):
    return svc.reject(reviewer, payment_id, body.reason, client_ip(request))


@router.post("/payments/{payment_id}/reverse", response_model=PaymentOut)
def reverse_payment(payment_id: uuid.UUID, body: ReasonIn, request: Request,
                    admin: User = Depends(require_permission(Perm.PAYMENTS_REVERSE)),
                    svc: PaymentService = Depends(payment_service)):
    return svc.reverse(admin, payment_id, body.reason, client_ip(request))


# ---------------- antifraude / auditoria / reconciliação ----------------
@router.get("/fraud-alerts", response_model=Page[FraudAlertOut])
def fraud_alerts(p: PageParams = Depends(), status: FraudAlertStatus | None = None,
                 _: User = Depends(require_permission(Perm.FRAUD_READ)), db: Session = Depends(get_db)):
    conds = [FraudAlert.status == status] if status else []
    total = db.scalar(select(func.count()).select_from(FraudAlert).where(*conds))
    rows = db.scalars(select(FraudAlert).where(*conds).order_by(FraudAlert.created_at.desc()).offset(p.offset)
                      .limit(p.page_size)).all()
    return p.wrap([FraudAlertOut.model_validate(r) for r in rows], total)


@router.post("/fraud-alerts/{alert_id}/resolve", response_model=FraudAlertOut)
def resolve_alert(alert_id: uuid.UUID, body: ResolveAlertIn, request: Request,
                  actor: User = Depends(require_permission(Perm.FRAUD_RESOLVE)), db: Session = Depends(get_db)):
    alert = db.get(FraudAlert, alert_id)
    if alert is None:
        raise NotFoundError("Alerta não encontrado.")
    if alert.status == FraudAlertStatus.RESOLVED:
        raise ConflictError("Alerta já resolvido.", code="INVALID_STATE")
    alert.status, alert.resolved_by, alert.resolution_note = FraudAlertStatus.RESOLVED, actor.id, body.note
    record(db, action="fraud.alert_resolved", actor_id=actor.id, entity_type="fraud_alert", entity_id=alert.id,
           ip=client_ip(request))
    db.commit()
    return alert


@router.get("/audit-logs", response_model=Page[AuditLogOut])
def audit_logs(p: PageParams = Depends(), action: str | None = Query(None, max_length=64),
               actor_user_id: uuid.UUID | None = None,
               _: User = Depends(require_permission(Perm.AUDIT_READ)), db: Session = Depends(get_db)):
    conds = []
    if action:
        conds.append(AuditLog.action == action)
    if actor_user_id:
        conds.append(AuditLog.actor_user_id == actor_user_id)
    total = db.scalar(select(func.count()).select_from(AuditLog).where(*conds))
    rows = db.scalars(select(AuditLog).where(*conds).order_by(AuditLog.created_at.desc()).offset(p.offset)
                      .limit(p.page_size)).all()
    return p.wrap([AuditLogOut.model_validate(r) for r in rows], total)


@router.post("/reconciliation/run", response_model=ReconciliationOut)
def run_reconciliation(actor: User = Depends(require_permission(Perm.RECONCILIATION_RUN)),
                       db: Session = Depends(get_db)):
    return ReconciliationService(db).run(actor.id)
