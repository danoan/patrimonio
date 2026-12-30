from fastapi import APIRouter

from patrimonio_core.models import ApplyOption, RecurringEvent, RecurringOverview, RecurringRule
from patrimonio_core.periods import current_period
from patrimonio_core.schemas import (
    PeriodInput,
    PostPendingInput,
    RecurringRuleCreate,
    RecurringRuleUpdate,
)
from patrimonio_core.services import recurring
from patrimonio_web_api.dependencies import StorageDep

router = APIRouter(prefix="/recurring-rules", tags=["recurring rules"])


@router.get("")
def list_rules(storage: StorageDep, active_only: bool = True) -> list[RecurringRule]:
    return recurring.list_rules(storage, active_only=active_only)


@router.post("", status_code=201)
def create_rule(
    data: RecurringRuleCreate, storage: StorageDep, refuse_repeated: bool = False
) -> RecurringRule:
    """A rule starting in the past is also posted for every month up to the current one.

    `refuse_repeated`: not if an active one has the same type, description, amount, accounts and
    first month."""
    rule = recurring.create_rule(data, storage, refuse_repeated)
    recurring.backfill_past_periods(rule.id, storage)
    return rule


@router.get("/overview")
def get_overview(storage: StorageDep, period: str | None = None) -> RecurringOverview:
    """Every rule, with what is pending for the period (default: the current month)."""
    return recurring.overview(period or current_period(), storage)


@router.get("/apply-options")
def list_apply_options(storage: StorageDep) -> list[ApplyOption]:
    """Number of pending rules for the current month and the next ones."""
    return recurring.apply_options(storage)


@router.post("/post-pending")
def post_pending(data: PostPendingInput, storage: StorageDep) -> list[RecurringEvent]:
    """All the pending rules of the month, or those chosen, with their amounts for that month."""
    if data.amounts is None:
        return recurring.post_all_pending(data.period, storage)
    return recurring.post_chosen(data.period, data.amounts, storage)


@router.get("/{rule_id}")
def get_rule(rule_id: int, storage: StorageDep) -> RecurringRule:
    return recurring.require_rule(rule_id, storage)


@router.patch("/{rule_id}")
def update_rule(rule_id: int, changes: RecurringRuleUpdate, storage: StorageDep) -> RecurringRule:
    """Affects future posts only."""
    return recurring.update_rule(rule_id, changes, storage)


@router.delete("/{rule_id}", status_code=204)
def delete_rule(rule_id: int, storage: StorageDep, delete_txns: bool = False) -> None:
    recurring.delete_rule(rule_id, storage, delete_txns=delete_txns)


@router.post("/{rule_id}/post", status_code=201)
def post_rule(rule_id: int, data: PeriodInput, storage: StorageDep) -> RecurringEvent:
    return recurring.post_rule(rule_id, data.period, storage)


@router.post("/{rule_id}/skip", status_code=201)
def skip_rule(rule_id: int, data: PeriodInput, storage: StorageDep) -> RecurringEvent:
    return recurring.skip_rule(rule_id, data.period, storage)


@router.post("/{rule_id}/finish")
def finish_rule(rule_id: int, storage: StorageDep) -> RecurringRule:
    """End the rule with the current month, which is skipped if it was not posted."""
    return recurring.finish_rule(rule_id, storage)
