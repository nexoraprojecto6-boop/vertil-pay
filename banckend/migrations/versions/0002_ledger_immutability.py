"""Imutabilidade do ledger ao nível da base de dados (PostgreSQL).

Revision ID: 0002
Revises: 0001
"""
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

TABLES = ("ledger_entries", "ledger_transactions")


def upgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return  # SQLite (só testes): a imutabilidade é garantida pelos eventos do ORM
    op.execute("""
        CREATE OR REPLACE FUNCTION vertil_ledger_immutable() RETURNS trigger AS $$
        BEGIN RAISE EXCEPTION 'ledger records are immutable (use reversal entries)'; END;
        $$ LANGUAGE plpgsql;
    """)
    for t in TABLES:
        op.execute(f"CREATE TRIGGER trg_{t}_immutable BEFORE UPDATE OR DELETE ON {t} "
                   f"FOR EACH ROW EXECUTE FUNCTION vertil_ledger_immutable();")


def downgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return
    for t in TABLES:
        op.execute(f"DROP TRIGGER IF EXISTS trg_{t}_immutable ON {t};")
    op.execute("DROP FUNCTION IF EXISTS vertil_ledger_immutable();")
