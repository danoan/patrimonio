"""What the tab of recurring rules shows."""

from patrimonio_core.models import RecurringOverview, RecurringRule
from patrimonio_web_client.api import ApiClient

_KINDS = ("fixed", "installment")


def rules_context(api: ApiClient) -> dict[str, object]:
    overview = api.recurring_overview()
    # The ones to act on come first: only a few rules are shown until more are asked for.
    active = sorted(overview.active_rules, key=lambda rule: rule.id not in overview.pending_ids)
    rules = {"active": _by_kind(active), "finished": _by_kind(overview.finished_rules)}
    return {
        "rules": rules,
        "categories": {
            f"{status}-{kind}": sorted({rule.category for rule in found if rule.category})
            for status, by_kind in rules.items()
            for kind, found in by_kind.items()
        },
        "pending": overview.pending_ids,
        "pending_ids": overview.pending_ids,
        "period": overview.period,
        "statuses": {rule.id: _status(rule, overview) for rule in active + overview.finished_rules},
        "progress": overview.progress,
        "account_names": {a.id: a.name for a in api.accounts(active_only=False)},
        "account_groups": overview.account_groups,
        "fixed_expense_tag": api.settings().fixed_expense_tag,
    }


def _status(rule: RecurringRule, overview: RecurringOverview) -> str:
    """Of the current month, as in the keys `recurring_list.status_*`."""
    if rule.id in overview.pending_ids:
        return "pending"
    if rule.id in overview.handled:
        return overview.handled[rule.id]
    return "starts" if (rule.start_period or "") > overview.period else "finished"


def _by_kind(rules: list[RecurringRule]) -> dict[str, list[RecurringRule]]:
    return {kind: [rule for rule in rules if rule.kind == kind] for kind in _KINDS}
