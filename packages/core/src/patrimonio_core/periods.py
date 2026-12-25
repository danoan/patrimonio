"""Arithmetic on 'YYYY-MM' periods."""

import calendar
from datetime import date


def current_period() -> str:
    today = date.today()
    return f"{today.year}-{today.month:02d}"


def shift_period(period: str, months: int) -> str:
    year, month = (int(p) for p in period.split("-"))
    total = year * 12 + (month - 1) + months
    return f"{total // 12}-{total % 12 + 1:02d}"


def next_period(period: str) -> str:
    return shift_period(period, 1)


def period_bounds(period: str) -> tuple[date, date]:
    """First and last day of the period."""
    year, month = (int(p) for p in period.split("-"))
    return date(year, month, 1), date(year, month, calendar.monthrange(year, month)[1])


def periods_between(start_period: str, end_period: str) -> list[str]:
    """Inclusive list of periods from start_period to end_period."""
    periods: list[str] = []
    period = start_period
    while period <= end_period:
        periods.append(period)
        period = next_period(period)
    return periods
