from decimal import Decimal

import pytest

from patrimonio_core.money import (
    cents_to_input,
    fmt_eur,
    fmt_pct,
    fmt_usd,
    parse_cents,
    parse_percent,
)

NBSP = "\xa0"  # non-breaking space (before € and %)
NNBSP = " "  # narrow no-break space (thousands separator)


@pytest.mark.unit
def test_fmt_eur_zero() -> None:
    assert fmt_eur(0) == f"0,00{NBSP}€"


@pytest.mark.unit
def test_fmt_eur_positive() -> None:
    assert fmt_eur(100) == f"1,00{NBSP}€"


@pytest.mark.unit
def test_fmt_eur_thousands() -> None:
    result = fmt_eur(1_234_56)
    assert f"1{NNBSP}234,56{NBSP}€" == result


@pytest.mark.unit
def test_fmt_eur_negative() -> None:
    result = fmt_eur(-100)
    assert result == f"-1,00{NBSP}€"


@pytest.mark.unit
def test_fmt_usd_zero() -> None:
    assert fmt_usd(0) == "$0.00"


@pytest.mark.unit
def test_fmt_usd_positive() -> None:
    assert fmt_usd(100) == "$1.00"


@pytest.mark.unit
def test_fmt_usd_thousands() -> None:
    result = fmt_usd(1_234_56)
    assert result == "$1,234.56"


@pytest.mark.unit
def test_fmt_usd_negative() -> None:
    result = fmt_usd(-100)
    assert result.startswith("-")
    assert "$1.00" in result


@pytest.mark.unit
def test_fmt_pct_default() -> None:
    result = fmt_pct(0.1234)
    assert f"12,3{NBSP}%" == result


@pytest.mark.unit
def test_fmt_pct_zero() -> None:
    result = fmt_pct(0.0)
    assert f"0,0{NBSP}%" == result


@pytest.mark.unit
def test_fmt_pct_one() -> None:
    result = fmt_pct(1.0)
    assert f"100,0{NBSP}%" == result


@pytest.mark.unit
@pytest.mark.parametrize(
    ("raw", "cents"),
    [
        ("19,99", 1999),
        ("19.99", 1999),
        ("0,29", 29),
        ("-19,99", -1999),
        ("1234567,89", 123_456_789),
        ("1.234,56", 123_456),
        ("1,234.56", 123_456),
        ("1 234,56", 123_456),
        ("1\u202f234\u202f567,89", 123_456_789),
        ("-1.234.567", -123_456_700),
        ("1 234", 123_400),
        ("1.234", 123),
        ("100", 10_000),
        (" 5,5 ", 550),
        ("1,005", 101),  # sub-cent input rounds half up
    ],
)
def test_parse_cents(raw: str, cents: int) -> None:
    assert parse_cents(raw) == cents


@pytest.mark.unit
@pytest.mark.parametrize(
    "raw", ["", "abc", "1,2,3", "1.23,45", "1.234,567,8", "1 2", "1234.567,8", "nan", "inf"]
)
def test_parse_rejects_invalid_numbers(raw: str) -> None:
    with pytest.raises(ValueError):
        parse_cents(raw)
    with pytest.raises(ValueError):
        parse_percent(raw)


@pytest.mark.unit
def test_every_amount_survives_an_edit_round_trip() -> None:
    assert [c for c in range(-100, 100_001) if parse_cents(cents_to_input(c)) != c] == []


@pytest.mark.unit
def test_every_two_decimal_percentage_is_stored_exactly() -> None:
    wrong = [
        p
        for p in range(10_001)
        if Decimal(str(parse_percent(cents_to_input(p)))) != Decimal(p) / 10_000
    ]
    assert wrong == []
