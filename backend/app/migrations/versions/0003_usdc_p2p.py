"""USDC como moeda única + câmbio fixo + parceiros e ordens P2P.

down_revision é lido do ficheiro 0002 (para não depender do id exato). Se preferir, substitua pelo literal.
"""
import re
from pathlib import Path

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

_prev = Path(__file__).with_name("0002_ledger_immutability.py").read_text(encoding="utf-8")
down_revision = re.search(r"^revision\s*(?::[^=]+)?=\s*[\"']([^\"']+)[\"']", _prev, re.M).group(1)
revision = "0003_usdc_p2p"
branch_labels = None
depends_on = None

CCY_TABLES = ["wallets", "ledger_accounts", "ledger_transactions", "deposits", "withdrawals", "payments",
              "financial_transactions"]
NEW_ENUM_VALUES = [("ledger_accounts", "kind", ["PLATFORM_FEES"]),
                   ("ledger_transactions", "type", ["P2P_ESCROW_HOLD", "P2P_ESCROW_RELEASE", "P2P_SETTLEMENT"])]


def _p2p_tables():
    import app.models  # noqa: F401
    from app.models import p2p as m
    return [m.FxRate.__table__, m.FxRateHistory.__table__, m.PaymentMethod.__table__, m.PartnerProfile.__table__,
            m.PartnerMethod.__table__, m.P2POrder.__table__, m.P2POrderOffer.__table__, m.P2PDispute.__table__]


def upgrade() -> None:
    bind = op.get_bind()
    for t in CCY_TABLES:  # "USDC" tem 4 letras
        with op.batch_alter_table(t) as b:
            b.alter_column("currency", existing_type=sa.String(3), type_=sa.String(8), existing_nullable=False)
    insp = sa.inspect(bind)
    for table, col, values in NEW_ENUM_VALUES:  # novos valores de enum (nativo ou varchar)
        info = next(c for c in insp.get_columns(table) if c["name"] == col)
        typ = info["type"]
        if bind.dialect.name == "postgresql" and isinstance(typ, postgresql.ENUM):
            for v in values:
                op.execute(f"ALTER TYPE {typ.name} ADD VALUE IF NOT EXISTS '{v}'")
        elif isinstance(typ, sa.String) and (typ.length or 0) < 32:
            with op.batch_alter_table(table) as b:
                b.alter_column(col, existing_type=typ, type_=sa.String(32), existing_nullable=False)
    from app.database.base import Base
    Base.metadata.create_all(bind, tables=_p2p_tables())


def downgrade() -> None:
    bind = op.get_bind()
    from app.database.base import Base
    Base.metadata.drop_all(bind, tables=_p2p_tables())
