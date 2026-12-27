"""The months that can be chosen with one click, wherever a page is limited to some dates."""

from patrimonio_core.periods import current_period, period_bounds, shift_period


def valid_month(raw: str | None) -> str:
    """The current month if it is missing or is not a month."""
    try:
        return period_bounds(raw)[0].isoformat()[:7] if raw else current_period()
    except ValueError:
        return current_period()


def date_choice(start: str | None, end: str | None, next_month: bool = False) -> dict[str, object]:
    """What `partials/_date_buttons.html` needs to show that these dates are in use.
    `next_month`: whether it can be chosen too."""
    this_month = current_period()
    periods = {"last_month": shift_period(this_month, -1), "current_month": this_month}
    if next_month:
        periods["next_month"] = shift_period(this_month, 1)
    months: dict[str, tuple[str, str]] = {}
    chosen = "custom" if start or end else None
    for name, period in periods.items():
        first, last = period_bounds(period)
        months[name] = (first.isoformat(), last.isoformat())
        if months[name] == (start, end):
            chosen = name
    return {"months": months, "chosen_dates": chosen, "start": start, "end": end}
