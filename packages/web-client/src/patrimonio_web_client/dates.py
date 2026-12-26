"""The months that can be chosen with one click, wherever a page is limited to some dates."""

from patrimonio_core.periods import current_period, period_bounds, shift_period


def date_choice(start: str | None, end: str | None) -> dict[str, object]:
    """What `partials/_date_buttons.html` needs to show that these dates are in use."""
    this_month = current_period()
    periods = {"last_month": shift_period(this_month, -1), "current_month": this_month}
    months: dict[str, tuple[str, str]] = {}
    chosen = "custom" if start or end else None
    for name, period in periods.items():
        first, last = period_bounds(period)
        months[name] = (first.isoformat(), last.isoformat())
        if months[name] == (start, end):
            chosen = name
    return {"months": months, "chosen_dates": chosen, "start": start, "end": end}
