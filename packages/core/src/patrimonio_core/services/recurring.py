from patrimonio_core.errors import DomainError, NotFoundError
from patrimonio_core.models import (
    AccountNetGroup,
    AccountRuleFlow,
    ApplyOption,
    RecurringEvent,
    RecurringOverview,
    RecurringRule,
    Txn,
)
from patrimonio_core.periods import current_period, periods_between, shift_period
from patrimonio_core.schemas import RecurringRuleCreate, RecurringRuleUpdate, apply_update
from patrimonio_core.services import ledger
from patrimonio_core.services.accounts import require_account
from patrimonio_core.storage import Storage

APPLY_AHEAD_MONTHS = 2


def require_rule(rule_id: int, storage: Storage) -> RecurringRule:
    rule = storage.recurring_rules.get(rule_id)
    if rule is None:
        raise NotFoundError(f"Rule {rule_id} not found")
    return rule


def create_rule(data: RecurringRuleCreate, storage: Storage) -> RecurringRule:
    for account_id in (data.from_account, data.to_account):
        if account_id is not None:
            require_account(account_id, storage)

    rule = RecurringRule(**data.model_dump())
    if data.kind == "installment" and data.start_period and data.installments:
        # Installment rules are registered by date range like any other rule;
        # the installment count just derives that range's length. Remaining
        # installments is still tracked and surfaced separately for display.
        rule.end_period = shift_period(data.start_period, data.installments - 1)
    return storage.recurring_rules.save(rule)


def backfill_past_periods(rule_id: int, storage: Storage) -> list[RecurringEvent]:
    """Auto-post any periods from start_period up to (but excluding) the current
    period that fall within the rule's range. Used right after creating a rule
    whose start_period is already in the past, so history isn't left dangling
    as forever-pending.
    """
    rule = require_rule(rule_id, storage)
    this_period = current_period()
    if not rule.start_period or rule.start_period >= this_period:
        return []

    range_end = min(rule.end_period, this_period) if rule.end_period else this_period
    events: list[RecurringEvent] = []
    for period in periods_between(rule.start_period, range_end):
        if period >= this_period or _installments_used_up(rule, storage):
            break
        events.append(post_rule(rule_id, period, storage))
    return events


def posted_count(rule_id: int, storage: Storage) -> int:
    return sum(e.status == "posted" for e in storage.recurring_events.for_rule(rule_id))


def _installments_used_up(rule: RecurringRule, storage: Storage) -> bool:
    if rule.kind == "installment" and rule.installments is not None:
        return posted_count(rule.id, storage) >= rule.installments
    return False


def pending_for_period(period: str, storage: Storage) -> list[RecurringRule]:
    """Active rules with no event for the period, excluding finished installments."""
    acted_rule_ids = {e.rule_id for e in storage.recurring_events.for_period(period)}
    return [
        rule
        for rule in list_rules(storage)
        if rule.id not in acted_rule_ids
        and not (rule.start_period and period < rule.start_period)
        and not (rule.end_period and period > rule.end_period)
        and not _installments_used_up(rule, storage)
    ]


def apply_options(storage: Storage) -> list[ApplyOption]:
    """The current month and the next two, each with how many rules are still pending."""
    this_period = current_period()
    periods = [shift_period(this_period, i) for i in range(APPLY_AHEAD_MONTHS + 1)]
    return [
        ApplyOption(period=p, pending_count=len(pending_for_period(p, storage))) for p in periods
    ]


def _require_not_acted_on(rule_id: int, period: str, storage: Storage) -> None:
    if any(e.period == period for e in storage.recurring_events.for_rule(rule_id)):
        raise DomainError(f"Rule {rule_id} already acted on for period {period}")


