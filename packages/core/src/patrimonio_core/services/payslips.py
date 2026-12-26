"""The payslips of each person. Their salary is that of the latest one."""

from decimal import Decimal

from patrimonio_core.errors import DomainError, NotFoundError
from patrimonio_core.models import Payslip, PayslipAmounts, PayslipProblem, PayslipReading, Person
from patrimonio_core.money import Money
from patrimonio_core.periods import shift_period
from patrimonio_core.services.payslip_reader import find_person
from patrimonio_core.services.people import require_person
from patrimonio_core.storage import Storage

MONTHS_AVERAGED = 12


def list_payslips(storage: Storage) -> list[Payslip]:
    """Newest month first."""
    in_order = sorted(storage.payslips.all(), key=lambda p: p.person_id)
    return sorted(in_order, key=lambda p: p.period, reverse=True)


def averaged(payslips: list[Payslip], person_id: int) -> list[Payslip]:
    """Those of the 12 months that end with the latest payslip of the person, newest first."""
    own = sorted((p for p in payslips if p.person_id == person_id), key=lambda p: p.period)[::-1]
    return [p for p in own if p.period > shift_period(own[0].period, -MONTHS_AVERAGED)]


def _update_salary(person: Person, storage: Storage) -> None:
    payslips = averaged(storage.payslips.all(), person.id)
    if not payslips:
        return  # nothing says otherwise: the amounts stay, and can be edited again
    latest = payslips[0]
    total = sum(p.net_taxable_cents for p in payslips)
    storage.people.save(
        person.model_copy(
            update={
                "gross_cents": latest.gross_cents,
                "net_before_taxes_cents": latest.net_before_taxes_cents,
                "net_taxable_cents": latest.net_taxable_cents,
                "withholding_rate": latest.withholding_rate,
                "net_taxable_avg_cents": Money(Decimal(total) / len(payslips) / 100).to_cents(),
            }
        )
    )


def identified(reading: PayslipReading, storage: Storage) -> PayslipReading:
    """With whose it is, if it is certain."""
    person = find_person(reading.text, storage.people.all())
    return reading.model_copy(update={"person_id": person.id if person else None})


def save_payslip(person_id: int, period: str, amounts: PayslipAmounts, storage: Storage) -> Payslip:
    """In place of any other payslip of its month."""
    person = require_person(person_id, storage)
    payslip = Payslip(person_id=person.id, period=period, **amounts.model_dump())
    storage.payslips.save(payslip)
    _update_salary(person, storage)
    return payslip


def record_payslip(
    reading: PayslipReading,
    storage: Storage,
    person_id: int | None = None,
    period: str | None = None,
    *,
    may_replace: bool = True,
) -> PayslipReading:
    """Keep what was read, unless it has a problem, in place of any other payslip of its month.
    `person_id` and `period` are for when the user says them, whatever was read."""
    person = require_person(person_id, storage) if person_id is not None else None
    if reading.amounts is None:
        return reading
    person = person or find_person(reading.text, storage.people.all())
    if person is None:
        return PayslipReading(problem=PayslipProblem(reason="no_person"))
    period = period or reading.period
    if period is None:
        return PayslipReading(problem=PayslipProblem(reason="no_month"))
    if not may_replace and storage.payslips.get((person.id, period)):
        raise DomainError(f"There is already a payslip of {person.name} for {period}")
    save_payslip(person.id, period, reading.amounts, storage)
    return reading.model_copy(update={"period": period, "person_id": person.id})


def delete_payslip(person_id: int, period: str, storage: Storage) -> None:
    person = require_person(person_id, storage)
    if storage.payslips.get((person_id, period)) is None:
        raise NotFoundError(f"{person.name} has no payslip for {period}")
    storage.payslips.delete((person_id, period))
    _update_salary(person, storage)
