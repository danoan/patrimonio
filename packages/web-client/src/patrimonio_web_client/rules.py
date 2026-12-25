"""What the tab of recurring rules shows."""

from patrimonio_core.models import RecurringRule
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
        "progress": overview.progress,
        "account_codes": {a.id: a.code for a in api.accounts(active_only=False)},
        "account_groups": overview.account_groups,
        "fixed_expense_tag": api.settings().fixed_expense_tag,
    }


def _by_kind(rules: list[RecurringRule]) -> dict[str, list[RecurringRule]]:
    return {kind: [rule for rule in rules if rule.kind == kind] for kind in _KINDS}
