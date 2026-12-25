from fastapi import APIRouter

from patrimonio_core.errors import NotFoundError
from patrimonio_core.models import (
    Account,
    AccountBalance,
    AccountStatement,
    AccountValuation,
    ValuationReport,
)
from patrimonio_core.schemas import AccountCreate, AccountUpdate, AccountValuationCreate
from patrimonio_core.services import accounts, balances, ledger, valuations
from patrimonio_web_api.dependencies import StorageDep

router = APIRouter(tags=["accounts"])


@router.get("/accounts")
def list_accounts(storage: StorageDep, active_only: bool = True) -> list[Account]:
    return accounts.list_accounts(storage, active_only=active_only)


@router.post("/accounts", status_code=201)
def create_account(data: AccountCreate, storage: StorageDep) -> Account:
    return accounts.create_account(data, storage)


@router.get("/accounts/by-code/{code:path}")
def get_account_by_code(code: str, storage: StorageDep) -> Account:
    account = accounts.get_account(code, storage)
    if account is None:
        raise NotFoundError(f"Account '{code}' not found")
    return account


@router.get("/accounts/{account_id}")
def get_account(account_id: int, storage: StorageDep) -> Account:
    return accounts.require_account(account_id, storage)


@router.patch("/accounts/{account_id}")
def update_account(account_id: int, changes: AccountUpdate, storage: StorageDep) -> Account:
    return accounts.update_account(account_id, changes, storage)


@router.post("/accounts/{account_id}/deactivate")
def deactivate_account(account_id: int, storage: StorageDep) -> Account:
    return accounts.deactivate_account(account_id, storage)


@router.get("/balances")
def list_balances(storage: StorageDep) -> dict[int, int]:
    """Balance in cents of every active account, by account id."""
    return balances.all_balances(storage)


@router.get("/accounts/{account_id}/balance")
def get_balance(account_id: int, storage: StorageDep) -> AccountBalance:
    cents = balances.balance(account_id, storage)
    return AccountBalance(account_id=account_id, balance_cents=cents)


@router.get("/accounts/{account_id}/statement")
def get_statement(account_id: int, storage: StorageDep) -> AccountStatement:
    return ledger.statement_with_balance(account_id, storage)


@router.get("/accounts/{account_id}/valuations")
def get_valuations(account_id: int, storage: StorageDep) -> ValuationReport:
    return valuations.report(account_id, storage)


@router.post("/accounts/{account_id}/valuations")
def record_valuation(
    account_id: int, data: AccountValuationCreate, storage: StorageDep
) -> AccountValuation:
    """Record the balance for a period, replacing any previous one."""
    return valuations.record_valuation(account_id, data, storage)


@router.delete("/accounts/{account_id}/valuations/{period}", status_code=204)
def delete_valuation(account_id: int, period: str, storage: StorageDep) -> None:
    valuations.delete_valuation(account_id, period, storage)
