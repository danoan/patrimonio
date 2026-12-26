from datetime import date, timedelta

import pytest

from patrimonio_core.models import Account, Txn
from patrimonio_core.services.balances import grand_total
from patrimonio_core.services.networth import monthly_history
from patrimonio_core.storage import Storage


def _make_account(storage: Storage, code: str, tier: str, opening: int = 0) -> Account:
    a = Account(
        code=code,
        name=code,
        tier=tier,
        account_type="savings",
        opening_cents=opening,
        opening_date="2024-01-01",
    )
    return storage.accounts.save(a)


def _txn(storage: Storage, date: str, to_account: int, amount: int) -> None:
    storage.txns.save(
        Txn(date=date, to_account=to_account, amount_cents=amount, created_at=f"{date}T00:00:00")
    )


@pytest.mark.unit
def test_monthly_history_empty_when_no_txns(storage: Storage) -> None:
    assert monthly_history(storage) == []


@pytest.mark.unit
def test_monthly_history_spans_from_first_txn_to_current_month(storage: Storage) -> None:
    a = _make_account(storage, "MH1", "immediate", opening=1_000)
    _txn(storage, "2024-01-15", a.id, 500)

    history = monthly_history(storage)
    periods = [h.period for h in history]
    current_period = f"{date.today().year}-{date.today().month:02d}"
    assert periods[0] == "2024-01"
    assert periods[-1] == current_period
    assert "2024-02" in periods  # months with no activity are still included


@pytest.mark.unit
def test_monthly_history_totals_grow_only_after_txn_month(storage: Storage) -> None:
    a = _make_account(storage, "MH2", "immediate", opening=1_000)
    _txn(storage, "2024-03-10", a.id, 2_000)

    history = {h.period: h for h in monthly_history(storage)}
    assert history["2024-01"].tier_totals["immediate"] == 1_000
    assert history["2024-02"].tier_totals["immediate"] == 1_000
    assert history["2024-03"].tier_totals["immediate"] == 3_000
    assert history["2024-03"].grand_total == 3_000


@pytest.mark.unit
def test_monthly_history_caches_closed_months(storage: Storage) -> None:
    a = _make_account(storage, "MH3", "immediate", opening=1_000)
    _txn(storage, "2024-01-10", a.id, 2_000)

    history = monthly_history(storage)
    closed_periods = [h.period for h in history[:-1]]
    assert closed_periods  # at least one closed month exists
    snapshots = [s for s in storage.networth_snapshots.all() if s.period in closed_periods]
    # 3 tiers cached per closed period
    assert len(snapshots) == 3 * len(closed_periods)


@pytest.mark.unit
def test_monthly_history_current_month_not_cached(storage: Storage) -> None:
    a = _make_account(storage, "MH4", "immediate", opening=1_000)
    _txn(storage, "2024-01-10", a.id, 2_000)

    monthly_history(storage)
    current_period = f"{date.today().year}-{date.today().month:02d}"
    assert all(s.period != current_period for s in storage.networth_snapshots.all())


@pytest.mark.unit
def test_monthly_history_uses_cache_over_recompute(storage: Storage) -> None:
    a = _make_account(storage, "MH5", "immediate", opening=1_000)
    _txn(storage, "2024-01-10", a.id, 2_000)

    monthly_history(storage)  # populates cache for 2024-01
    # Tamper with the cached snapshot directly; a correct cache-hit returns this
    # tampered value instead of recomputing from the ledger.
    cached = storage.networth_snapshots.get(("2024-01", "immediate"))
    assert cached is not None
    storage.networth_snapshots.save(cached.model_copy(update={"total_cents": 999_999}))

    history = {h.period: h for h in monthly_history(storage)}
    assert history["2024-01"].tier_totals["immediate"] == 999_999


@pytest.mark.unit
def test_monthly_history_ends_with_the_current_total(storage: Storage) -> None:
    a = _make_account(storage, "MH6", "immediate", opening=1_000)
    _txn(storage, date.today().isoformat(), a.id, 500)
    _txn(storage, (date.today() + timedelta(days=1)).isoformat(), a.id, 2_000)

    assert monthly_history(storage)[-1].grand_total == grand_total(storage) == 1_500
