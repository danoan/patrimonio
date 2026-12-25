from patrimonio_core.errors import DomainError, NotFoundError
from patrimonio_core.models import Account
from patrimonio_core.schemas import AccountCreate, AccountUpdate, apply_update
from patrimonio_core.storage import Storage


def list_accounts(storage: Storage, active_only: bool = True) -> list[Account]:
    accounts = [a for a in storage.accounts.all() if a.active or not active_only]
    return sorted(accounts, key=lambda a: (a.sort_order, a.code))


def get_account(code: str, storage: Storage) -> Account | None:
    return next((a for a in storage.accounts.all() if a.code == code), None)


def get_account_by_id(account_id: int, storage: Storage) -> Account | None:
    return storage.accounts.get(account_id)


def require_account(account_id: int, storage: Storage) -> Account:
    account = storage.accounts.get(account_id)
    if account is None:
        raise NotFoundError(f"Account {account_id} not found")
    return account


def create_account(data: AccountCreate, storage: Storage) -> Account:
    if get_account(data.code, storage) is not None:
        raise DomainError(f"Account code '{data.code}' already exists")
    return storage.accounts.save(Account(**data.model_dump()))


def update_account(account_id: int, changes: AccountUpdate, storage: Storage) -> Account:
    account = require_account(account_id, storage)
    return storage.accounts.save(apply_update(account, changes))


def deactivate_account(account_id: int, storage: Storage) -> Account:
    account = require_account(account_id, storage)
    return storage.accounts.save(account.model_copy(update={"active": False}))
