"""Find the month and its amounts in the text of a French payslip.

The text keeps the layout of the page: columns are apart, as in `pdftotext -layout`. An amount that
is not certain is refused, never guessed: each payroll software has its own layout.
"""

import re
import unicodedata
from decimal import Decimal

from patrimonio_core.models import (
    PayslipAmounts,
    PayslipField,
    PayslipProblem,
    PayslipReading,
    PayslipValues,
    Person,
)
from patrimonio_core.money import parse_cents
from patrimonio_core.periods import period_bounds

MAX_BYTES = 10 * 1024 * 1024  # of the PDF

# The other two are in the line of the PAS.
_LABELS: dict[PayslipField, re.Pattern[str]] = {
    "gross_cents": re.compile(
        r"\b(?:salaire|total|remuneration)(?: mensuel(?:le)?)? brute?\b"
        r"(?! (?:de base|horaire|abattu|fiscal))"
    ),
    "net_before_taxes_cents": re.compile(r"\bnet (?:a payer |paye )?avant impot"),
}
_WITHHOLDING_FIELDS: list[PayslipField] = ["net_taxable_cents", "withholding_rate"]
_WITHHOLDING = re.compile(r"\bpreleve(?:ment)? a la source\b|\bpas\b")
_YEARLY = re.compile(r"cumul|\bannee|\bannuel|\bexercice\b|depuis (?:le|janvier)")
_MONTHLY = re.compile(r"\bmois\b|\bmensuel|\bperiode\b")

# 1 234,56 or 1.234,56 or 1234,56, but not a rate, nor part of a date.
_AMOUNT = re.compile(
    r"(?<![\d.,])(?:\d{1,3}(?:[ .,]\d{3})+|\d+)[.,]\d{2}(?![.,]?\d)(?! ?%)",
)
_NUMBER = re.compile(r"(?<![\d.,])((?:\d{1,3}(?:[ .]\d{3})+|\d+))[.,](\d{1,4})(?!\d)")
# Columns are at least two spaces apart, or have a line between them that OCR reads as |.
_CELL = re.compile(r"[^\s|]+(?: [^\s|]+)*")
_CURRENCY = re.compile(r"\beur(?:os?)?\b")

_DAY = r"(\d{2})[/.-](\d{2})[/.-]((?:20)?\d{2})(?!\d)"
_RANGE = re.compile(_DAY + r"\s*(?:au|a|-)\s*" + _DAY)
_MONTH_NAMES = ("jan", "fev", "mar", "avr", "mai", "juin", "juil", "aou") + (
    ("sep", "oct", "nov", "dec")
)
_NAMED_MONTH = re.compile(
    r"\b(janv|fevr?|mars|avr|mai|juin|juil|aout|sept|oct|nov|dec)[a-z]*\.? (20\d{2})\b"
)
_NUMERIC_MONTH = re.compile(r"(?<![\d/.-])(0[1-9]|1[0-2])[/-](20\d{2})\b")
_PERIOD_LABEL = re.compile(r"\bperiode\b")
_TITLE = re.compile(r"\bbulletin\b|(?<!date de )\bpaie\b")
# Neither days, such as the one of the payment, nor time off say which month it is.
_NAMED_DAY = re.compile(r"\b\d{1,2}(?:er)? [a-z]+\.? 20\d{2}\b")
_TITLED = re.compile(r"\b(?:monsieur|madame|mademoiselle|mme|mlle|mr|m\.) ?(?=[a-z])")
_TIME_OFF = re.compile(r"\bconges?\b|\babsences?\b|\brtt\b")

type _Span = tuple[int, int]


def _plain(text: str) -> str:
    """In lower case, without accents, and with every character still in its place."""
    text = unicodedata.normalize("NFC", text.expandtabs())
    plain = (unicodedata.normalize("NFD", c)[0].lower() for c in text)
    return "".join(" " if c.isspace() else c[0] for c in plain)


