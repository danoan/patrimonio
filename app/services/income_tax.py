from dataclasses import dataclass
from decimal import Decimal

from sqlmodel import Session, col, select

from app.models.tables import Person, TaxBracket

# French income tax 2024 — professional expense deduction
_DEDUCTION_RATE = Decimal("0.10")
_DEDUCTION_MIN_CENTS = 44_200  # 442 €
_DEDUCTION_MAX_CENTS = 1_282_900  # 12 829 €

# Default French income tax 2024 brackets (single person, no family quotient)
DEFAULT_BRACKETS: list[tuple[int, int, float]] = [
    (0, 1_129_400, 0.00),
    (1_129_400, 2_879_700, 0.11),
    (2_879_700, 8_234_100, 0.30),
    (8_234_100, 17_710_600, 0.41),
    (17_710_600, 9_999_999_99, 0.45),
]


@dataclass
class IncomeTaxResult:
    person_name: str
    gross_annual_cents: int
    deduction_cents: int
    taxable_cents: int
    annual_tax_cents: int
    monthly_tax_cents: int
    effective_rate: float
    delta_cents: int  # monthly_tax_cents − declared PAS: bracket calc vs. declared rate


def _professional_deduction(gross: int) -> int:
    raw = int(Decimal(gross) * _DEDUCTION_RATE)
    return min(max(raw, _DEDUCTION_MIN_CENTS), _DEDUCTION_MAX_CENTS)


def _marginal_tax(taxable_cents: int, brackets: list[TaxBracket]) -> int:
    tax = 0
    for bracket in sorted(brackets, key=lambda b: b.lower_cents):
        if taxable_cents <= bracket.lower_cents:
            break
        slice_top = min(taxable_cents, bracket.upper_cents)
        tax += int(Decimal(slice_top - bracket.lower_cents) * Decimal(str(bracket.rate)))
    return tax


def compute_tax_for_income(gross_annual_cents: int, brackets: list[TaxBracket]) -> int:
    """
    Flat bracket calc, no family quotient.
    Applies 10 % professional deduction first, then marginal brackets.
    """
    deduction = _professional_deduction(gross_annual_cents)
    taxable = gross_annual_cents - deduction
    return _marginal_tax(taxable, brackets)


def compute_income_tax(session: Session) -> list[IncomeTaxResult]:
    people = session.exec(select(Person)).all()
    brackets = list(
        session.exec(select(TaxBracket).order_by(col(TaxBracket.lower_cents)))  # type: ignore[arg-type]
    )

    results: list[IncomeTaxResult] = []
    for person in people:
        annual = person.gross_cents * 12
        # Taxable income is estimated from the 12-month average net
        # taxable income, annualized; the deduction shown is just gross − taxable,
        # i.e. an estimate of the professional expenses already netted out
        # on the payslip, not a separate input.
        taxable = person.net_taxable_avg_cents * 12
        deduction = annual - taxable
        annual_tax = _marginal_tax(taxable, brackets)
        monthly_tax = annual_tax // 12
        effective = annual_tax / annual if annual > 0 else 0.0
        declared_monthly_tax = int(
            Decimal(person.net_taxable_cents) * Decimal(str(person.withholding_rate))
        )
        results.append(
            IncomeTaxResult(
                person_name=person.name,
                gross_annual_cents=annual,
                deduction_cents=deduction,
                taxable_cents=taxable,
                annual_tax_cents=annual_tax,
                monthly_tax_cents=monthly_tax,
                effective_rate=effective,
                delta_cents=monthly_tax - declared_monthly_tax,
            )
        )
    return results


def seed_default_brackets(session: Session) -> None:
    """Insert the default French income tax 2024 brackets if the table is empty."""
    existing = session.exec(select(TaxBracket)).first()
    if existing is not None:
        return
    for lower, upper, rate in DEFAULT_BRACKETS:
        session.add(TaxBracket(lower_cents=lower, upper_cents=upper, rate=rate))
    session.commit()


def list_brackets(session: Session) -> list[TaxBracket]:
    return list(
        session.exec(select(TaxBracket).order_by(col(TaxBracket.lower_cents)))  # type: ignore[arg-type]
    )


def replace_brackets(new_brackets: list[tuple[int, int, float]], session: Session) -> None:
    """Replace all brackets with a new set (used from the config form)."""
    for b in session.exec(select(TaxBracket)).all():
        session.delete(b)
    session.flush()
    for lower, upper, rate in new_brackets:
        session.add(TaxBracket(lower_cents=lower, upper_cents=upper, rate=rate))
    session.commit()
