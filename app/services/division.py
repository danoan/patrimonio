import calendar
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlmodel import Session, col, select

from app.models.tables import Person, RecurringRule, Setting, Txn


def _withholding_cents(person: Person) -> int:
    return int(Decimal(person.net_taxable_cents) * Decimal(str(person.withholding_rate)))


@dataclass
class PersonNetIncome:
    person: Person
    withholding_cents: int
    net_income_cents: int


def person_net_incomes(session: Session) -> list[PersonNetIncome]:
    people = session.exec(select(Person)).all()
    result: list[PersonNetIncome] = []
    for person in people:
        withholding_cents = _withholding_cents(person)
        result.append(
            PersonNetIncome(
                person=person,
                withholding_cents=withholding_cents,
                net_income_cents=person.net_before_taxes_cents - withholding_cents,
            )
        )
    return result


@dataclass
class PersonSplit:
    person: Person
    withholding_cents: int
    net_income_cents: int
    proportion: Decimal
    contribution_cents: int
    personal_cents: int


@dataclass
class Split:
    people: list[PersonSplit]
    total_net_income_cents: int
    total_fixed_cents: int
    contribution_rate: Decimal
    start_date: date
    end_date: date


def _split_tags(raw: str | None) -> set[str]:
    if not raw:
        return set()
    return {t.strip() for t in raw.split(",") if t.strip()}


def list_rule_tags(session: Session) -> list[str]:
    """Distinct tags in use across recurring rules, for the fixed-expense-tag picker."""
    raw_values = session.exec(select(RecurringRule.tags)).all()
    tags: set[str] = set()
    for raw in raw_values:
        tags |= _split_tags(raw)
    return sorted(tags)


def fixed_expense_tag(session: Session) -> str | None:
    setting = session.get(Setting, "fixed_expense_tag")
    return setting.value if setting and setting.value else None


def month_range(today: date | None = None) -> tuple[date, date]:
    """First and last day of the month containing `today` (default: today)."""
    today = today or date.today()
    last_day = calendar.monthrange(today.year, today.month)[1]
    return today.replace(day=1), today.replace(day=last_day)


def _fixed_costs_cents(session: Session, start: date, end: date) -> int:
    tag = fixed_expense_tag(session)
    if tag is None:
        return 0

    txns = session.exec(
        select(Txn).where(
            col(Txn.date) >= start.isoformat(),
            col(Txn.date) <= end.isoformat(),
        )
    ).all()
    return sum(txn.amount_cents for txn in txns if tag in _split_tags(txn.tags))


def compute_split(
    session: Session, start_date: date | None = None, end_date: date | None = None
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

    net_incomes = person_net_incomes(session)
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
    total_fixed = _fixed_costs_cents(session, start, end)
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
