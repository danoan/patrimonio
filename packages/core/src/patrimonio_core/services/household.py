"""Household-wide settings."""

from patrimonio_core.models import HouseholdSettings, Setting
from patrimonio_core.schemas import FixedExpenseTagInput, PfuInput
from patrimonio_core.services.division import (
    FIXED_EXPENSE_TAG_KEY,
    fixed_expense_tag,
    list_rule_tags,
)
from patrimonio_core.services.stocks import DEFAULT_PFU, PFU_KEY
from patrimonio_core.storage import Storage


def get_settings(storage: Storage) -> HouseholdSettings:
    pfu = storage.settings.get(PFU_KEY)
    return HouseholdSettings(
        pfu=pfu.value if pfu else DEFAULT_PFU,
        fixed_expense_tag=fixed_expense_tag(storage),
        available_tags=list_rule_tags(storage),
    )


def set_pfu(data: PfuInput, storage: Storage) -> HouseholdSettings:
    storage.settings.save(Setting(key=PFU_KEY, value=data.pfu))
    return get_settings(storage)


def set_fixed_expense_tag(data: FixedExpenseTagInput, storage: Storage) -> HouseholdSettings:
    storage.settings.save(Setting(key=FIXED_EXPENSE_TAG_KEY, value=data.tag or ""))
    return get_settings(storage)
