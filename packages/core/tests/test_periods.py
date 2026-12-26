from datetime import date

import pytest

from patrimonio_core.periods import period_bounds


@pytest.mark.unit
@pytest.mark.parametrize(
    ("period", "last_day"), [("2024-02", 29), ("2026-02", 28), ("2026-04", 30), ("2026-12", 31)]
)
def test_period_bounds(period: str, last_day: int) -> None:
    year, month = (int(p) for p in period.split("-"))
    assert period_bounds(period) == (date(year, month, 1), date(year, month, last_day))
