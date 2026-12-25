from patrimonio_core.models import TIERS, Account, Networth
from patrimonio_core.services.accounts import list_accounts, require_account
from patrimonio_core.storage import Storage


def ledger_balance(account_id: int, storage: Storage, as_of_period: str | None = None) -> int:
    """Raw ledger balance: opening + inflows − outflows, ignoring any recorded valuation.

    If `as_of_period` ('YYYY-MM') is given, only counts txns posted at or
    before the end of that month — used to reconstruct a historical balance.
    """
    account = require_account(account_id, storage)
    end = f"{as_of_period}-31" if as_of_period is not None else None
    return account.opening_cents + storage.txns.net_flow(account_id, end=end)


def balance(account_id: int, storage: Storage, as_of_period: str | None = None) -> int:
    """
    Return balance in cents.

    Accounts with at least one recorded valuation (see `valuations.py`) use the
    latest one as-is — e.g. market-priced wrappers whose value moves
    independently of ledger flows. Otherwise: opening + inflows − outflows.

    If `as_of_period` ('YYYY-MM') is given, returns the balance as it stood at
    the end of that month: the latest valuation at or before that period, or
    else the historical ledger balance as of that period.
    """
    account = require_account(account_id, storage)
    if as_of_period is not None and as_of_period < account.opening_date[:7]:
        return 0  # account didn't exist yet as of this period

    valuations = [
        v
        for v in storage.valuations.for_account(account_id)
        if as_of_period is None or v.period <= as_of_period
    ]
    if valuations:
        return valuations[-1].balance_cents

    return ledger_balance(account_id, storage, as_of_period=as_of_period)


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
