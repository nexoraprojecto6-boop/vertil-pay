"""Onboarding (país, dados pessoais, Google, telefone) + categorias de métodos + dados do pagador P2P.

Idempotente: a 0003 cria as tabelas P2P com os modelos atuais, por isso numa base nova algumas colunas já existem."""
import sqlalchemy as sa
from alembic import op

revision = "0004_onboarding"
down_revision = "0003_usdc_p2p"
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
    _add("users",
         sa.Column("first_name", sa.String(100)), sa.Column("last_name", sa.String(100)),
         sa.Column("birth_date", sa.Date()), sa.Column("birth_country", sa.String(2)),
         sa.Column("terms_accepted_at", _TS), sa.Column("terms_version", sa.String(16)),
         sa.Column("phone_verified_at", _TS), sa.Column("onboarding_completed_at", _TS),
         sa.Column("google_sub", sa.String(64)), sa.Column("display_currency", sa.String(8)))
    op.create_index("ix_users_google_sub", "users", ["google_sub"], unique=True, if_not_exists=True)
    # utilizadores anteriores já tinham país e nome: não ficam presos no onboarding
    op.execute("UPDATE users SET onboarding_completed_at = created_at "
               "WHERE country <> 'ZZ' AND onboarding_completed_at IS NULL")

    _add("payment_methods", sa.Column("category", sa.String(16), nullable=False, server_default="BANK"),
         sa.Column("network", sa.String(32)))
    _add("p2p_orders", sa.Column("payer_details", sa.JSON()))

    import app.models  # noqa: F401
    from app.database.base import Base
    from app.models import onboarding
    Base.metadata.create_all(bind, tables=[onboarding.PhoneVerification.__table__])


def downgrade() -> None:
    bind = op.get_bind()
    from app.models import onboarding
    onboarding.PhoneVerification.__table__.drop(bind, checkfirst=True)
    _drop("p2p_orders", "payer_details")
    _drop("payment_methods", "network", "category")
    op.drop_index("ix_users_google_sub", table_name="users", if_exists=True)
    _drop("users", "display_currency", "google_sub", "onboarding_completed_at", "phone_verified_at", "terms_version",
          "terms_accepted_at", "birth_country", "birth_date", "last_name", "first_name")
