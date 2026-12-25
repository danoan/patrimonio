"""What the tab of recurring rules shows."""

from patrimonio_web_client.api import ApiClient


def rules_context(api: ApiClient) -> dict[str, object]:
    overview = api.recurring_overview()
    rules = overview.active_rules + overview.finished_rules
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
        "categories": sorted({r.category for r in rules if r.category}),
    }
