"""Congelamento de parceiros, chat, comprovativos, disputas automáticas e convites.

Idempotente: numa base nova a 0003 já cria partner_profiles/p2p_disputes com as colunas dos modelos atuais."""
import sqlalchemy as sa
from alembic import op

revision = "0005_p2p_safety"
down_revision = "0004_onboarding"
branch_labels = None
depends_on = None
_TS = sa.DateTime(timezone=True)


def _cols(table: str) -> set[str]:
    return {c["name"] for c in sa.inspect(op.get_bind()).get_columns(table)}


def _add(table: str, *columns: sa.Column) -> None:
    have = _cols(table)
    missing = [c for c in columns if c.name not in have]
    if missing:
        with op.batch_alter_table(table) as b:
            for c in missing:
                b.add_column(c)


def _drop(table: str, *names: str) -> None:
    have = _cols(table)
    todo = [n for n in names if n in have]
    if todo:
        with op.batch_alter_table(table) as b:
            for n in todo:
                b.drop_column(n)


def upgrade() -> None:
    bind = op.get_bind()
    _add("users", sa.Column("referral_code", sa.String(12)),
         sa.Column("referred_by", sa.Uuid(), sa.ForeignKey("users.id")))
    op.create_index("ix_users_referral_code", "users", ["referral_code"], unique=True, if_not_exists=True)
    _add("partner_profiles", sa.Column("frozen_at", _TS),
         sa.Column("frozen_amount", sa.Numeric(20, 4), nullable=False, server_default="0"),
         sa.Column("freeze_reason", sa.String(255)))
    _add("p2p_disputes", sa.Column("auto", sa.Boolean(), nullable=False, server_default=sa.false()))
    import app.models  # noqa: F401
    from app.database.base import Base
    from app.models import p2p as m
    Base.metadata.create_all(bind, tables=[m.P2PMessage.__table__, m.P2PProof.__table__])


def downgrade() -> None:
    bind = op.get_bind()
    from app.models import p2p as m
    m.P2PProof.__table__.drop(bind, checkfirst=True)
    m.P2PMessage.__table__.drop(bind, checkfirst=True)
    _drop("p2p_disputes", "auto")
    _drop("partner_profiles", "freeze_reason", "frozen_amount", "frozen_at")
    op.drop_index("ix_users_referral_code", table_name="users", if_exists=True)
    _drop("users", "referred_by", "referral_code")
