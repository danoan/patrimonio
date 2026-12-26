from datetime import date
from decimal import Decimal

import pytest

from patrimonio_core.models import PayslipAmounts, Person, PersonSplit, RecurringRule, Setting, Txn
from patrimonio_core.periods import current_period, period_bounds, shift_period
from patrimonio_core.schemas import AccountCreate, FixedExpenseTagInput, TxnCreate
from patrimonio_core.services import household
from patrimonio_core.services.accounts import create_account
from patrimonio_core.services.division import (
    compute_split,
    fixed_expense_tag,
    list_tags,
    month_range,
    monthly_splits,
)
from patrimonio_core.services.ledger import create_txn
from patrimonio_core.services.payslips import save_payslip
from patrimonio_core.storage import Storage


def _add_person(
    storage: Storage,
    name: str,
    gross: int,
    withholding_rate: float,
    net_before_taxes: int | None = None,
    net_taxable: int | None = None,
) -> Person:
    resolved_net = gross if net_before_taxes is None else net_before_taxes
    resolved_taxable = resolved_net if net_taxable is None else net_taxable
    p = Person(
        name=name,
        gross_cents=gross,
        net_before_taxes_cents=resolved_net,
        net_taxable_cents=resolved_taxable,
        net_taxable_avg_cents=resolved_taxable,
        withholding_rate=withholding_rate,
    )
    return storage.people.save(p)


def _seed_fixed_cost(storage: Storage, amount_cents: int, tag: str = "despesa-fixa") -> None:
    account = create_account(
        AccountCreate(
            code="FIXED-COSTS",
            name="Fixed costs",
            tier="immediate",
            opening_date="2024-01-01",
        ),
        storage,
    )
    storage.settings.save(Setting(key="fixed_expense_tag", value=tag))
    create_txn(
        TxnCreate(
            date=f"{current_period()}-05",
            from_account=account.id,
            amount_cents=amount_cents,
            category="Fixed expense",
            tags=tag,
        ),
        storage,
    )


@pytest.mark.unit
def test_proportions_sum_to_one(storage: Storage) -> None:
    _add_person(storage, "Daniel", gross=400000, withholding_rate=0.2)
    _add_person(storage, "Sofia", gross=300000, withholding_rate=0.1)
    split = compute_split(storage)
    total_prop = sum(ps.proportion for ps in split.people)
    assert total_prop == Decimal("1")


@pytest.mark.unit
def test_proportions_reflect_net_income(storage: Storage) -> None:
    # Daniel net = 400k - 20% * 400k = 320k
    # Sofia  net = 300k - 10% * 300k = 270k
    # Total = 590k
    _add_person(storage, "D", gross=400000, withholding_rate=0.2)
    _add_person(storage, "S", gross=300000, withholding_rate=0.1)
    split = compute_split(storage)
    d_split = next(ps for ps in split.people if ps.person.name == "D")
    s_split = next(ps for ps in split.people if ps.person.name == "S")
    assert d_split.net_income_cents == 320000
    assert s_split.net_income_cents == 270000
    assert d_split.proportion + s_split.proportion == Decimal("1")


@pytest.mark.unit
def test_empty_split(storage: Storage) -> None:
    split = compute_split(storage)
    assert split.people == []
    assert split.total_net_income_cents == 0
    assert split.total_fixed_cents == 0
    assert split.contribution_rate == Decimal(0)


@pytest.mark.unit
def test_single_person_no_fixed_costs(storage: Storage) -> None:
    _add_person(storage, "Solo", gross=200000, withholding_rate=0.15)
    split = compute_split(storage)
    assert len(split.people) == 1
    ps = split.people[0]
    assert ps.proportion == Decimal("1")
    assert ps.contribution_cents == 0
    assert ps.personal_cents == ps.net_income_cents


@pytest.mark.unit
def test_contribution_and_personal_split_with_fixed_costs(storage: Storage) -> None:
    # Daniel net = 320k, Sofia net = 270k, total net = 590k
    # Fixed costs posted this period = 59k -> contribution_rate = 10%
    _add_person(storage, "Daniel", gross=400000, withholding_rate=0.2)
    _add_person(storage, "Sofia", gross=300000, withholding_rate=0.1)
    _seed_fixed_cost(storage, 59_000)

    split = compute_split(storage)
    assert split.total_fixed_cents == 59_000
    assert split.contribution_rate == Decimal(59_000) / Decimal(590_000)

    daniel = next(ps for ps in split.people if ps.person.name == "Daniel")
    sofia = next(ps for ps in split.people if ps.person.name == "Sofia")
    assert daniel.contribution_cents == round(Decimal(320_000) * split.contribution_rate)
    assert sofia.contribution_cents == round(Decimal(270_000) * split.contribution_rate)
    assert daniel.personal_cents == daniel.net_income_cents - daniel.contribution_cents
    assert sofia.personal_cents == sofia.net_income_cents - sofia.contribution_cents