def post_rule(
    rule_id: int, period: str, storage: Storage, amount_cents: int | None = None
) -> RecurringEvent:
    """Create txn + event, with the amount of the rule unless this month has another."""
    rule = require_rule(rule_id, storage)
    amount_cents = amount_cents or rule.amount_cents
    _require_not_acted_on(rule_id, period, storage)
    txn = storage.txns.save(
        Txn(
            date=f"{period}-{min(rule.day_of_month, 28):02d}",
            from_account=rule.from_account,
            to_account=rule.to_account,
            amount_cents=amount_cents,
            category=rule.category,
            comment=rule.description,
            tags=rule.tags,
            recurring_id=rule_id,
        )
    )
    return storage.recurring_events.save(
        RecurringEvent(
            rule_id=rule_id,
            period=period,
            status="posted",
            amount_cents=amount_cents,
            txn_id=txn.id,
        )
    )


def post_all_pending(period: str, storage: Storage) -> list[RecurringEvent]:
    """Post every rule still pending for the period, in day-of-month order."""
    pending = sorted(pending_for_period(period, storage), key=lambda r: r.day_of_month)
    return [post_rule(rule.id, period, storage) for rule in pending]


def post_chosen(period: str, amounts: dict[int, int], storage: Storage) -> list[RecurringEvent]:
    """Post some of the pending rules, each with its amount for this month: `{rule_id: cents}`.

    The others stay pending. Nothing is posted if one of them is not pending.
    """
    pending = {rule.id: rule for rule in pending_for_period(period, storage)}
    for rule_id in amounts:
        if rule_id not in pending:
            raise DomainError(f"Rule {rule_id} is not pending for period {period}")
    in_order = sorted(amounts, key=lambda rule_id: pending[rule_id].day_of_month)
    return [post_rule(rule_id, period, storage, amounts[rule_id]) for rule_id in in_order]


def skip_rule(rule_id: int, period: str, storage: Storage) -> RecurringEvent:
    """Mark one month as skipped (no txn)."""
    require_rule(rule_id, storage)
    _require_not_acted_on(rule_id, period, storage)
    return storage.recurring_events.save(
        RecurringEvent(rule_id=rule_id, period=period, status="skipped")
    )


def update_rule(rule_id: int, changes: RecurringRuleUpdate, storage: Storage) -> RecurringRule:
    """Edit the rule; takes effect on the next post, not retroactively."""
    rule = require_rule(rule_id, storage)
    for account_id in (changes.from_account, changes.to_account):
        if account_id is not None:
            require_account(account_id, storage)
    return storage.recurring_rules.save(apply_update(rule, changes))


def installment_progress(rule_id: int, storage: Storage) -> tuple[int, int]:
    """Return (posted_count, total_installments).

    total comes from the rule's explicit installments count when set, or is
    derived from the start/end period range otherwise (a rule can be created
    either way). 0 if neither is available.
    """
    rule = require_rule(rule_id, storage)
    total = rule.installments
    if total is None and rule.kind == "installment" and rule.start_period and rule.end_period:
        total = len(periods_between(rule.start_period, rule.end_period))
    return posted_count(rule_id, storage), total or 0


def installments_left(rule: RecurringRule, storage: Storage) -> int | None:
    """Those still to post, a month forgotten earlier included. None if the rule has no end."""
    if rule.kind != "installment" or (rule.installments is None and rule.end_period is None):
        return None
    if is_rule_finished(rule, storage):
        return 0
    limits: list[int] = []
    if rule.installments is not None:
        limits.append(rule.installments - posted_count(rule.id, storage))
    if rule.end_period is not None:  # a skipped month is not made up for after the last one
        acted_on = {e.period for e in storage.recurring_events.for_rule(rule.id)}
        months = periods_between(rule.start_period or current_period(), rule.end_period)
        limits.append(sum(period not in acted_on for period in months))
    return min(limits)


def list_rules(storage: Storage, active_only: bool = True) -> list[RecurringRule]:
    """Ordered by kind, then category (rules without one first)."""
    rules = [r for r in storage.recurring_rules.all() if r.active or not active_only]
    return sorted(rules, key=lambda r: (r.kind, r.category or "", r.id))


def is_rule_finished(rule: RecurringRule, storage: Storage) -> bool:
    """True once its installments are used up, or no month up to its last one is left to act on."""
    if _installments_used_up(rule, storage):
        return True
    return bool(rule.end_period) and not _months_left(rule, rule.end_period, storage)