def _amounts(line: str) -> list[tuple[_Span, int]]:
    found: list[tuple[_Span, int]] = []
    for match in _AMOUNT.finditer(line):
        try:
            found.append((match.span(), parse_cents(match[0])))
        except ValueError:  # such as 1,234.567,89
            continue
    return found


def has_amounts(text: str) -> bool:
    return any(_amounts(_plain(line)) for line in text.splitlines())


def _overlap(a: _Span, b: _Span) -> bool:
    return a[0] < b[1] and b[0] < a[1]


def _cell_around(line: str, label: _Span) -> _Span:
    """The text the label is part of, up to the amounts or the columns next to it."""
    start, end = next(c.span() for c in _CELL.finditer(line) if _overlap(c.span(), label))
    for (left, right), _ in _amounts(line):
        if right <= label[0]:
            start = max(start, right)
        elif left >= label[1]:
            end = min(end, left)
    return start, end


def _is_yearly(lines: list[str], row: int, amount: _Span) -> bool:
    """Whether the nearest header above the amount says that it is a total of the year."""
    for line in reversed(lines[:row]):
        if _amounts(line):
            continue
        for cell in _CELL.finditer(line):
            if _overlap(cell.span(), amount):
                if _YEARLY.search(cell[0]):
                    return True
                if _MONTHLY.search(cell[0]):
                    return False
    return False


def _has_text(line: str, start: int, end: int) -> bool:
    return re.search("[a-z]", _CURRENCY.sub("", line[start:end])) is not None


def _beside(lines: list[str], row: int, cell: _Span) -> set[int]:
    """The amounts that follow a label in its line, until another text."""
    line, found, end = lines[row], set[int](), cell[1]
    for span, cents in _amounts(line):
        if span[0] < cell[1]:
            continue
        if _has_text(line, end, span[0]):
            break
        if not _is_yearly(lines, row, span):
            found.add(cents)
        end = span[1]
    return found


def _candidates(lines: list[str], label: re.Pattern[str]) -> set[int]:
    """What the label may stand for: more than one amount if its occurrences do not agree."""
    readings: list[set[int]] = []
    for row, line in enumerate(lines):
        for match in label.finditer(line):
            cell = _cell_around(line, match.span())
            if not _YEARLY.search(line[cell[0] : cell[1]]) and (found := _beside(lines, row, cell)):
                readings.append(found)
    if not readings:
        return set()
    return readings[0].intersection(*readings) or readings[0].union(*readings)


def _withholdings(lines: list[str]) -> set[tuple[int, Decimal]] | None:
    """The net taxable income and the rate (%) of the PAS, which are certain if they give the amount
    withheld. None if they do not, as when a digit is misread."""
    found: set[tuple[int, Decimal]] = set()
    for line in lines:
        if not _WITHHOLDING.search(line):
            continue
        numbers = [
            Decimal(f"{re.sub('[ .]', '', units)}.{decimals}")
            for units, decimals in _NUMBER.findall(line)
        ]
        triples = list(zip(numbers, numbers[1:], numbers[2:], strict=False))
        matching = {
            (int(base * 100), rate)
            for base, rate, amount in triples
            if base > 0 and rate < 100 and abs(base * rate / 100 - amount) <= Decimal("0.01")
        }
        if triples and not matching:
            return None
        found |= matching
    return found


def _whole_months(text: str) -> set[str]:
    """Those given by their first and last day."""
    found = set[str]()
    for day, month, year, last_day, last_month, last_year in _RANGE.findall(text):
        if (month, year) != (last_month, last_year) or not "01" <= month <= "12":
            continue
        period = f"20{year[-2:]}-{month}"
        if [int(day), int(last_day)] == [bound.day for bound in period_bounds(period)]:
            found.add(period)
    return found


def _named_months(text: str) -> set[str]:
    return {
        f"{year}-{next(i for i, m in enumerate(_MONTH_NAMES, 1) if name.startswith(m)):02d}"
        for name, year in _NAMED_MONTH.findall(text)
    }


