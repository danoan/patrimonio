from datetime import date

from patrimonio_core.models import TIERS, Account, AccountBalance, AccountValuation, Networth
from patrimonio_core.periods import current_period
from patrimonio_core.services.accounts import list_accounts, require_account
from patrimonio_core.storage import Storage


def ledger_balance(account_id: int, storage: Storage, as_of_period: str | None = None) -> int:
    """Raw ledger balance: opening + inflows − outflows, ignoring any recorded valuation.

    Only counts txns dated up to today or, if `as_of_period` ('YYYY-MM') is given,
    up to the end of that month — used to reconstruct a historical balance.
    """
    account = require_account(account_id, storage)
    end = date.today().isoformat() if as_of_period is None else f"{as_of_period}-31"
    return account.opening_cents + storage.txns.net_flow(account_id, end=end)


def valuation_as_of(
    account_id: int, storage: Storage, period: str | None = None
) -> AccountValuation | None:
    """The latest valuation up to the period, the current month by default."""
    period = period or current_period()
    known = [v for v in storage.valuations.for_account(account_id) if v.period <= period]
    return known[-1] if known else None


def balance(account_id: int, storage: Storage, as_of_period: str | None = None) -> int:
    """
    Return balance in cents, as of today.

    Accounts with at least one recorded valuation (see `valuations.py`) use the
    latest one as-is — e.g. market-priced wrappers whose value moves
    independently of ledger flows. Otherwise: opening + inflows − outflows.
    What is dated later, entries or valuations, does not count yet.

    If `as_of_period` ('YYYY-MM') is given, returns the balance as it stood at
    the end of that month: the latest valuation at or before that period, or
    else the historical ledger balance as of that period.
    """
    account = require_account(account_id, storage)
    if (as_of_period or current_period()) < account.opening_date[:7]:
        return 0  # account didn't exist yet as of this period

    valuation = valuation_as_of(account_id, storage, as_of_period)
    if valuation is not None:
        return valuation.balance_cents

    return ledger_balance(account_id, storage, as_of_period=as_of_period)


def with_later_entries(account_id: int, storage: Storage) -> AccountBalance:
    """The balance, and what it becomes with the entries dated after today if they change it."""
    current = balance(account_id, storage)
    valuation = valuation_as_of(account_id, storage)
    later = None
    if valuation is None:
        account = require_account(account_id, storage)
        later = account.opening_cents + storage.txns.net_flow(account_id)
    return AccountBalance(
        account_id=account_id,
        balance_cents=current,
        with_later_cents=None if later == current else later,
        valuation_period=valuation.period if valuation else None,
    )


def all_balances(storage: Storage) -> dict[int, int]:
    """Return {account_id: balance_cents} for all active accounts."""
    return {a.id: balance(a.id, storage) for a in list_accounts(storage)}


def counts_toward_totals(account: Account) -> bool:
    """Checking accounts are pass-through gateways for paying debts, not wealth."""
    return account.account_type != "checking"


def tier_totals(storage: Storage, as_of_period: str | None = None) -> dict[str, int]:
    """Return {'immediate': cents, 'deferred': cents, 'allocated': cents}.

    Checking accounts are excluded (see `counts_toward_totals`).
    """
    totals: dict[str, int] = dict.fromkeys(TIERS, 0)
    for account in list_accounts(storage):
        if counts_toward_totals(account):
            totals[account.tier] += balance(account.id, storage, as_of_period=as_of_period)
    return totals


def grand_total(storage: Storage, as_of_period: str | None = None) -> int:
    """Return sum of all active, non-checking account balances in cents."""
    return sum(tier_totals(storage, as_of_period=as_of_period).values())


def networth(storage: Storage) -> Networth:
    totals = tier_totals(storage)
    return Networth(tier_totals=totals, grand_total=sum(totals.values()))