def _months_left(rule: RecurringRule, last_period: str, storage: Storage) -> list[str]:
    """Months from the current one (or the rule's first) that were neither posted nor skipped."""
    acted_on = {e.period for e in storage.recurring_events.for_rule(rule.id)}
    first_period = max(current_period(), rule.start_period or "")
    return [p for p in periods_between(first_period, last_period) if p not in acted_on]


def finish_rule(rule_id: int, storage: Storage) -> RecurringRule:
    """End the rule with the current month, which is skipped if it was not posted.

    Months already posted ahead are kept: the rule then ends with the last of them.
    """
    rule = require_rule(rule_id, storage)
    if is_rule_finished(rule, storage):
        raise DomainError(f"Rule {rule_id} is already finished")
    events = storage.recurring_events.for_rule(rule_id)
    last_period = max([current_period(), *(e.period for e in events if e.status == "posted")])
    if rule.start_period and rule.start_period > last_period:
        raise DomainError(f"Rule {rule_id} has not started yet: delete it instead")
    for period in _months_left(rule, last_period, storage):
        skip_rule(rule_id, period, storage)
    return storage.recurring_rules.save(rule.model_copy(update={"end_period": last_period}))


def rules_by_status(storage: Storage) -> tuple[list[RecurringRule], list[RecurringRule]]:
    """Split rules into (ongoing, finished) buckets for display."""
    active: list[RecurringRule] = []
    finished: list[RecurringRule] = []
    for rule in list_rules(storage):
        (finished if is_rule_finished(rule, storage) else active).append(rule)
    return active, finished


def _group_by_account(rules: list[RecurringRule]) -> list[AccountNetGroup]:
    accounts_seen = {account for r in rules for account in (r.to_account, r.from_account)}
    result: list[AccountNetGroup] = []
    for account in accounts_seen:
        flows: list[AccountRuleFlow] = []
        net = 0
        for rule in rules:
            if rule.to_account == account:
                flows.append(AccountRuleFlow(rule=rule, direction="in"))
                net += rule.amount_cents
            if rule.from_account == account:
                flows.append(AccountRuleFlow(rule=rule, direction="out"))
                net -= rule.amount_cents
        result.append(AccountNetGroup(account=account, total_cents=net, flows=flows))
    return sorted(result, key=lambda g: g.total_cents, reverse=True)


def group_active_rules_by_account(storage: Storage) -> list[AccountNetGroup]:
    """Group currently-active rules by account, netting inflow against outflow.

    Each account that appears as either a rule's from_account or to_account
    gets one group; its total is the sum of rules paying into it minus the
    sum of rules paying out of it (an internal transfer between two of the
    user's own accounts therefore counts as an outflow for one and an
    inflow for the other). Rules with no account on a given side (external)
    are grouped under the None key. Sorted by net total descending.
    """
    return _group_by_account(rules_by_status(storage)[0])


def overview(period: str, storage: Storage) -> RecurringOverview:
    active, finished = rules_by_status(storage)
    return RecurringOverview(
        period=period,
        active_rules=active,
        finished_rules=finished,
        pending_ids=[r.id for r in pending_for_period(period, storage)],
        handled={e.rule_id: e.status for e in storage.recurring_events.for_period(period)},
        progress={r.id: installment_progress(r.id, storage) for r in active + finished},
        left={
            r.id: left
            for r in active + finished
            if (left := installments_left(r, storage)) is not None
        },
        account_groups=_group_by_account(active),
    )


def delete_rule(rule_id: int, storage: Storage, delete_txns: bool = False) -> None:
    """Delete a rule and its events. Attached txns are either deleted too
    (delete_txns=True) or kept but detached from the (now gone) rule.
    """
    require_rule(rule_id, storage)
    for event in storage.recurring_events.for_rule(rule_id):
        storage.recurring_events.delete(event.id)
    for txn in storage.txns.for_rule(rule_id):
        if delete_txns:
            ledger.delete_txn(txn.id, storage)
        else:
            storage.txns.save(txn.model_copy(update={"recurring_id": None}))
    storage.recurring_rules.delete(rule_id)
