"""The expenses of a month: by category, as bars, and by group of categories, as a pie."""

from collections.abc import Sequence
from dataclasses import dataclass

from patrimonio_core.models import CATEGORY_GROUPS, CategoryGroup, EntrySummary, Split
from patrimonio_core.tags import split_tags
from patrimonio_web_client.charts import pie_slices


@dataclass(frozen=True)
class CategoryBar:
    category: str | None
    cents: int
    share: float  # of the total
    width_pct: float  # 0-100, of the largest


@dataclass(frozen=True)
class GroupSlice:
    group: str
    cents: int
    share: float
    path: str  # see `pie_slices`


@dataclass(frozen=True)
class CurrencyExpenses:
    currency: str
    total_cents: int
    bars: list[CategoryBar]  # the largest first
    slices: list[GroupSlice]  # one for each group, always in the same order
    personal_cents: int  # in the slice of leisure, but not in the bars nor in their total
    personal_is_estimate: bool
    pie_total_cents: int


def _slices(
    bars: list[CategoryBar], groups: dict[str, str], personal_cents: int
) -> list[GroupSlice]:
    cents: dict[str, int] = dict.fromkeys(CATEGORY_GROUPS, 0)
    cents["leisure"] = personal_cents
    for bar in bars:
        cents[groups.get(bar.category or "", "expenses")] += bar.cents
    total = sum(cents.values())
    paths = pie_slices(list(cents.values()))
    return [
        GroupSlice(group, amount, amount / total, path)
        for (group, amount), path in zip(cents.items(), paths, strict=True)
    ]


def expenses_by_currency(
    summary: EntrySummary, category_groups: Sequence[CategoryGroup], split: Split
) -> list[CurrencyExpenses]:
    """One for each currency with expenses, as they cannot be compared to each other.

    What the split leaves to each person is theirs to enjoy: it is leisure. Incomes are in euros.
    """
    personal = max(sum(person.personal_cents for person in split.people), 0)
    group_of = {row.category: row.group for row in category_groups}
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
        personal_cents = personal if totals.currency == "EUR" else 0
        found.append(
            CurrencyExpenses(
                currency=totals.currency,
                total_cents=total,
                bars=bars,
                slices=_slices(bars, group_of, personal_cents),
                personal_cents=personal_cents,
                personal_is_estimate=any(person.estimated_months for person in split.people),
                pie_total_cents=total + personal_cents,
            )
        )
    return found


def missing_expenses(summary: EntrySummary) -> int:
    """How many rules for expenses were not posted yet, and are not in the totals."""
    return sum(
        summary.expense_tag in split_tags(pending.rule.tags) for pending in summary.pending_rules
    )
