"""The yearly return expected of each account, which only the projection uses."""

from patrimonio_core.models import ExpectedYield
from patrimonio_core.schemas import ExpectedYieldInput
from patrimonio_core.services.accounts import require_account
from patrimonio_core.storage import Storage


def get_expected_yield(account_id: int, storage: Storage) -> ExpectedYield:
    require_account(account_id, storage)
    chosen = storage.expected_yields.get(account_id)
    return chosen or ExpectedYield(account_id=account_id, annual_rate=0)


def set_expected_yield(
    account_id: int, data: ExpectedYieldInput, storage: Storage
) -> ExpectedYield:
    require_account(account_id, storage)
    chosen = ExpectedYield(account_id=account_id, annual_rate=data.annual_rate)
    return storage.expected_yields.save(chosen)
