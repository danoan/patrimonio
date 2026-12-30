from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query

from patrimonio_core.models import (
    CategoryGroup,
    HouseholdSettings,
    IncomeTaxReport,
    Person,
    PersonNetIncome,
    Split,
)
from patrimonio_core.schemas import (
    BracketInput,
    CategoryGroupInput,
    ExceptionalTagInput,
    FixedExpenseTagInput,
    PersonCreate,
    PersonUpdate,
    PfuInput,
)
from patrimonio_core.services import category_groups, division, household, income_tax, people
from patrimonio_web_api.dependencies import StorageDep

router = APIRouter(tags=["household"])


@router.get("/people")
def list_people(storage: StorageDep) -> list[PersonNetIncome]:
    return division.person_net_incomes(storage)


@router.post("/people", status_code=201)
def create_person(data: PersonCreate, storage: StorageDep) -> Person:
    return people.create_person(data, storage)


@router.get("/people/{person_id}")
def get_person(person_id: int, storage: StorageDep) -> Person:
    return people.require_person(person_id, storage)


@router.patch("/people/{person_id}")
def update_person(person_id: int, changes: PersonUpdate, storage: StorageDep) -> Person:
    return people.update_person(person_id, changes, storage)


@router.get("/split")
def get_split(storage: StorageDep, start: date | None = None, end: date | None = None) -> Split:
    """How the couple shares fixed costs over a date range (default: the current month)."""
    return division.compute_split(storage, start, end)


@router.get("/split/months")
def list_monthly_splits(
    storage: StorageDep, months: Annotated[int, Query(ge=1, le=120)] = 12
) -> list[Split]:
    """The split of each of the last complete months, since the first one with fixed costs."""
    return division.monthly_splits(storage, months)


@router.get("/income-tax")
def get_income_tax(storage: StorageDep) -> IncomeTaxReport:
    return income_tax.report(storage)


@router.put("/income-tax/brackets")
def replace_brackets(brackets: list[BracketInput], storage: StorageDep) -> IncomeTaxReport:
    income_tax.replace_brackets([(b.lower_cents, b.upper_cents, b.rate) for b in brackets], storage)
    return income_tax.report(storage)


@router.post("/income-tax/brackets/reset")
def reset_brackets(storage: StorageDep) -> IncomeTaxReport:
    """Back to the default French brackets."""
    income_tax.replace_brackets(income_tax.DEFAULT_BRACKETS, storage)
    return income_tax.report(storage)


@router.get("/settings")
def get_settings(storage: StorageDep) -> HouseholdSettings:
    return household.get_settings(storage)


@router.put("/settings/pfu")
def set_pfu(data: PfuInput, storage: StorageDep) -> HouseholdSettings:
    return household.set_pfu(data, storage)


@router.put("/settings/fixed-expense-tag")
def set_fixed_expense_tag(data: FixedExpenseTagInput, storage: StorageDep) -> HouseholdSettings:
    return household.set_fixed_expense_tag(data, storage)


@router.put("/settings/exceptional-tag")
def set_exceptional_tag(data: ExceptionalTagInput, storage: StorageDep) -> HouseholdSettings:
    """The tag of the entries that the projection leaves out."""
    return household.set_exceptional_tag(data, storage)


@router.get("/category-groups")
def list_category_groups(storage: StorageDep) -> list[CategoryGroup]:
    """The group of each category in use."""
    return category_groups.list_category_groups(storage)


@router.put("/category-groups")
def choose_category_group(data: CategoryGroupInput, storage: StorageDep) -> list[CategoryGroup]:
    return category_groups.choose_group(data, storage)
