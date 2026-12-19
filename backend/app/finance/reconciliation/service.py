"""Reconciliação interna do ledger. A reconciliação com extratos do fornecedor depende de um fornecedor real."""
import uuid

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.audit.service import record
from app.core.constants import (DepositStatus, EntryDirection, LedgerAccountKind, LedgerAccountType, WithdrawalStatus)
from app.finance.ledger.service import LedgerService
from app.models.finance import Deposit, LedgerAccount, LedgerEntry, LedgerTransaction, Wallet, Withdrawal
from app.models.system import ReconciliationRun


class ReconciliationService:
    def __init__(self, db: Session):
        self.db = db
        self.ledger = LedgerService(db)

    def run(self, triggered_by: uuid.UUID | None = None) -> ReconciliationRun:
        issues: list[dict] = []
        checked: dict[str, int] = {}

        # 1) Cada lançamento está equilibrado
        signed = case((LedgerEntry.direction == EntryDirection.DEBIT, LedgerEntry.amount), else_=-LedgerEntry.amount)
        rows = self.db.execute(select(LedgerEntry.transaction_id, func.sum(signed))
                               .group_by(LedgerEntry.transaction_id)).all()
        checked["ledger_transactions"] = len(rows)
        issues += [{"check": "UNBALANCED_TRANSACTION", "transaction_id": str(t), "diff": str(d)}
                   for t, d in rows if round(float(d), 4) != 0]

        # 2) Por moeda: ativos == passivos
        per_ccy: dict[str, float] = {}
        for ccy, total in self.db.execute(select(LedgerAccount.currency, func.sum(signed))
                                          .join(LedgerEntry, LedgerEntry.account_id == LedgerAccount.id)
                                          .group_by(LedgerAccount.currency)):
            per_ccy[ccy] = float(total)
        issues += [{"check": "CURRENCY_NOT_BALANCED", "currency": c, "diff": str(v)}
                   for c, v in per_ccy.items() if round(v, 4) != 0]

        # 3) Nenhuma conta de carteira negativa + 5) reservado == levantamentos em curso
        wallets = self.db.scalars(select(Wallet)).all()
        checked["wallets"] = len(wallets)
        for w in wallets:
            avail, reserved = self.ledger.wallet_balances(w.id)
            if avail < 0 or reserved < 0:
                issues.append({"check": "NEGATIVE_BALANCE", "wallet_id": str(w.id),
                               "available": str(avail), "reserved": str(reserved)})
            in_flight = self.db.scalar(select(func.coalesce(func.sum(Withdrawal.amount), 0)).where(
                Withdrawal.wallet_id == w.id,
                Withdrawal.status.in_([WithdrawalStatus.PENDING_REVIEW, WithdrawalStatus.PROCESSING])))
            if round(float(in_flight) - float(reserved), 4) != 0:
                issues.append({"check": "RESERVED_MISMATCH", "wallet_id": str(w.id), "reserved": str(reserved),
                               "in_flight_withdrawals": str(in_flight)})

        # 4) Operações concluídas têm lançamento correspondente
        refs = set(self.db.scalars(select(LedgerTransaction.reference)))
        for d in self.db.scalars(select(Deposit).where(Deposit.status == DepositStatus.COMPLETED)):
            if f"deposit:{d.id}" not in refs:
                issues.append({"check": "DEPOSIT_WITHOUT_LEDGER", "deposit_id": str(d.id)})
        for w in self.db.scalars(select(Withdrawal).where(Withdrawal.status == WithdrawalStatus.COMPLETED)):
            if f"wd:{w.id}:settle" not in refs:
                issues.append({"check": "WITHDRAWAL_WITHOUT_SETTLEMENT", "withdrawal_id": str(w.id)})

        run = ReconciliationRun(triggered_by=triggered_by, ok=not issues, checked=checked, discrepancies=issues)
        self.db.add(run)
        record(self.db, action="reconciliation.run", actor_id=triggered_by, entity_type="reconciliation",
               details={"ok": not issues, "issues": len(issues)})
        self.db.commit()
        return run
