"""Ledger de dupla entrada. Único ponto autorizado a criar lançamentos.

Convenção: contas LIABILITY (carteiras) têm saldo = créditos - débitos;
contas ASSET (clearing do fornecedor) têm saldo = débitos - créditos.
"""
import uuid
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import case, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.constants import EntryDirection, LedgerAccountKind, LedgerAccountType, LedgerTxType
from app.core.exceptions import ConflictError, NotFoundError, UnprocessableError
from app.core.money import q
from app.models.finance import LedgerAccount, LedgerEntry, LedgerTransaction, Wallet


class LedgerError(UnprocessableError):
    code = "LEDGER_ERROR"


@dataclass(frozen=True)
class EntrySpec:
    account_id: uuid.UUID
    direction: EntryDirection
    amount: Decimal


def debit(account: LedgerAccount, amount: Decimal) -> EntrySpec:
    return EntrySpec(account.id, EntryDirection.DEBIT, amount)


def credit(account: LedgerAccount, amount: Decimal) -> EntrySpec:
    return EntrySpec(account.id, EntryDirection.CREDIT, amount)


class LedgerService:
    def __init__(self, db: Session):
        self.db = db

    # ---------- contas ----------
    def create_wallet_accounts(self, wallet: Wallet) -> dict[LedgerAccountKind, LedgerAccount]:
        accounts = {}
        for kind in (LedgerAccountKind.WALLET_AVAILABLE, LedgerAccountKind.WALLET_RESERVED):
            acc = LedgerAccount(code=f"wallet:{wallet.id}:{kind.value.lower()}", type=LedgerAccountType.LIABILITY,
                                kind=kind, currency=wallet.currency, wallet_id=wallet.id)
            self.db.add(acc)
            accounts[kind] = acc
        self.db.flush()
        return accounts

    def wallet_accounts(self, wallet_id: uuid.UUID) -> dict[LedgerAccountKind, LedgerAccount]:
        rows = self.db.scalars(select(LedgerAccount).where(LedgerAccount.wallet_id == wallet_id)).all()
        found = {a.kind: a for a in rows}
        if LedgerAccountKind.WALLET_AVAILABLE not in found or LedgerAccountKind.WALLET_RESERVED not in found:
            raise NotFoundError("Contas da carteira não encontradas.")
        return found

    def system_account(self, currency: str) -> LedgerAccount:
        code = f"system:provider_clearing:{currency}"
        acc = self.db.scalar(select(LedgerAccount).where(LedgerAccount.code == code))
        if acc:
            return acc
        acc = LedgerAccount(code=code, type=LedgerAccountType.ASSET, kind=LedgerAccountKind.PROVIDER_CLEARING,
                            currency=currency)
        try:
            with self.db.begin_nested():
                self.db.add(acc)
        except IntegrityError:  # criada em paralelo
            acc = self.db.scalar(select(LedgerAccount).where(LedgerAccount.code == code))
        return acc

    # ---------- saldos (sempre derivados das entradas) ----------
    def account_balance(self, account: LedgerAccount) -> Decimal:
        signed = case((LedgerEntry.direction == EntryDirection.CREDIT, LedgerEntry.amount),
                      else_=-LedgerEntry.amount)
        total = self.db.scalar(select(func.coalesce(func.sum(signed), 0)).where(LedgerEntry.account_id == account.id))
        total = q(Decimal(str(total)))
        return -total if account.type == LedgerAccountType.ASSET else total

    def wallet_balances(self, wallet_id: uuid.UUID) -> tuple[Decimal, Decimal]:
        acc = self.wallet_accounts(wallet_id)
        return (self.account_balance(acc[LedgerAccountKind.WALLET_AVAILABLE]),
                self.account_balance(acc[LedgerAccountKind.WALLET_RESERVED]))

    # ---------- concorrência ----------
    def lock_wallets(self, wallet_ids: list[uuid.UUID]) -> None:
        """Serializa operações na mesma carteira (UPDATE adquire bloqueio de escrita na linha).
        Ordem determinística => sem deadlocks entre pagamentos cruzados."""
        for wid in sorted(set(wallet_ids), key=str):
            res = self.db.execute(update(Wallet).where(Wallet.id == wid).values(version=Wallet.version + 1))
            if res.rowcount != 1:
                raise NotFoundError("Carteira não encontrada.")

    # ---------- lançamentos ----------
    def post(self, *, reference: str, tx_type: LedgerTxType, currency: str, entries: list[EntrySpec],
             description: str | None = None, reverses_id: uuid.UUID | None = None) -> LedgerTransaction:
        if len(entries) < 2:
            raise LedgerError("Um lançamento exige pelo menos duas entradas.")
        accounts = {a.id: a for a in self.db.scalars(
            select(LedgerAccount).where(LedgerAccount.id.in_({e.account_id for e in entries})))}
        debits = credits = Decimal("0")
        normalized = []
        for e in entries:
            acc = accounts.get(e.account_id)
            if acc is None:
                raise LedgerError("Conta inexistente.")
            if acc.currency != currency:
                raise LedgerError("Moeda da conta diferente da do lançamento.")
            amount = q(e.amount)
            if amount != e.amount or amount <= 0:
                raise LedgerError("Montante inválido (positivo, 2 casas decimais).")
            normalized.append((e, amount))
            if e.direction == EntryDirection.DEBIT:
                debits += amount
            else:
                credits += amount
        if debits != credits:
            raise LedgerError("Lançamento desequilibrado.", code="LEDGER_UNBALANCED")
        tx = LedgerTransaction(reference=reference, type=tx_type, currency=currency, description=description,
                               reverses_id=reverses_id)
        self.db.add(tx)
        try:
            self.db.flush()
        except IntegrityError as exc:
            raise ConflictError("Lançamento duplicado.", code="LEDGER_DUPLICATE") from exc
        for e, amount in normalized:
            self.db.add(LedgerEntry(transaction_id=tx.id, account_id=e.account_id, direction=e.direction,
                                    amount=amount))
        self.db.flush()
        return tx

    def reverse(self, original: LedgerTransaction, *, reference: str, description: str) -> LedgerTransaction:
        """Reversão = novo lançamento com direções invertidas (o original nunca é alterado)."""
        orig_entries = self.db.scalars(select(LedgerEntry).where(LedgerEntry.transaction_id == original.id)).all()
        flipped = [EntrySpec(e.account_id,
                             EntryDirection.CREDIT if e.direction == EntryDirection.DEBIT else EntryDirection.DEBIT,
                             e.amount) for e in orig_entries]
        return self.post(reference=reference, tx_type=LedgerTxType.REVERSAL, currency=original.currency,
                         entries=flipped, description=description, reverses_id=original.id)
