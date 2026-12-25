"""What the tab of recurring rules shows."""

from patrimonio_core.models import RecurringRule
from patrimonio_web_client.api import ApiClient


def rules_context(api: ApiClient) -> dict[str, object]:
    overview = api.recurring_overview()
    return {
        "active_rules": overview.active_rules,
        "finished_rules": overview.finished_rules,
        "pending": overview.pending_ids,
        "pending_ids": overview.pending_ids,
        "period": overview.period,
        "progress": overview.progress,
        "account_codes": {a.id: a.code for a in api.accounts(active_only=False)},
        "account_groups": overview.account_groups,
        "fixed_expense_tag": api.settings().fixed_expense_tag,
        "active_categories": _categories(overview.active_rules),
        "finished_categories": _categories(overview.finished_rules),
    }


def _categories(rules: list[RecurringRule]) -> list[str]:
    return sorted({rule.category for rule in rules if rule.category})
