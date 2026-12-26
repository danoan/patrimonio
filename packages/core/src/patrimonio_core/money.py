import re
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation


@dataclass(frozen=True)
class Money:
    amount: Decimal
    currency: str = "EUR"

    @classmethod
    def from_cents(cls, cents: int, currency: str = "EUR") -> "Money":
        return cls(Decimal(cents) / 100, currency)

    def to_cents(self) -> int:
        return int((self.amount * 100).to_integral_value(ROUND_HALF_UP))

    def __add__(self, other: "Money") -> "Money":
        if self.currency != other.currency:
            raise ValueError(f"Cannot add {self.currency} and {other.currency}")
        return Money(self.amount + other.amount, self.currency)

    def __sub__(self, other: "Money") -> "Money":
        if self.currency != other.currency:
            raise ValueError(f"Cannot subtract {self.currency} and {other.currency}")
        return Money(self.amount - other.amount, self.currency)

    def __mul__(self, factor: Decimal | int | float) -> "Money":
        return Money(self.amount * Decimal(str(factor)), self.currency)

    def __neg__(self) -> "Money":
        return Money(-self.amount, self.currency)


# Digits in groups of three, and maybe decimals after the other separator.
_GROUPED = re.compile(r"-?\d{1,3}(?:(?P<sep>[\s.,])\d{3})(?:(?P=sep)\d{3})*(?P<decimals>[.,]\d*)?")


def _without_thousands_separators(text: str) -> str:
    """'1.234,56', '1,234.56' or '1 234,56' → '1234,56'. The web client's app.js does the same.

    A single comma or dot is always the decimal separator: '1.234' is left as it is.
    """
    match = _GROUPED.fullmatch(text)
    if not match:
        return text
    sep, decimals = match["sep"], match["decimals"]
    if sep in ".," and text.count(sep) == 1 and not decimals:
        return text
    return text.replace(sep, "")


def _parse_decimal(raw: str) -> Decimal:
    """Parse user input exactly; both '12,34' and '12.34' are accepted."""
    try:
        value = Decimal(_without_thousands_separators(raw.strip()).replace(",", "."))
    except InvalidOperation as exc:
        raise ValueError(f"invalid number: {raw!r}") from exc
    if not value.is_finite():
        raise ValueError(f"invalid number: {raw!r}")
    return value


def parse_cents(raw: str) -> int:
    """'19,99' → 1999. The only way typed amounts should become cents: going
    through float loses a cent on ~7% of amounts (int(19.99 * 100) == 1998)."""
    return Money(_parse_decimal(raw)).to_cents()


def parse_percent(raw: str) -> float:
    """'12,4' → 0.124, as the float closest to the exact decimal rate."""
    return float(_parse_decimal(raw) / 100)


def cents_to_input(cents: int) -> str:
    """1999 → '19,99': the text for an edit field, the inverse of `parse_cents`."""
    return f"{Decimal(cents) / 100:.2f}".replace(".", ",")


def fmt_eur(cents: int) -> str:
    """Format cents as fr-FR EUR string: 1 234,56 €"""
    amount = Decimal(cents) / 100
    negative = amount < 0
    amount = abs(amount)
    integer_part, _, decimal_part = f"{amount:.2f}".partition(".")
    # Add thousands separator (narrow no-break space)
    groups: list[str] = []
    s = integer_part
    while len(s) > 3:
        groups.append(s[-3:])
        s = s[:-3]
    groups.append(s)
    formatted_int = " ".join(reversed(groups))
    result = f"{formatted_int},{decimal_part} €"
    return f"-{result}" if negative else result


def fmt_usd(cents: int) -> str:
    """Format cents as USD string: $1,234.56"""
    amount = Decimal(cents) / 100
    negative = amount < 0
    amount = abs(amount)
    formatted = f"{amount:,.2f}"
    result = f"${formatted}"
    return f"-{result}" if negative else result


def fmt_pct(rate: float, decimals: int = 1) -> str:
    """Format a float rate as percentage: 0.1234 → '12,3 %'"""
    value = rate * 100
    formatted = f"{value:.{decimals}f}".replace(".", ",")
    return f"{formatted} %"
