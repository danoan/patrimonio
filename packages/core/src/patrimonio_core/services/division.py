from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from patrimonio_core.models import Payslip, Person, PersonNetIncome, PersonSplit, Split
from patrimonio_core.periods import current_period, period_bounds, shift_period
from patrimonio_core.storage import Storage
from patrimonio_core.tags import split_tags

FIXED_EXPENSE_TAG_KEY = "fixed_expense_tag"
EXCEPTIONAL_TAG_KEY = "exceptional_tag"


def withholding_cents(earned: Person | Payslip) -> int:
    return int(Decimal(earned.net_taxable_cents) * Decimal(str(earned.withholding_rate)))


def person_net_incomes(storage: Storage) -> list[PersonNetIncome]:
    people = sorted(storage.people.all(), key=lambda p: p.id)
    result: list[PersonNetIncome] = []
    for person in people:
        withheld = withholding_cents(person)
        result.append(
            PersonNetIncome(
                person=person,
                withholding_cents=withheld,
                net_income_cents=person.net_before_taxes_cents - withheld,
            )
        )
    return result


def list_tags(storage: Storage) -> list[str]:
    """Distinct tags of recurring rules and transactions, and those chosen in the settings,
    which may not be in use yet."""
    lists = [rule.tags for rule in storage.recurring_rules.all()]
    lists += [*storage.txns.tags(), fixed_expense_tag(storage), exceptional_tag(storage)]
    return sorted({tag for tags in lists for tag in split_tags(tags)})


def _chosen_tag(key: str, storage: Storage) -> str | None:
    setting = storage.settings.get(key)
    return setting.value if setting and setting.value else None


def fixed_expense_tag(storage: Storage) -> str | None:
    return _chosen_tag(FIXED_EXPENSE_TAG_KEY, storage)


def exceptional_tag(storage: Storage) -> str | None:
    """That of the entries that the projection leaves out."""
    return _chosen_tag(EXCEPTIONAL_TAG_KEY, storage)


def month_range(today: date | None = None) -> tuple[date, date]:
    """First and last day of the month containing `today` (default: today)."""
    today = today or date.today()
    return period_bounds(f"{today.year}-{today.month:02d}")


def _fixed_costs_cents(storage: Storage, start: date, end: date) -> int:
    tag = fixed_expense_tag(storage)
    if tag is None:
        return 0

    txns = storage.txns.between(start.isoformat(), end.isoformat())
    return sum(txn.amount_cents for txn in txns if tag in split_tags(txn.tags))


def _month_number(period: str) -> int:
    year, month = period.split("-")
    return int(year) * 12 + int(month)


@dataclass(frozen=True)
class _Income:
    gross_cents: int
    net_before_taxes_cents: int
    withholding_cents: int
    withholding_rate: float
    estimated_months: int

    @property
    def net_cents(self) -> int:
        return self.net_before_taxes_cents - self.withholding_cents


def _income(person: Person, payslips: list[Payslip], start: date, end: date) -> _Income:
    """What they earned in the months of these dates. For one without a payslip, the closest one
    is used or, if there is none at all, the amounts of the person."""
    by_month = {_month_number(p.period): p for p in payslips if p.person_id == person.id}
    months = range(start.year * 12 + start.month, end.year * 12 + end.month + 1)
    earned: list[Person | Payslip] = []
    for month in months:
        closest = min(by_month, key=lambda m: (abs(m - month), m), default=None)
        earned.append(person if closest is None else by_month[closest])
    withheld = sum(withholding_cents(e) for e in earned)
    taxable = sum(e.net_taxable_cents for e in earned)
    rates = {e.withholding_rate for e in earned}
    return _Income(
        gross_cents=sum(e.gross_cents for e in earned),
        net_before_taxes_cents=sum(e.net_before_taxes_cents for e in earned),
        withholding_cents=withheld,
        withholding_rate=rates.pop() if len(rates) == 1 else withheld / (taxable or 1),
        estimated_months=sum(month not in by_month for month in months),
    )


def compute_split(
    storage: Storage, start_date: date | None = None, end_date: date | None = None
) -> Split:
    """
    Each person contributes the same percentage of their net income toward
    the fixed costs posted between start_date and end_date, inclusive
    (postings tagged with the fixed-expense tag configured on the Settings
    page; 0 if no tag is configured). Both default to the current month's
    first/last day. The income is that of all the months of these dates. What's left
    over is their inferred personal spending money.
    """
    default_start, default_end = month_range()
    start = start_date or default_start
    end = end_date or default_end
    if start > end:
        start, end = end, start

    people = sorted(storage.people.all(), key=lambda p: p.id)
    if not people:
        return Split(
            people=[],
            total_net_income_cents=0,
            total_fixed_cents=0,
            contribution_rate=Decimal(0),
            start_date=start,
            end_date=end,
        )

    payslips = storage.payslips.all()
    incomes = [(person, _income(person, payslips, start, end)) for person in people]
    total_net = sum(income.net_cents for _, income in incomes)
    total_fixed = _fixed_costs_cents(storage, start, end)
    contribution_rate = Decimal(total_fixed) / Decimal(total_net) if total_net > 0 else Decimal(0)

    result: list[PersonSplit] = []
    for person, income in incomes:
        proportion = Decimal(income.net_cents) / Decimal(total_net) if total_net > 0 else Decimal(0)
        contribution_cents = round(Decimal(income.net_cents) * contribution_rate)
        result.append(
            PersonSplit(
                person=person,
                gross_cents=income.gross_cents,
                net_before_taxes_cents=income.net_before_taxes_cents,
                withholding_cents=income.withholding_cents,
                withholding_rate=income.withholding_rate,
                net_income_cents=income.net_cents,
                estimated_months=income.estimated_months,
                proportion=proportion,
                contribution_cents=contribution_cents,
                personal_cents=income.net_cents - contribution_cents,
            )
        )

    return Split(
        people=result,
        total_net_income_cents=total_net,
        total_fixed_cents=total_fixed,
        contribution_rate=contribution_rate,
        start_date=start,
        end_date=end,
    )


def monthly_splits(storage: Storage, months: int = 12) -> list[Split]:
    """Those of the last complete months, oldest first, beginning with the first that has fixed
    costs: before it, all the income would look like personal money."""
    this_month = current_period()
    periods = [shift_period(this_month, -ago) for ago in range(months, 0, -1)]
    splits = [compute_split(storage, *period_bounds(period)) for period in periods]
    first = next((i for i, split in enumerate(splits) if split.total_fixed_cents), len(splits))
    return splits[first:]
