import pytest

from patrimonio_core.models import Account, Txn
from patrimonio_core.periods import current_period, next_period
from patrimonio_core.schemas import AccountCreate, AccountValuationCreate
from patrimonio_core.services.accounts import create_account
from patrimonio_core.services.balances import valuation_as_of
from patrimonio_core.services.valuations import (
    delete_valuation,
    list_valuations,
    net_contributed_cents,
    performance,
    record_valuation,
    valuation_history,
)
from patrimonio_core.storage import Storage


def _seed_account(storage: Storage, code: str = "AV1", opening: int = 0) -> Account:
    return create_account(
        AccountCreate(
            code=code, name=code, tier="deferred", opening_date="2024-01-01", opening_cents=opening
        ),
        storage,
    )


def _deposit(storage: Storage, account_id: int, date: str, amount: int) -> None:
    storage.txns.save(Txn(date=date, to_account=account_id, amount_cents=amount))


@pytest.mark.unit
def test_record_valuation_creates_row(storage: Storage) -> None:
    acc = _seed_account(storage)
    v = record_valuation(
        acc.id,
        AccountValuationCreate(period="2024-01", balance_cents=10_000),
        storage,
    )
    assert v.account_id == acc.id
    assert v.period == "2024-01"
    assert v.balance_cents == 10_000


@pytest.mark.unit
def test_record_valuation_upserts_same_period(storage: Storage) -> None:
    acc = _seed_account(storage)
    record_valuation(
        acc.id,
        AccountValuationCreate(period="2024-01", balance_cents=10_000),
        storage,
    )
    record_valuation(
        acc.id,
        AccountValuationCreate(period="2024-01", balance_cents=12_000),
        storage,
    )
    rows = list_valuations(acc.id, storage)
    assert len(rows) == 1
    assert rows[0].balance_cents == 12_000


@pytest.mark.unit
def test_record_valuation_missing_account_raises(storage: Storage) -> None:
    with pytest.raises(ValueError, match="not found"):
        record_valuation(
            9999, AccountValuationCreate(period="2024-01", balance_cents=1_000), storage
        )


@pytest.mark.unit
def test_delete_valuation_removes_row(storage: Storage) -> None:
    acc = _seed_account(storage)
    record_valuation(
        acc.id,
        AccountValuationCreate(period="2024-01", balance_cents=10_000),
        storage,
    )
    delete_valuation(acc.id, "2024-01", storage)
    assert list_valuations(acc.id, storage) == []


@pytest.mark.unit
def test_delete_valuation_missing_raises(storage: Storage) -> None:
    acc = _seed_account(storage)
    with pytest.raises(ValueError, match="No valuation"):
        delete_valuation(acc.id, "2024-01", storage)


@pytest.mark.unit
def test_list_valuations_ordered_by_period(storage: Storage) -> None:
    acc = _seed_account(storage)
    record_valuation(acc.id, AccountValuationCreate(period="2024-03", balance_cents=3_000), storage)
    record_valuation(acc.id, AccountValuationCreate(period="2024-01", balance_cents=1_000), storage)
    record_valuation(acc.id, AccountValuationCreate(period="2024-02", balance_cents=2_000), storage)
    rows = list_valuations(acc.id, storage)
    assert [r.period for r in rows] == ["2024-01", "2024-02", "2024-03"]


@pytest.mark.unit
def test_latest_valuation_returns_most_recent(storage: Storage) -> None:
    acc = _seed_account(storage)
    record_valuation(acc.id, AccountValuationCreate(period="2024-01", balance_cents=1_000), storage)
    record_valuation(acc.id, AccountValuationCreate(period="2024-02", balance_cents=2_000), storage)
    latest = valuation_as_of(acc.id, storage)
    assert latest is not None
    assert latest.period == "2024-02"


@pytest.mark.unit
def test_latest_valuation_none_when_empty(storage: Storage) -> None:
    acc = _seed_account(storage)
    assert valuation_as_of(acc.id, storage) is None


@pytest.mark.unit
def test_net_contributed_cents_matches_ledger(storage: Storage) -> None:
    acc = _seed_account(storage, opening=5_000)
    _deposit(storage, acc.id, "2024-01-10", 2_000)
    assert net_contributed_cents(acc.id, storage) == 7_000


@pytest.mark.unit
def test_performance_none_without_valuation(storage: Storage) -> None:
    acc = _seed_account(storage)
    assert performance(acc.id, storage) is None


@pytest.mark.unit
def test_performance_computes_unrealized_gain(storage: Storage) -> None:
    acc = _seed_account(storage, opening=10_000)
    record_valuation(
        acc.id,
        AccountValuationCreate(period="2024-01", balance_cents=11_000),
        storage,
    )
    perf = performance(acc.id, storage)
    assert perf is not None
    assert perf.market_value_cents == 11_000
    assert perf.net_contributed_cents == 10_000
    assert perf.unrealized_gain_cents == 1_000
    assert perf.unrealized_gain_pct == pytest.approx(0.1)


@pytest.mark.unit
def test_valuation_history_first_point_has_no_gain(storage: Storage) -> None:
    acc = _seed_account(storage, opening=10_000)
    record_valuation(
        acc.id,
        AccountValuationCreate(period="2024-01", balance_cents=10_500),
        storage,
    )
    history = valuation_history(acc.id, storage)
    assert len(history) == 1
    assert history[0].gain_cents == 0
    assert history[0].gain_pct is None


@pytest.mark.unit
def test_valuation_history_gain_excludes_contributions(storage: Storage) -> None:
    """Deposit 1000 mid-month; the rest of the delta is market gain."""
    acc = _seed_account(storage, opening=10_000)
    record_valuation(
        acc.id,
        AccountValuationCreate(period="2024-01", balance_cents=10_000),
        storage,
    )
    _deposit(storage, acc.id, "2024-02-10", 1_000)
    record_valuation(
        acc.id,
        AccountValuationCreate(period="2024-02", balance_cents=11_500),
        storage,
    )
    history = valuation_history(acc.id, storage)
    feb = history[1]
    assert feb.contributions_cents == 1_000
    assert feb.gain_cents == 500  # 11500 - 10000 - 1000
    assert feb.gain_pct == pytest.approx(500 / 10_000)


@pytest.mark.unit
def test_performance_leaves_out_what_is_dated_later(storage: Storage) -> None:
    acc = _seed_account(storage, opening=10_000)
    this_month, next_month = current_period(), next_period(current_period())
    for period, cents in ((this_month, 11_000), (next_month, 12_000)):
        record_valuation(
            acc.id, AccountValuationCreate(period=period, balance_cents=cents), storage
        )
    _deposit(storage, acc.id, f"{next_month}-05", 500)

    perf = performance(acc.id, storage)
    assert perf is not None
    assert (perf.market_value_cents, perf.net_contributed_cents) == (11_000, 10_000)