@pytest.mark.unit
def test_fixed_expense_tag_unset_returns_none(storage: Storage) -> None:
    assert fixed_expense_tag(storage) is None


@pytest.mark.unit
def test_fixed_expense_tag_reads_setting(storage: Storage) -> None:
    storage.settings.save(Setting(key="fixed_expense_tag", value="home"))
    assert fixed_expense_tag(storage) == "home"


@pytest.mark.unit
def test_fixed_expense_tag_blank_setting_is_none(storage: Storage) -> None:
    storage.settings.save(Setting(key="fixed_expense_tag", value=""))
    assert fixed_expense_tag(storage) is None


@pytest.mark.unit
def test_list_tags_dedupes_and_sorts(storage: Storage) -> None:
    storage.recurring_rules.save(
        RecurringRule(kind="fixed", description="A", amount_cents=100, tags="home, fixed")
    )
    storage.recurring_rules.save(
        RecurringRule(kind="fixed", description="B", amount_cents=200, tags="travel")
    )
    storage.recurring_rules.save(
        RecurringRule(kind="fixed", description="C", amount_cents=300, tags="fixed")
    )
    storage.recurring_rules.save(
        RecurringRule(kind="fixed", description="D", amount_cents=400, tags=None)
    )
    assert list_tags(storage) == ["fixed", "home", "travel"]


@pytest.mark.unit
def test_compute_split_uses_tag_when_configured(storage: Storage) -> None:
    account = create_account(
        AccountCreate(
            code="TAG-FIXED", name="Tag fixed", tier="immediate", opening_date="2024-01-01"
        ),
        storage,
    )
    period = current_period()
    create_txn(
        TxnCreate(
            date=f"{period}-05",
            from_account=account.id,
            amount_cents=50_000,
            category="Fixed expense",
            tags="home",
        ),
        storage,
    )
    # This one should be ignored: no "home" tag, even though category matches.
    create_txn(
        TxnCreate(
            date=f"{period}-06",
            from_account=account.id,
            amount_cents=9_000,
            category="Fixed expense",
        ),
        storage,
    )
    storage.settings.save(Setting(key="fixed_expense_tag", value="home"))

    _add_person(storage, "Daniel", gross=400000, withholding_rate=0.2)
    split = compute_split(storage)
    assert split.total_fixed_cents == 50_000


@pytest.mark.unit
def test_no_posted_costs_means_all_personal(storage: Storage) -> None:
    _add_person(storage, "Daniel", gross=400000, withholding_rate=0.2)
    split = compute_split(storage)
    ps = split.people[0]
    assert split.contribution_rate == Decimal(0)
    assert ps.contribution_cents == 0
    assert ps.personal_cents == ps.net_income_cents


@pytest.mark.unit
def test_month_range_covers_first_to_last_day() -> None:
    assert month_range(date(2024, 2, 10)) == (date(2024, 2, 1), date(2024, 2, 29))
    assert month_range(date(2026, 12, 31)) == (date(2026, 12, 1), date(2026, 12, 31))


@pytest.mark.unit
def test_compute_split_uses_custom_date_range(storage: Storage) -> None:
    account = create_account(
        AccountCreate(code="RANGE", name="Range", tier="immediate", opening_date="2024-01-01"),
        storage,
    )
    storage.settings.save(Setting(key="fixed_expense_tag", value="home"))
    for day, cents in (("2024-03-10", 1_000), ("2024-03-20", 2_000), ("2024-04-05", 4_000)):
        create_txn(
            TxnCreate(date=day, from_account=account.id, amount_cents=cents, tags="home"),
            storage,
        )
    _add_person(storage, "Daniel", gross=400000, withholding_rate=0.2)

    # Range crossing a month boundary, inclusive on both ends.
    split = compute_split(storage, date(2024, 3, 20), date(2024, 4, 5))
    assert split.total_fixed_cents == 6_000
    assert (split.start_date, split.end_date) == (date(2024, 3, 20), date(2024, 4, 5))

    # Reversed bounds are swapped rather than yielding an empty range.
    reversed_split = compute_split(storage, date(2024, 4, 5), date(2024, 3, 20))
    assert reversed_split.total_fixed_cents == 6_000


