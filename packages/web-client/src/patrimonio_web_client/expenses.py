"""The expenses of a month by category, as bars."""

from dataclasses import dataclass

from patrimonio_core.models import EntrySummary
from patrimonio_core.tags import split_tags


@dataclass(frozen=True)
class CategoryBar:
    category: str | None
    cents: int
    share: float  # of the total
    width_pct: float  # 0-100, of the largest


@dataclass(frozen=True)
class CurrencyExpenses:
    currency: str
    total_cents: int
    bars: list[CategoryBar]  # the largest first


def expenses_by_currency(summary: EntrySummary) -> list[CurrencyExpenses]:
    """One for each currency with expenses, as they cannot be compared to each other."""
    found: list[CurrencyExpenses] = []
    for totals in summary.totals:
        total = totals.expenses_cents
        groups = [
            group
            for group in summary.groups
            if group.currency == totals.currency and group.expenses_cents > 0
        ]
        if not groups:
            continue
        groups.sort(key=lambda group: (-group.expenses_cents, group.group or ""))
        largest = groups[0].expenses_cents
        bars = [
            CategoryBar(
                category=group.group,
                cents=group.expenses_cents,
                share=group.expenses_cents / total,
                width_pct=group.expenses_cents / largest * 100,
            )
            for group in groups
        ]
        found.append(CurrencyExpenses(totals.currency, total, bars))
    return found


def missing_expenses(summary: EntrySummary) -> int:
    """How many rules for expenses were not posted yet, and are not in the totals."""
    return sum(
        summary.expense_tag in split_tags(pending.rule.tags) for pending in summary.pending_rules
    )
