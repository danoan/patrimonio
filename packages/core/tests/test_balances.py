import pytest

from patrimonio_core.models import Account, AccountValuation, Txn
from patrimonio_core.services.balances import balance, grand_total, ledger_balance, tier_totals
from patrimonio_core.storage import Storage


def _make_account(
    storage: Storage,
    code: str,
    tier: str,
    opening: int = 0,
) -> Account:
    a = Account(
        code=code,
        name=code,
        tier=tier,
        account_type="savings",
        opening_cents=opening,
        opening_date="2024-01-01",
    )
    return storage.accounts.save(a)


def _inflow(storage: Storage, account_id: int, amount: int) -> None:
    t = Txn(
        date="2024-02-01",
        to_account=account_id,
        amount_cents=amount,
        created_at="2024-02-01T00:00:00",
    )
    t = storage.txns.save(t)


def _outflow(storage: Storage, account_id: int, amount: int) -> None:
    t = Txn(
        date="2024-02-01",
        from_account=account_id,
        amount_cents=amount,
        created_at="2024-02-01T00:00:00",
    )
    t = storage.txns.save(t)


@pytest.mark.unit
def test_balance_opening_only(storage: Storage) -> None:
    a = _make_account(storage, "T1", "immediate", opening=10_000)
    assert balance(a.id, storage) == 10_000


@pytest.mark.unit
def test_balance_opening_plus_inflow(storage: Storage) -> None:
    a = _make_account(storage, "T2", "immediate", opening=5_000)
    _inflow(storage, a.id, 3_000)
    assert balance(a.id, storage) == 8_000


@pytest.mark.unit
def test_balance_formula(storage: Storage) -> None:
    """balance = opening + Σ inflows − Σ outflows"""
    a = _make_account(storage, "T3", "immediate", opening=10_000)
    _inflow(storage, a.id, 2_000)
    _inflow(storage, a.id, 3_000)
    _outflow(storage, a.id, 1_500)
    expected = 10_000 + 2_000 + 3_000 - 1_500
    assert balance(a.id, storage) == expected


@pytest.mark.unit
def test_tier_totals(storage: Storage) -> None:
    _make_account(storage, "I1", "immediate", opening=100_00)
    _make_account(storage, "D1", "deferred", opening=200_00)
    _make_account(storage, "A1", "allocated", opening=300_00)
    totals = tier_totals(storage)
    assert totals["immediate"] == 10000
    assert totals["deferred"] == 20000
    assert totals["allocated"] == 30000


@pytest.mark.unit
def test_grand_total(storage: Storage) -> None:
    _make_account(storage, "X1", "immediate", opening=1_000)
    _make_account(storage, "X2", "deferred", opening=2_000)
    assert grand_total(storage) == 3_000


@pytest.mark.unit
def test_balance_nonexistent_account_raises(storage: Storage) -> None:
    with pytest.raises(ValueError, match="not found"):
        balance(9999, storage)


@pytest.mark.unit
def test_balance_uses_latest_valuation_when_present(storage: Storage) -> None:
    a = _make_account(storage, "V1", "deferred", opening=10_000)
    _inflow(storage, a.id, 5_000)
    storage.valuations.save(
        AccountValuation(account_id=a.id, period="2024-01", balance_cents=9_000)
    )
    storage.valuations.save(
        AccountValuation(account_id=a.id, period="2024-02", balance_cents=12_500)
    )
    # ledger says 15_000; the latest recorded valuation wins instead
    assert balance(a.id, storage) == 12_500


@pytest.mark.unit
def test_ledger_balance_ignores_valuations(storage: Storage) -> None:
    a = _make_account(storage, "V2", "deferred", opening=10_000)
    storage.valuations.save(AccountValuation(account_id=a.id, period="2024-01", balance_cents=1))
    assert ledger_balance(a.id, storage) == 10_000


@pytest.mark.unit
def test_transfer_between_accounts(storage: Storage) -> None:
    """A transfer: no net change in grand total."""
    src = _make_account(storage, "SRC", "immediate", opening=5_000)
    dst = _make_account(storage, "DST", "immediate", opening=0)
    t = Txn(
        date="2024-02-01",
        from_account=src.id,
        to_account=dst.id,
        amount_cents=2_000,
        created_at="2024-02-01T00:00:00",
    )
    t = storage.txns.save(t)

    assert balance(src.id, storage) == 3_000
    assert balance(dst.id, storage) == 2_000
    assert grand_total(storage) == 5_000  # net unchanged


@pytest.mark.unit
def test_ledger_balance_as_of_period_excludes_later_txns(storage: Storage) -> None:
    a = _make_account(storage, "H1", "immediate", opening=1_000)
    t1 = Txn(date="2024-02-15", to_account=a.id, amount_cents=500, created_at="2024-02-15T00:00:00")
    t2 = Txn(date="2024-03-15", to_account=a.id, amount_cents=700, created_at="2024-03-15T00:00:00")
    t1 = storage.txns.save(t1)
    t2 = storage.txns.save(t2)

    assert ledger_balance(a.id, storage, as_of_period="2024-02") == 1_500
    assert ledger_balance(a.id, storage, as_of_period="2024-03") == 2_200
    assert ledger_balance(a.id, storage) == 2_200


@pytest.mark.unit
def test_balance_as_of_period_ignores_future_valuations(storage: Storage) -> None:
    a = _make_account(storage, "H2", "deferred", opening=10_000)
    storage.valuations.save(
        AccountValuation(account_id=a.id, period="2024-01", balance_cents=9_000)
    )
    storage.valuations.save(
        AccountValuation(account_id=a.id, period="2024-03", balance_cents=12_500)
    )

    assert balance(a.id, storage, as_of_period="2024-01") == 9_000
    assert balance(a.id, storage, as_of_period="2024-02") == 9_000
    assert balance(a.id, storage, as_of_period="2024-03") == 12_500


@pytest.mark.unit
def test_balance_as_of_period_before_opening_is_zero(storage: Storage) -> None:
    a = Account(
        code="H3", name="H3", tier="immediate", opening_cents=5_000, opening_date="2024-06-15"
    )
    a = storage.accounts.save(a)

    assert balance(a.id, storage, as_of_period="2024-05") == 0
    assert balance(a.id, storage, as_of_period="2024-06") == 5_000


@pytest.mark.unit
def test_tier_totals_as_of_period(storage: Storage) -> None:
    a = _make_account(storage, "H4", "immediate", opening=1_000)
    _inflow(storage, a.id, 500)  # dated 2024-02-01, see _inflow helper
    totals_before = tier_totals(storage, as_of_period="2024-01")
    totals_after = tier_totals(storage, as_of_period="2024-02")
    assert totals_before["immediate"] == 1_000
    assert totals_after["immediate"] == 1_500


@pytest.mark.unit
def test_grand_total_as_of_period(storage: Storage) -> None:
    a = _make_account(storage, "H5", "immediate", opening=1_000)
    _inflow(storage, a.id, 500)
    assert grand_total(storage, as_of_period="2024-01") == 1_000
    assert grand_total(storage, as_of_period="2024-02") == 1_500


@pytest.mark.unit
def test_checking_accounts_excluded_from_totals(storage: Storage) -> None:
    _make_account(storage, "S1", "immediate", opening=1_000)
    checking = Account(
        code="C1",
        name="C1",
        tier="immediate",
        account_type="checking",
        opening_cents=5_000,
        opening_date="2024-01-01",
    )
    checking = storage.accounts.save(checking)
    assert tier_totals(storage)["immediate"] == 1_000
    assert grand_total(storage) == 1_000
    assert balance(checking.id, storage) == 5_000
