from patrimonio_core.models import TIERS, MonthlyNetworth, NetworthSnapshot
from patrimonio_core.periods import current_period, periods_between
from patrimonio_core.services import balances
from patrimonio_core.storage import Storage


def _cached_totals(period: str, storage: Storage) -> dict[str, int] | None:
    totals: dict[str, int] = {}
    for tier in TIERS:
        snapshot = storage.networth_snapshots.get((period, tier))
        if snapshot is None:
            return None
        totals[tier] = snapshot.total_cents
    return totals


def _store_snapshot(period: str, totals: dict[str, int], storage: Storage) -> None:
    for tier in TIERS:
        storage.networth_snapshots.save(
            NetworthSnapshot(period=period, tier=tier, total_cents=totals[tier])
        )


def monthly_history(storage: Storage) -> list[MonthlyNetworth]:
    """
    Historical net worth by month, from the earliest account/txn to the current month.

    Closed (past) months are cached in `NetworthSnapshot` after first
    computation. The current, still-open month is always recomputed live, as of today
    like the current totals.
    """
    dates = [a.opening_date for a in storage.accounts.all()]
    first_txn_date = storage.txns.first_date()
    if first_txn_date is not None:
        dates.append(first_txn_date)
    if not dates:
        return []

    this_period = current_period()
    result: list[MonthlyNetworth] = []
    for period in periods_between(min(dates)[:7], this_period):
        if period == this_period:
            totals = balances.tier_totals(storage)
        else:
            totals = _cached_totals(period, storage)
            if totals is None:
                totals = balances.tier_totals(storage, as_of_period=period)
                _store_snapshot(period, totals, storage)
        result.append(
            MonthlyNetworth(period=period, tier_totals=totals, grand_total=sum(totals.values()))
        )
    return result