@pytest.mark.unit
def test_list_tags_includes_transactions_and_the_fixed_expense_tag(storage: Storage) -> None:
    storage.txns.save(Txn(date="2026-01-01", to_account=1, amount_cents=1, tags="trip, food"))
    household.set_fixed_expense_tag(FixedExpenseTagInput(tag="  new one "), storage)
    assert list_tags(storage) == ["food", "new one", "trip"]
    household.set_fixed_expense_tag(FixedExpenseTagInput(tag=" "), storage)
    assert fixed_expense_tag(storage) is None


@pytest.mark.unit
def test_the_fixed_expense_tag_is_a_single_one() -> None:
    with pytest.raises(ValueError, match="cannot contain a comma"):
        FixedExpenseTagInput(tag="home, fixed")


def _payslip(storage: Storage, person: Person, period: str, net: int, rate: float = 0) -> None:
    amounts = PayslipAmounts(
        gross_cents=net * 2,
        net_before_taxes_cents=net,
        net_taxable_cents=net,
        withholding_rate=rate,
    )
    save_payslip(person.id, period, amounts, storage)


def _split_of(storage: Storage, first: str, last: str | None = None) -> PersonSplit:
    [share] = compute_split(
        storage, period_bounds(first)[0], period_bounds(last or first)[1]
    ).people
    return share


@pytest.mark.unit
def test_the_income_is_that_of_the_payslip_of_the_month(storage: Storage) -> None:
    ana = _add_person(storage, "Ana", gross=1, withholding_rate=0)
    _payslip(storage, ana, "2025-11", 200_000, rate=0.1)
    _payslip(storage, ana, "2025-12", 250_000, rate=0.2)
    november = _split_of(storage, "2025-11")
    assert (november.gross_cents, november.net_before_taxes_cents) == (400_000, 200_000)
    assert (november.withholding_rate, november.withholding_cents) == (0.1, 20_000)
    assert (november.net_income_cents, november.estimated_months) == (180_000, 0)
    both = _split_of(storage, "2025-11", "2025-12")
    assert (both.net_income_cents, both.estimated_months) == (180_000 + 200_000, 0)
    assert both.withholding_rate == pytest.approx(70_000 / 450_000)


@pytest.mark.unit
def test_without_a_payslip_the_closest_one_is_an_estimate(storage: Storage) -> None:
    ana = _add_person(storage, "Ana", gross=100, withholding_rate=0)
    assert _split_of(storage, "2025-03").net_income_cents == 100
    assert _split_of(storage, "2025-03").estimated_months == 1
    _payslip(storage, ana, "2025-03", 300)
    _payslip(storage, ana, "2025-07", 700)
    found = {m: _split_of(storage, f"2025-{m:02d}").net_income_cents for m in (1, 4, 5, 6, 12)}
    assert found == {1: 300, 4: 300, 5: 300, 6: 700, 12: 700}
    assert _split_of(storage, "2025-03", "2025-07").estimated_months == 3


@pytest.mark.unit
def test_any_date_that_can_be_typed(storage: Storage) -> None:
    _add_person(storage, "Ana", gross=1, withholding_rate=0)
    split = compute_split(storage, date.min, date.max)
    assert split.people[0].estimated_months == 9999 * 12


@pytest.mark.unit
def test_personal_money_by_month(storage: Storage) -> None:
    assert monthly_splits(storage) == []
    ana = _add_person(storage, "Ana", gross=1, withholding_rate=0)
    _seed_fixed_cost(storage, 1)  # this month, which is not complete
    assert monthly_splits(storage) == []
    months = [shift_period(current_period(), -ago) for ago in (3, 2, 1)]
    _payslip(storage, ana, months[0], 1_000)
    _payslip(storage, ana, months[2], 3_000)
    costs = [
        storage.txns.save(
            Txn(date=f"{m}-10", from_account=1, amount_cents=400, tags="despesa-fixa")
        )
        for m in (months[0], months[2])
    ]

    def personal() -> list[tuple[str, int]]:
        splits = monthly_splits(storage)
        return [(s.start_date.isoformat()[:7], s.people[0].personal_cents) for s in splits]

    assert personal() == [(months[0], 600), (months[1], 1_000), (months[2], 2_600)]
    storage.txns.save(costs[0].model_copy(update={"amount_cents": 500}))
    assert personal()[0] == (months[0], 500)
    assert len(monthly_splits(storage, months=2)) == 1  # the first of the two has no costs
