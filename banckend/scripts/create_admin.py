"""Cria (ou promove) um administrador. Uso: ADMIN_EMAIL=... ADMIN_PASSWORD=... python scripts/create_admin.py
A palavra-passe vem do ambiente/prompt; nunca é guardada em ficheiros."""
import getpass
import os
import sys
from datetime import UTC, datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from sqlalchemy import select  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.core.constants import AccountStatus, RoleName  # noqa: E402
from app.core.security import hash_password, validate_password_policy  # noqa: E402
from app.database.connection import create_db_engine  # noqa: E402
from app.database.session import create_session_factory  # noqa: E402
from app.models.user import User  # noqa: E402
from app.services.rbac import get_role, seed_reference_data  # noqa: E402


def main() -> None:
    email = (os.environ.get("ADMIN_EMAIL") or input("Email do administrador: ")).strip().lower()
    password = os.environ.get("ADMIN_PASSWORD") or getpass.getpass("Palavra-passe: ")
    validate_password_policy(password)
    settings = get_settings()
    with create_session_factory(create_db_engine(settings))() as db:
        seed_reference_data(db, settings)
        user = db.scalar(select(User).where(User.email == email))
        role = get_role(db, RoleName.ADMIN)
        if user:
            user.role_id = role.id
        else:
            db.add(User(email=email, password_hash=hash_password(password), full_name="Administrador", country="AO",
                        status=AccountStatus.ACTIVE, role_id=role.id, email_verified_at=datetime.now(UTC)))
        db.commit()
    print(f"Administrador pronto: {email} (ative MFA após o primeiro login)")


if __name__ == "__main__":
    main()
