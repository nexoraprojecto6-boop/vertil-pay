import uuid
from decimal import Decimal

import pytest
from sqlalchemy import select, update

from app.core.constants import EntryDirection, LedgerAccountKind, LedgerTxType
from app.finance.ledger.service import LedgerError, LedgerService, credit, debit
from app.finance.wallets.service import WalletService
from app.models.finance import LedgerEntry, LedgerTransaction, Wallet
from app.models.user import User

D = Decimal


@pytest.fixture
def ledger_env(app, h, db):
    h.signup("l@example.com")
    user = db.scalar(select(User).where(User.email == "l@example.com"))
    wallet = db.scalar(select(Wallet).where(Wallet.user_id == user.id))
    led = LedgerService(db)
    return led, wallet, led.wallet_accounts(wallet.id), led.system_account(wallet.currency)


def test_balanced_posting_updates_derived_balance(ledger_env, db):
    led, wallet, acc, system = ledger_env
    led.post(reference="t1", tx_type=LedgerTxType.DEPOSIT, currency="AOA",
             entries=[debit(system, D("100.00")), credit(acc[LedgerAccountKind.WALLET_AVAILABLE], D("100.00"))])
    db.commit()
    assert led.wallet_balances(wallet.id) == (D("100.00"), D("0.00"))
    assert led.account_balance(system) == D("100.00")  # ativo: saldo a débito


def test_unbalanced_or_invalid_entries_rejected(ledger_env):
    led, wallet, acc, system = ledger_env
    a = acc[LedgerAccountKind.WALLET_AVAILABLE]
    with pytest.raises(LedgerError):
        led.post(reference="bad1", tx_type=LedgerTxType.DEPOSIT, currency="AOA",
                 entries=[debit(system, D("100.00")), credit(a, D("99.99"))])
    with pytest.raises(LedgerError):
        led.post(reference="bad2", tx_type=LedgerTxType.DEPOSIT, currency="AOA", entries=[debit(system, D("1"))])
    with pytest.raises(LedgerError):
        led.post(reference="bad3", tx_type=LedgerTxType.DEPOSIT, currency="AOA",
                 entries=[debit(system, D("1.005")), credit(a, D("1.005"))])
    with pytest.raises(LedgerError):
        led.post(reference="bad4", tx_type=LedgerTxType.DEPOSIT, currency="USD",
                 entries=[debit(system, D("1")), credit(a, D("1"))])


def test_confirmed_ledger_records_are_immutable(ledger_env, db):
    led, wallet, acc, system = ledger_env
    tx = led.post(reference="imm", tx_type=LedgerTxType.DEPOSIT, currency="AOA",
                  entries=[debit(system, D("5.00")), credit(acc[LedgerAccountKind.WALLET_AVAILABLE], D("5.00"))])
    db.commit()
    entry = db.scalar(select(LedgerEntry).where(LedgerEntry.transaction_id == tx.id))
    entry.amount = D("999.00")
    with pytest.raises(RuntimeError):
        db.flush()
    db.rollback()
    tx = db.get(LedgerTransaction, tx.id)
    db.delete(tx)
    with pytest.raises(RuntimeError):
        db.flush()
    db.rollback()


def test_reversal_creates_opposite_entries_once(ledger_env, db):
    led, wallet, acc, system = ledger_env
    a = acc[LedgerAccountKind.WALLET_AVAILABLE]
    tx = led.post(reference="orig", tx_type=LedgerTxType.DEPOSIT, currency="AOA",
                  entries=[debit(system, D("50.00")), credit(a, D("50.00"))])
    led.reverse(tx, reference="orig:rev", description="teste")
    db.commit()
    assert led.wallet_balances(wallet.id)[0] == D("0.00")
    with pytest.raises(Exception):  # segunda reversão do mesmo lançamento (reverses_id único)
        led.reverse(tx, reference="orig:rev2", description="duplicada")
        db.commit()
    db.rollback()


def test_duplicate_reference_rejected(ledger_env, db):
    led, wallet, acc, system = ledger_env
    a = acc[LedgerAccountKind.WALLET_AVAILABLE]
    kw = dict(reference="dup", tx_type=LedgerTxType.DEPOSIT, currency="AOA",
              entries=[debit(system, D("1.00")), credit(a, D("1.00"))])
    led.post(**kw)
    db.commit()
    with pytest.raises(Exception):
        led.post(**kw)
    db.rollback()
