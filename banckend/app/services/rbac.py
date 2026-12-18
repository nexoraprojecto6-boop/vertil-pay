"""Seed idempotente de funções/permissões, fornecedores e contas de sistema."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.constants import RoleName
from app.core.permissions import ROLE_PERMISSIONS, Perm
from app.finance.ledger.service import LedgerService
from app.models.system import ProviderIntegration
from app.models.user import Permission, Role


def seed_reference_data(db: Session, settings: Settings) -> None:
    perms = {p.code: p for p in db.scalars(select(Permission))}
    for perm in Perm:
        if perm.value not in perms:
            perms[perm.value] = Permission(code=perm.value)
            db.add(perms[perm.value])
    db.flush()
    roles = {r.name: r for r in db.scalars(select(Role))}
    for name, allowed in ROLE_PERMISSIONS.items():
        role = roles.get(name.value) or Role(name=name.value)
        if role.name not in roles:
            db.add(role)
            role.permissions = []
        existing = {p.code for p in role.permissions}
        role.permissions.extend(perms[p.value] for p in allowed if p.value not in existing)
    ledger = LedgerService(db)
    for ccy in settings.supported_currencies:
        ledger.system_account(ccy)
    for name, kind in (("mock", "PAYMENT"), ("mock-identity", "IDENTITY")):
        if settings.allow_mock_providers and not db.scalar(select(ProviderIntegration).where(
                ProviderIntegration.name == name)):
            db.add(ProviderIntegration(name=name, kind=kind, environment="MOCK"))
    db.commit()


def get_role(db: Session, name: RoleName) -> Role:
    return db.scalars(select(Role).where(Role.name == name.value)).one()