def _after(label: re.Pattern[str], lines: list[str]) -> str:
    return "\n".join(line[m.start() :] for line in lines if (m := label.search(line)))


def _period(lines: list[str]) -> str | None:
    """The month, by the clearest of the ways it is written, if they are of a single one."""
    lines = [" ".join(line.split()) for line in lines]
    lines = [line for line in lines if not _TIME_OFF.search(line)]
    labelled = _after(_PERIOD_LABEL, lines)
    lines = [_NAMED_DAY.sub("", line) for line in lines]
    for text in (labelled, _after(_TITLE, lines)):
        numeric = {f"{year}-{month}" for month, year in _NUMERIC_MONTH.findall(text)}
        if found := _whole_months(text) | _named_months(text) | numeric:
            return found.pop() if len(found) == 1 else None
    found = _whole_months("\n".join(lines)) | _named_months("\n".join(lines))
    return found.pop() if len(found) == 1 else None


def _refusal(
    found: dict[PayslipField, set[int]], withholdings: set[tuple[int, Decimal]] | None
) -> PayslipProblem | None:
    if withholdings is None:
        return PayslipProblem(reason="contradiction", fields=_WITHHOLDING_FIELDS)
    counts: dict[PayslipField, int] = {f: len(amounts) for f, amounts in found.items()}
    counts.update(dict.fromkeys(_WITHHOLDING_FIELDS, len(withholdings)))
    missing: list[PayslipField] = [f for f, count in counts.items() if count == 0]
    if missing:
        return PayslipProblem(reason="missing", fields=missing)
    several: list[PayslipField] = [f for f, count in counts.items() if count > 1]
    if several:
        return PayslipProblem(reason="several", fields=several)
    return None


def read_payslip(text: str) -> PayslipReading:
    lines = [_plain(line) for line in text.splitlines()]
    withholdings = _withholdings(lines)
    found: dict[PayslipField, set[int]] = {
        field: _candidates(lines, label) for field, label in _LABELS.items()
    }
    problem = _refusal(found, withholdings)

    certain = PayslipValues()
    if withholdings and len(withholdings) == 1:
        [(certain.net_taxable_cents, rate)] = withholdings
        certain.withholding_rate = float(rate / 100)
    if len(found["gross_cents"]) == 1:
        [certain.gross_cents] = found["gross_cents"]
    if len(found["net_before_taxes_cents"]) == 1:
        [certain.net_before_taxes_cents] = found["net_before_taxes_cents"]

    if gross := certain.gross_cents:
        nets: dict[PayslipField, int | None] = {
            "net_before_taxes_cents": certain.net_before_taxes_cents,
            "net_taxable_cents": certain.net_taxable_cents,
        }
        wrong: list[PayslipField] = [
            f for f, net in nets.items() if net and not gross <= 2 * net <= 2 * gross
        ]
        if wrong:  # any of them may be the wrong one, the gross included
            problem = problem or PayslipProblem(reason="contradiction", fields=wrong)
            certain = certain.model_copy(update=dict.fromkeys(["gross_cents", *wrong]))
    reading = PayslipReading(period=_period(lines), text=text)
    if problem:
        return reading.model_copy(update={"problem": problem, "certain": certain})
    amounts = PayslipAmounts.model_validate(certain.model_dump())
    return reading.model_copy(update={"amounts": amounts})


def find_person(text: str, people: list[Person]) -> Person | None:
    """Who the payslip is of, if a single one of them is named in it. What they are called may be
    only a part of their full name."""
    lines = [" ".join(_plain(line).split()) for line in text.splitlines()]
    # Other names, such as the one of a street, matter only if nobody is called Monsieur or Madame.
    titled = [line[m.end() :] for line in lines if (m := _TITLED.search(line))]
    words = [set(re.findall(r"\w+", line)) for line in titled or lines]
    found: list[Person] = []
    for person in people:
        name = set(re.findall(r"\w+", _plain(person.name)))
        if name and any(name <= line for line in words):
            found.append(person)
    return found[0] if len(found) == 1 else None
