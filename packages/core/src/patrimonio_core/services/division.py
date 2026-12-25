import calendar
from datetime import date
from decimal import Decimal

from patrimonio_core.models import Person, PersonNetIncome, PersonSplit, Split
from patrimonio_core.storage import Storage

FIXED_EXPENSE_TAG_KEY = "fixed_expense_tag"


def withholding_cents(person: Person) -> int:
    return int(Decimal(person.net_taxable_cents) * Decimal(str(person.withholding_rate)))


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


def _split_tags(raw: str | None) -> set[str]:
    if not raw:
        return set()
    return {t.strip() for t in raw.split(",") if t.strip()}


def list_tags(storage: Storage) -> list[str]:
    """Distinct tags of recurring rules and transactions, and the one for fixed expenses, which
    may not be in use yet."""
    lists = [rule.tags for rule in storage.recurring_rules.all()]
    lists += [*storage.txns.tags(), fixed_expense_tag(storage)]
    return sorted({tag for tags in lists for tag in _split_tags(tags)})


def fixed_expense_tag(storage: Storage) -> str | None:
    setting = storage.settings.get(FIXED_EXPENSE_TAG_KEY)
    return setting.value if setting and setting.value else None


def month_range(today: date | None = None) -> tuple[date, date]:
    """First and last day of the month containing `today` (default: today)."""
    today = today or date.today()
    last_day = calendar.monthrange(today.year, today.month)[1]
    return today.replace(day=1), today.replace(day=last_day)


def _fixed_costs_cents(storage: Storage, start: date, end: date) -> int:
    tag = fixed_expense_tag(storage)
    if tag is None:
        return 0

    txns = storage.txns.between(start.isoformat(), end.isoformat())
    return sum(txn.amount_cents for txn in txns if tag in _split_tags(txn.tags))


def compute_split(
    storage: Storage, start_date: date | None = None, end_date: date | None = None
) -> Split:
    """
    Each person contributes the same percentage of their net income toward
    the fixed costs posted between start_date and end_date, inclusive
    (postings tagged with the fixed-expense tag configured on the Settings
    page; 0 if no tag is configured). Both default to the current month's
    first/last day. What's left over is their inferred personal spending money.
    """
    default_start, default_end = month_range()
    start = start_date or default_start
    end = end_date or default_end
    if start > end:
        start, end = end, start

    net_incomes = person_net_incomes(storage)
    if not net_incomes:
        return Split(
            people=[],
            total_net_income_cents=0,
            total_fixed_cents=0,
            contribution_rate=Decimal(0),
            start_date=start,
            end_date=end,
        )

    total_net = sum(ni.net_income_cents for ni in net_incomes)
    total_fixed = _fixed_costs_cents(storage, start, end)
    contribution_rate = Decimal(total_fixed) / Decimal(total_net) if total_net > 0 else Decimal(0)

    result: list[PersonSplit] = []
    for ni in net_incomes:
        proportion = (
            Decimal(ni.net_income_cents) / Decimal(total_net) if total_net > 0 else Decimal(0)
        )
        contribution_cents = round(Decimal(ni.net_income_cents) * contribution_rate)
        result.append(
            PersonSplit(
                person=ni.person,
                withholding_cents=ni.withholding_cents,
                net_income_cents=ni.net_income_cents,
                proportion=proportion,
                contribution_cents=contribution_cents,
                personal_cents=ni.net_income_cents - contribution_cents,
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
