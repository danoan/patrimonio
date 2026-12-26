from decimal import Decimal

from patrimonio_core.models import IncomeTaxReport, IncomeTaxResult, TaxBracket
from patrimonio_core.services.division import withholding_cents
from patrimonio_core.storage import Storage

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


def compute_income_tax(storage: Storage) -> list[IncomeTaxResult]:
    people = sorted(storage.people.all(), key=lambda p: p.id)
    brackets = list_brackets(storage)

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
        declared_monthly_tax = withholding_cents(person)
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


def seed_default_brackets(storage: Storage) -> None:
    """Insert the default French income tax 2024 brackets if there are none."""
    if not storage.tax_brackets.all():
        replace_brackets(DEFAULT_BRACKETS, storage)


def list_brackets(storage: Storage) -> list[TaxBracket]:
    return sorted(storage.tax_brackets.all(), key=lambda b: b.lower_cents)


def replace_brackets(new_brackets: list[tuple[int, int, float]], storage: Storage) -> None:
    """Replace all brackets with a new set."""
    for bracket in storage.tax_brackets.all():
        storage.tax_brackets.delete(bracket.id)
    for lower, upper, rate in new_brackets:
        storage.tax_brackets.save(TaxBracket(lower_cents=lower, upper_cents=upper, rate=rate))


def report(storage: Storage) -> IncomeTaxReport:
    seed_default_brackets(storage)
    return IncomeTaxReport(results=compute_income_tax(storage), brackets=list_brackets(storage))
