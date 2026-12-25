from patrimonio_core.errors import NotFoundError
from patrimonio_core.models import (
    AccountPerformance,
    AccountValuation,
    ValuationPoint,
    ValuationReport,
)
from patrimonio_core.schemas import AccountValuationCreate
from patrimonio_core.services.accounts import require_account
from patrimonio_core.services.balances import ledger_balance
from patrimonio_core.storage import Storage


def record_valuation(
    account_id: int, data: AccountValuationCreate, storage: Storage
) -> AccountValuation:
    """Record the balance for a period, replacing any previous one."""
    require_account(account_id, storage)
    valuation = storage.valuations.get((account_id, data.period)) or AccountValuation(
        account_id=account_id, period=data.period, balance_cents=data.balance_cents
    )
    return storage.valuations.save(
        valuation.model_copy(update={"balance_cents": data.balance_cents})
    )


def delete_valuation(account_id: int, period: str, storage: Storage) -> None:
    if storage.valuations.get((account_id, period)) is None:
        raise NotFoundError(f"No valuation for account {account_id} in {period}")
    storage.valuations.delete((account_id, period))


def list_valuations(account_id: int, storage: Storage) -> list[AccountValuation]:
    return storage.valuations.for_account(account_id)


def latest_valuation(account_id: int, storage: Storage) -> AccountValuation | None:
    rows = storage.valuations.for_account(account_id)
    return rows[-1] if rows else None


def net_contributed_cents(account_id: int, storage: Storage) -> int:
    """Cost basis: opening balance + all-time net ledger flow (money actually put in/taken out)."""
    return ledger_balance(account_id, storage)


def performance(account_id: int, storage: Storage) -> AccountPerformance | None:
    """None if the account has no recorded valuation yet."""
    latest = latest_valuation(account_id, storage)
    if latest is None:
        return None
    contributed = net_contributed_cents(account_id, storage)
    gain = latest.balance_cents - contributed
    return AccountPerformance(
        market_value_cents=latest.balance_cents,
        net_contributed_cents=contributed,
        unrealized_gain_cents=gain,
        unrealized_gain_pct=gain / contributed if contributed > 0 else None,
    )


def valuation_history(account_id: int, storage: Storage) -> list[ValuationPoint]:
    result: list[ValuationPoint] = []
    prev_balance: int | None = None
    for row in storage.valuations.for_account(account_id):
        contributions = storage.txns.net_flow(
            account_id, start=f"{row.period}-01", end=f"{row.period}-31"
        )
        gain = 0
        gain_pct = None
        if prev_balance is not None:
            gain = (row.balance_cents - prev_balance) - contributions
            gain_pct = gain / prev_balance if prev_balance > 0 else None
        result.append(
            ValuationPoint(
                period=row.period,
                balance_cents=row.balance_cents,
                contributions_cents=contributions,
                gain_cents=gain,
                gain_pct=gain_pct,
            )
        )
        prev_balance = row.balance_cents
    return result


def report(account_id: int, storage: Storage) -> ValuationReport:
    require_account(account_id, storage)
    return ValuationReport(
        history=valuation_history(account_id, storage),
        performance=performance(account_id, storage),
    )
