from datetime import date

import pytest

from patrimonio_core.errors import DomainError
from patrimonio_core.models import Account, RecurringRule
from patrimonio_core.periods import current_period
from patrimonio_core.schemas import RecurringRuleCreate, RecurringRuleUpdate
from patrimonio_core.services.ledger import account_statement
from patrimonio_core.services.recurring import (
    backfill_past_periods,
    create_rule,
    delete_rule,
    finish_rule,
    group_active_rules_by_account,
    installment_progress,
    installments_left,
    is_rule_finished,
    list_rules,
    overview,
    pending_for_period,
    post_all_pending,
    post_chosen,
    post_rule,
    rules_by_status,
    skip_rule,
    update_rule,
)
from patrimonio_core.storage import Storage


def _make_account(storage: Storage, code: str = "ACC") -> Account:
    a = Account(code=code, name=code, tier="immediate", opening_cents=0, opening_date="2024-01-01")
    return storage.accounts.save(a)


def _shift_period(period: str, months: int) -> str:
    year, month = (int(p) for p in period.split("-"))
    total = year * 12 + (month - 1) + months
    return f"{total // 12}-{total % 12 + 1:02d}"


def _make_rule(
    storage: Storage, account_id: int, amount: int = 10000, kind: str = "fixed"
) -> RecurringRule:
    data = RecurringRuleCreate(
        kind=kind,
        description="Test rule",
        to_account=account_id,
        amount_cents=amount,
    )
    return create_rule(data, storage)


@pytest.mark.unit
def test_pending_for_period(storage: Storage) -> None:
    acc = _make_account(storage)
    rule = _make_rule(storage, acc.id)
    pending = pending_for_period("2024-01", storage)
    assert any(r.id == rule.id for r in pending)


@pytest.mark.unit
def test_post_removes_from_pending(storage: Storage) -> None:
    acc = _make_account(storage, "P2")
    rule = _make_rule(storage, acc.id)
    post_rule(rule.id, "2024-01", storage)
    pending = pending_for_period("2024-01", storage)
    assert not any(r.id == rule.id for r in pending)


@pytest.mark.unit
def test_post_rule_copies_tags_to_txn(storage: Storage) -> None:

    acc = _make_account(storage, "P1B")
    data = RecurringRuleCreate(
        kind="fixed",
        description="Test rule",
        to_account=acc.id,
        amount_cents=10000,
        tags="home, fixed",
    )
    rule = create_rule(data, storage)
    event = post_rule(rule.id, "2024-01", storage)
    txn = storage.txns.get(event.txn_id or 0)
    assert txn is not None
    assert txn.tags == "home, fixed"


@pytest.mark.unit
def test_post_all_pending_posts_every_rule(storage: Storage) -> None:
    acc = _make_account(storage, "P2A")
    rule1 = _make_rule(storage, acc.id, amount=1000)
    rule2 = _make_rule(storage, acc.id, amount=2000)
    events = post_all_pending("2024-01", storage)
    assert {e.rule_id for e in events} == {rule1.id, rule2.id}
    assert pending_for_period("2024-01", storage) == []


@pytest.mark.unit
def test_post_all_pending_skips_already_acted_rules(storage: Storage) -> None:
    acc = _make_account(storage, "P2B")
    rule = _make_rule(storage, acc.id)
    skip_rule(rule.id, "2024-01", storage)
    events = post_all_pending("2024-01", storage)
    assert events == []


@pytest.mark.unit
def test_post_all_pending_empty_when_nothing_pending(storage: Storage) -> None:
    assert post_all_pending("2024-01", storage) == []


@pytest.mark.unit
def test_skip_removes_from_pending(storage: Storage) -> None:
    acc = _make_account(storage, "P3")
    rule = _make_rule(storage, acc.id)
    skip_rule(rule.id, "2024-01", storage)
    pending = pending_for_period("2024-01", storage)
    assert not any(r.id == rule.id for r in pending)


@pytest.mark.unit
def test_skip_only_one_month(storage: Storage) -> None:
    """Skipping one month does not affect a different month."""
    acc = _make_account(storage, "P4")
    rule = _make_rule(storage, acc.id)
    skip_rule(rule.id, "2024-01", storage)
    # Should still be pending in February
    pending = pending_for_period("2024-02", storage)
    assert any(r.id == rule.id for r in pending)


@pytest.mark.unit
def test_edit_applies_only_next_post(storage: Storage) -> None:
    """Editing amount does not change already-posted events."""
    acc = _make_account(storage, "P5")
    rule = _make_rule(storage, acc.id, amount=5000)
    event = post_rule(rule.id, "2024-01", storage)
    assert event.amount_cents == 5000

    # Edit rule: new amount for future posts
    update_rule(rule.id, RecurringRuleUpdate(amount_cents=9000), storage)

    # Previous event is unchanged
    assert event.amount_cents == 5000

    # Next post uses new amount
    event2 = post_rule(rule.id, "2024-02", storage)
    assert event2.amount_cents == 9000


@pytest.mark.unit
def test_update_field_description_category_day(storage: Storage) -> None:
    acc = _make_account(storage, "UF1")
    rule = _make_rule(storage, acc.id)
    updated = update_rule(
        rule.id, RecurringRuleUpdate.model_validate({"description": "New desc"}), storage
    )
    assert updated.description == "New desc"
    updated = update_rule(
        rule.id, RecurringRuleUpdate.model_validate({"category": "Fixed expense"}), storage
    )
    assert updated.category == "Fixed expense"
    updated = update_rule(
        rule.id, RecurringRuleUpdate.model_validate({"day_of_month": 15}), storage
    )
    assert updated.day_of_month == 15


@pytest.mark.unit
def test_update_field_amount(storage: Storage) -> None:
    acc = _make_account(storage, "UF2")
    rule = _make_rule(storage, acc.id, amount=5000)
    updated = update_rule(
        rule.id, RecurringRuleUpdate.model_validate({"amount_cents": 7000}), storage
    )
    assert updated.amount_cents == 7000


@pytest.mark.unit
def test_update_field_from_and_to_account(storage: Storage) -> None:
    acc1 = _make_account(storage, "UF5A")
    acc2 = _make_account(storage, "UF5B")
    rule = _make_rule(storage, acc1.id)
    updated = update_rule(
        rule.id, RecurringRuleUpdate.model_validate({"from_account": acc2.id}), storage
    )
    assert updated.from_account == acc2.id
    updated = update_rule(
        rule.id, RecurringRuleUpdate.model_validate({"to_account": acc1.id}), storage
    )
    assert updated.to_account == acc1.id


@pytest.mark.unit
def test_update_field_account_cleared_to_external(storage: Storage) -> None:
    acc = _make_account(storage, "UF6")
    rule = _make_rule(storage, acc.id)
    updated = update_rule(
        rule.id, RecurringRuleUpdate.model_validate({"to_account": None}), storage
    )
    assert updated.to_account is None


@pytest.mark.unit
def test_update_field_invalid_account_raises(storage: Storage) -> None:
    acc = _make_account(storage, "UF7")
    rule = _make_rule(storage, acc.id)
    with pytest.raises(ValueError, match="valid integer"):
        update_rule(rule.id, RecurringRuleUpdate.model_validate({"from_account": "abc"}), storage)
    with pytest.raises(ValueError, match="not found"):
        update_rule(rule.id, RecurringRuleUpdate.model_validate({"from_account": 9999}), storage)


@pytest.mark.unit
def test_update_field_day_out_of_range_raises(storage: Storage) -> None:
    acc = _make_account(storage, "UF3")
    rule = _make_rule(storage, acc.id)
    with pytest.raises(ValueError, match="between 1 and 28"):
        update_rule(rule.id, RecurringRuleUpdate.model_validate({"day_of_month": 31}), storage)


@pytest.mark.unit
def test_update_field_invalid_field_raises(storage: Storage) -> None:
    acc = _make_account(storage, "UF4")
    rule = _make_rule(storage, acc.id)
    with pytest.raises(ValueError, match="Extra inputs are not permitted"):
        update_rule(rule.id, RecurringRuleUpdate.model_validate({"kind": "installment"}), storage)


@pytest.mark.unit
def test_update_field_missing_rule_raises(storage: Storage) -> None:
    with pytest.raises(ValueError, match="not found"):
        update_rule(9999, RecurringRuleUpdate.model_validate({"description": "X"}), storage)


@pytest.mark.unit
def test_installment_auto_stops(storage: Storage) -> None:
    """Installment rule stops appearing in pending after full count is reached."""
    acc = _make_account(storage, "P6")
    data = RecurringRuleCreate(
        kind="installment",
        description="3-month installment",
        to_account=acc.id,
        amount_cents=1000,
        installments=3,
    )
    rule = create_rule(data, storage)

    post_rule(rule.id, "2024-01", storage)
    post_rule(rule.id, "2024-02", storage)
    post_rule(rule.id, "2024-03", storage)

    # Fully paid — should not appear in pending
    pending = pending_for_period("2024-04", storage)
    assert not any(r.id == rule.id for r in pending)


@pytest.mark.unit
def test_installment_progress(storage: Storage) -> None:
    acc = _make_account(storage, "P7")
    data = RecurringRuleCreate(
        kind="installment",
        description="5-month installment",
        to_account=acc.id,
        amount_cents=2000,
        installments=5,
    )
    rule = create_rule(data, storage)
    post_rule(rule.id, "2024-01", storage)
    post_rule(rule.id, "2024-02", storage)

    posted, total = installment_progress(rule.id, storage)
    assert posted == 2
    assert total == 5


@pytest.mark.unit
def test_installment_progress_derives_total_from_start_end_period(storage: Storage) -> None:
    """Installments can be set either as a count or as a start/end period range;
    remaining-count display must work for both."""
    acc = _make_account(storage, "P7B")
    data = RecurringRuleCreate(
        kind="installment",
        description="4-month range",
        to_account=acc.id,
        amount_cents=2000,
        start_period="2024-01",
        end_period="2024-04",
    )
    rule = create_rule(data, storage)
    assert rule.installments is None

    post_rule(rule.id, "2024-01", storage)

    posted, total = installment_progress(rule.id, storage)
    assert posted == 1
    assert total == 4


@pytest.mark.unit
def test_installment_progress_zero_when_neither_available(storage: Storage) -> None:
    acc = _make_account(storage, "P7C")
    rule = _make_rule(storage, acc.id, kind="installment")
    assert installment_progress(rule.id, storage)[1] == 0


@pytest.mark.unit
def test_current_period_matches_today() -> None:
    today = date.today()
    assert current_period() == f"{today.year}-{today.month:02d}"


@pytest.mark.unit
def test_create_rule_stores_end_period(storage: Storage) -> None:
    acc = _make_account(storage, "P8")
    this_period = current_period()
    data = RecurringRuleCreate(
        kind="fixed",
        description="Bounded rule",
        to_account=acc.id,
        amount_cents=1000,
        start_period=this_period,
        end_period=_shift_period(this_period, 2),
    )
    rule = create_rule(data, storage)
    assert rule.start_period == this_period
    assert rule.end_period == _shift_period(this_period, 2)


@pytest.mark.unit
def test_pending_for_period_respects_start_period_bound(storage: Storage) -> None:
    acc = _make_account(storage, "P9")
    this_period = current_period()
    future_start = _shift_period(this_period, 2)
    data = RecurringRuleCreate(
        kind="fixed",
        description="Future start",
        to_account=acc.id,
        amount_cents=1000,
        start_period=future_start,
    )
    rule = create_rule(data, storage)
    assert not any(r.id == rule.id for r in pending_for_period(this_period, storage))
    assert any(r.id == rule.id for r in pending_for_period(future_start, storage))


@pytest.mark.unit
def test_pending_for_period_respects_end_period_bound(storage: Storage) -> None:
    acc = _make_account(storage, "P10")
    this_period = current_period()
    data = RecurringRuleCreate(
        kind="fixed",
        description="Past end",
        to_account=acc.id,
        amount_cents=1000,
        start_period=_shift_period(this_period, -3),
        end_period=_shift_period(this_period, -1),
    )
    rule = create_rule(data, storage)
    assert not any(r.id == rule.id for r in pending_for_period(this_period, storage))


@pytest.mark.unit
def test_backfill_past_periods_creates_txns(storage: Storage) -> None:
    acc = _make_account(storage, "P11")
    this_period = current_period()
    start = _shift_period(this_period, -2)
    data = RecurringRuleCreate(
        kind="fixed",
        description="Backfilled deposit",
        to_account=acc.id,
        amount_cents=2500,
        start_period=start,
    )
    rule = create_rule(data, storage)
    events = backfill_past_periods(rule.id, storage)

    assert [e.period for e in events] == [start, _shift_period(this_period, -1)]
    rows = account_statement(acc.id, storage)
    assert len(rows) == 2

    # The current period itself is left as a normal pending item, not backfilled.
    assert any(r.id == rule.id for r in pending_for_period(this_period, storage))


@pytest.mark.unit
def test_backfill_future_start_period_does_nothing(storage: Storage) -> None:
    acc = _make_account(storage, "P12")
    this_period = current_period()
    data = RecurringRuleCreate(
        kind="fixed",
        description="Future rule",
        to_account=acc.id,
        amount_cents=1000,
        start_period=_shift_period(this_period, 1),
    )
    rule = create_rule(data, storage)
    events = backfill_past_periods(rule.id, storage)
    assert events == []


@pytest.mark.unit
def test_backfill_no_start_period_does_nothing(storage: Storage) -> None:
    acc = _make_account(storage, "P13")
    rule = _make_rule(storage, acc.id)
    events = backfill_past_periods(rule.id, storage)
    assert events == []


@pytest.mark.unit
def test_backfill_respects_end_period(storage: Storage) -> None:
    acc = _make_account(storage, "P14")
    this_period = current_period()
    start = _shift_period(this_period, -3)
    end = _shift_period(this_period, -2)
    data = RecurringRuleCreate(
        kind="fixed",
        description="Bounded backfill",
        to_account=acc.id,
        amount_cents=1500,
        start_period=start,
        end_period=end,
    )
    rule = create_rule(data, storage)
    events = backfill_past_periods(rule.id, storage)
    assert [e.period for e in events] == [start, end]


@pytest.mark.unit
def test_backfill_stops_when_installments_exhausted(storage: Storage) -> None:
    acc = _make_account(storage, "P15")
    this_period = current_period()
    start = _shift_period(this_period, -3)
    data = RecurringRuleCreate(
        kind="installment",
        description="Short installment plan",
        to_account=acc.id,
        amount_cents=1000,
        installments=1,
        start_period=start,
    )
    rule = create_rule(data, storage)
    events = backfill_past_periods(rule.id, storage)
    assert [e.period for e in events] == [start]


@pytest.mark.unit
def test_installment_rule_derives_end_period_from_start_and_count(storage: Storage) -> None:
    acc = _make_account(storage, "P16")
    this_period = current_period()
    data = RecurringRuleCreate(
        kind="installment",
        description="Derived end",
        to_account=acc.id,
        amount_cents=1000,
        installments=4,
        start_period=this_period,
    )
    rule = create_rule(data, storage)
    assert rule.end_period == _shift_period(this_period, 3)


@pytest.mark.unit
def test_installment_rule_without_start_period_has_no_end_period(storage: Storage) -> None:
    acc = _make_account(storage, "P17")
    data = RecurringRuleCreate(
        kind="installment",
        description="Open installment",
        to_account=acc.id,
        amount_cents=1000,
        installments=4,
    )
    rule = create_rule(data, storage)
    assert rule.end_period is None


@pytest.mark.unit
def test_is_rule_finished_by_end_period(storage: Storage) -> None:
    acc = _make_account(storage, "P18")
    this_period = current_period()
    data = RecurringRuleCreate(
        kind="fixed",
        description="Ended rule",
        to_account=acc.id,
        amount_cents=1000,
        start_period=_shift_period(this_period, -3),
        end_period=_shift_period(this_period, -1),
    )
    rule = create_rule(data, storage)
    assert is_rule_finished(rule, storage)


@pytest.mark.unit
def test_is_rule_finished_open_ended_is_false(storage: Storage) -> None:
    acc = _make_account(storage, "P19")
    rule = _make_rule(storage, acc.id)
    assert not is_rule_finished(rule, storage)


@pytest.mark.unit
def test_is_rule_finished_by_installment_count(storage: Storage) -> None:
    acc = _make_account(storage, "P20")
    data = RecurringRuleCreate(
        kind="installment",
        description="Exhausted",
        to_account=acc.id,
        amount_cents=1000,
        installments=1,
    )
    rule = create_rule(data, storage)
    post_rule(rule.id, "2024-01", storage)
    assert is_rule_finished(rule, storage)


@pytest.mark.unit
def test_rules_by_status_splits_active_and_finished(storage: Storage) -> None:
    acc = _make_account(storage, "P21")
    this_period = current_period()
    active_rule = _make_rule(storage, acc.id)
    finished_rule = create_rule(
        RecurringRuleCreate(
            kind="fixed",
            description="Ended",
            to_account=acc.id,
            amount_cents=1000,
            start_period=_shift_period(this_period, -3),
            end_period=_shift_period(this_period, -1),
        ),
        storage,
    )
    active, finished = rules_by_status(storage)
    assert any(r.id == active_rule.id for r in active)
    assert any(r.id == finished_rule.id for r in finished)
    assert not any(r.id == finished_rule.id for r in active)
    assert not any(r.id == active_rule.id for r in finished)


@pytest.mark.unit
def test_delete_rule_keeps_txns_by_default(storage: Storage) -> None:
    acc = _make_account(storage, "P22")
    rule = _make_rule(storage, acc.id)
    txn_event = post_rule(rule.id, "2024-01", storage)

    delete_rule(rule.id, storage)

    rows = account_statement(acc.id, storage)
    assert len(rows) == 1
    assert rows[0].txn.id == txn_event.txn_id
    assert rows[0].txn.recurring_id is None


@pytest.mark.unit
def test_delete_rule_with_delete_txns_removes_them(storage: Storage) -> None:
    acc = _make_account(storage, "P23")
    rule = _make_rule(storage, acc.id)
    post_rule(rule.id, "2024-01", storage)

    delete_rule(rule.id, storage, delete_txns=True)

    rows = account_statement(acc.id, storage)
    assert rows == []


@pytest.mark.unit
def test_delete_rule_missing_raises(storage: Storage) -> None:
    with pytest.raises(ValueError, match="not found"):
        delete_rule(9999, storage)


@pytest.mark.unit
def test_list_rules_orders_by_kind_then_category(storage: Storage) -> None:
    acc = _make_account(storage, "P24")
    create_rule(
        RecurringRuleCreate(
            kind="installment",
            description="Z installment",
            to_account=acc.id,
            amount_cents=1000,
            category="Zeta",
        ),
        storage,
    )
    create_rule(
        RecurringRuleCreate(
            kind="fixed",
            description="B fixed",
            to_account=acc.id,
            amount_cents=1000,
            category="Beta",
        ),
        storage,
    )
    create_rule(
        RecurringRuleCreate(
            kind="fixed",
            description="A fixed",
            to_account=acc.id,
            amount_cents=1000,
            category="Alpha",
        ),
        storage,
    )

    rules = list_rules(storage)
    ordering = [(r.kind, r.category) for r in rules]
    assert ordering == [
        ("fixed", "Alpha"),
        ("fixed", "Beta"),
        ("installment", "Zeta"),
    ]


@pytest.mark.unit
def test_group_active_rules_by_account_sums_inflow(storage: Storage) -> None:
    acc1 = _make_account(storage, "G1")
    acc2 = _make_account(storage, "G2")
    create_rule(
        RecurringRuleCreate(kind="fixed", description="R1", to_account=acc1.id, amount_cents=1000),
        storage,
    )
    create_rule(
        RecurringRuleCreate(kind="fixed", description="R2", to_account=acc1.id, amount_cents=2000),
        storage,
    )
    create_rule(
        RecurringRuleCreate(kind="fixed", description="R3", to_account=acc2.id, amount_cents=500),
        storage,
    )

    groups = {g.account: g for g in group_active_rules_by_account(storage)}
    assert groups[acc1.id].total_cents == 3000
    assert len(groups[acc1.id].flows) == 2
    assert all(f.direction == "in" for f in groups[acc1.id].flows)
    assert groups[acc2.id].total_cents == 500
    assert len(groups[acc2.id].flows) == 1


@pytest.mark.unit
def test_group_active_rules_by_account_nets_inflow_against_outflow(storage: Storage) -> None:
    acc = _make_account(storage, "G7")
    other = _make_account(storage, "G8")
    create_rule(
        RecurringRuleCreate(
            kind="fixed", description="Salary", to_account=acc.id, amount_cents=3000
        ),
        storage,
    )
    create_rule(
        RecurringRuleCreate(
            kind="fixed", description="Rent", from_account=acc.id, amount_cents=1000
        ),
        storage,
    )
    create_rule(
        RecurringRuleCreate(
            kind="fixed",
            description="Transfer to savings",
            from_account=acc.id,
            to_account=other.id,
            amount_cents=500,
        ),
        storage,
    )

    groups = {g.account: g for g in group_active_rules_by_account(storage)}
    # 3000 in - 1000 out - 500 out (transfer) = 1500
    assert groups[acc.id].total_cents == 1500
    assert len(groups[acc.id].flows) == 3
    # The transfer counts as inflow for the destination account too.
    assert groups[other.id].total_cents == 500
    assert groups[other.id].flows[0].direction == "in"


@pytest.mark.unit
def test_group_active_rules_by_account_can_be_negative(storage: Storage) -> None:
    acc = _make_account(storage, "G9")
    create_rule(
        RecurringRuleCreate(
            kind="fixed", description="Big bill", from_account=acc.id, amount_cents=5000
        ),
        storage,
    )
    create_rule(
        RecurringRuleCreate(
            kind="fixed", description="Small credit", to_account=acc.id, amount_cents=1000
        ),
        storage,
    )

    groups = {g.account: g for g in group_active_rules_by_account(storage)}
    assert groups[acc.id].total_cents == -4000


@pytest.mark.unit
def test_group_active_rules_by_account_external_bucket(storage: Storage) -> None:
    acc = _make_account(storage, "G3")
    create_rule(
        RecurringRuleCreate(
            kind="fixed",
            description="External",
            from_account=acc.id,
            amount_cents=750,
        ),
        storage,
    )

    groups = {g.account: g for g in group_active_rules_by_account(storage)}
    assert None in groups
    assert groups[None].total_cents == 750
    assert groups[acc.id].total_cents == -750


@pytest.mark.unit
def test_group_active_rules_by_account_excludes_finished(storage: Storage) -> None:
    acc = _make_account(storage, "G4")
    this_period = current_period()
    create_rule(
        RecurringRuleCreate(
            kind="fixed",
            description="Ended",
            to_account=acc.id,
            amount_cents=999,
            start_period=_shift_period(this_period, -3),
            end_period=_shift_period(this_period, -1),
        ),
        storage,
    )

    groups = group_active_rules_by_account(storage)
    total = sum(g.total_cents for g in groups)
    assert total == 0


@pytest.mark.unit
def test_group_active_rules_by_account_sorted_descending(storage: Storage) -> None:
    acc1 = _make_account(storage, "G5")
    acc2 = _make_account(storage, "G6")
    create_rule(
        RecurringRuleCreate(
            kind="fixed", description="Small", to_account=acc1.id, amount_cents=100
        ),
        storage,
    )
    create_rule(
        RecurringRuleCreate(kind="fixed", description="Big", to_account=acc2.id, amount_cents=5000),
        storage,
    )

    groups = group_active_rules_by_account(storage)
    totals = [g.total_cents for g in groups]
    assert totals == sorted(totals, reverse=True)


@pytest.mark.unit
def test_create_rule_with_notes(storage: Storage) -> None:
    acc = _make_account(storage, "N1")
    data = RecurringRuleCreate(
        kind="fixed",
        description="Rent",
        to_account=acc.id,
        amount_cents=1000,
        notes="3% yearly adjustment",
    )
    rule = create_rule(data, storage)
    assert rule.notes == "3% yearly adjustment"


@pytest.mark.unit
def test_create_rule_without_notes_defaults_none(storage: Storage) -> None:
    acc = _make_account(storage, "N2")
    rule = _make_rule(storage, acc.id)
    assert rule.notes is None


@pytest.mark.unit
def test_update_notes_sets_and_clears(storage: Storage) -> None:
    acc = _make_account(storage, "N3")
    rule = _make_rule(storage, acc.id)

    updated = update_rule(rule.id, RecurringRuleUpdate(notes="Paid by transfer"), storage)
    assert updated.notes == "Paid by transfer"

    cleared = update_rule(rule.id, RecurringRuleUpdate(notes=""), storage)
    assert cleared.notes is None


@pytest.mark.unit
def test_update_notes_missing_rule_raises(storage: Storage) -> None:
    with pytest.raises(ValueError, match="not found"):
        update_rule(9999, RecurringRuleUpdate(notes="x"), storage)


@pytest.mark.unit
def test_create_rule_without_tags_defaults_none(storage: Storage) -> None:
    acc = _make_account(storage, "TG1")
    rule = _make_rule(storage, acc.id)
    assert rule.tags is None


@pytest.mark.unit
def test_update_tags_sets_and_clears(storage: Storage) -> None:
    acc = _make_account(storage, "TG2")
    rule = _make_rule(storage, acc.id)

    updated = update_rule(rule.id, RecurringRuleUpdate(tags="home, fixed"), storage)
    assert updated.tags == "home, fixed"

    cleared = update_rule(rule.id, RecurringRuleUpdate(tags=""), storage)
    assert cleared.tags is None


@pytest.mark.unit
def test_update_tags_missing_rule_raises(storage: Storage) -> None:
    with pytest.raises(ValueError, match="not found"):
        update_rule(9999, RecurringRuleUpdate(tags="x"), storage)


@pytest.mark.unit
def test_rule_is_finished_once_its_last_month_is_posted(storage: Storage) -> None:
    rule = _make_rule(storage, _make_account(storage).id)
    this_period = current_period()
    storage.recurring_rules.save(rule.model_copy(update={"end_period": this_period}))
    assert rules_by_status(storage)[1] == []
    post_rule(rule.id, this_period, storage)
    assert [r.id for r in rules_by_status(storage)[1]] == [rule.id]


@pytest.mark.unit
def test_finish_rule_after_posting_this_month(storage: Storage) -> None:
    rule = _make_rule(storage, _make_account(storage).id)
    this_period = current_period()
    post_rule(rule.id, this_period, storage)
    assert finish_rule(rule.id, storage).end_period == this_period
    assert [r.id for r in rules_by_status(storage)[1]] == [rule.id]
    assert [e.status for e in storage.recurring_events.for_rule(rule.id)] == ["posted"]
    assert pending_for_period(_shift_period(this_period, 1), storage) == []


@pytest.mark.unit
def test_finish_rule_skips_this_month_if_not_posted(storage: Storage) -> None:
    rule = _make_rule(storage, _make_account(storage).id)
    this_period = current_period()
    assert finish_rule(rule.id, storage).end_period == this_period
    assert [r.id for r in rules_by_status(storage)[1]] == [rule.id]
    assert pending_for_period(this_period, storage) == []
    assert storage.txns.all() == []


@pytest.mark.unit
def test_finish_rule_keeps_the_months_posted_ahead(storage: Storage) -> None:
    rule = _make_rule(storage, _make_account(storage).id)
    ahead = _shift_period(current_period(), 2)
    post_rule(rule.id, ahead, storage)
    assert finish_rule(rule.id, storage).end_period == ahead
    assert is_rule_finished(finished := list_rules(storage)[0], storage)
    assert finished.end_period == ahead
    assert len(storage.txns.all()) == 1


@pytest.mark.unit
def test_finish_rule_twice_is_refused(storage: Storage) -> None:
    rule = _make_rule(storage, _make_account(storage).id)
    finish_rule(rule.id, storage)
    with pytest.raises(DomainError, match="already finished"):
        finish_rule(rule.id, storage)


@pytest.mark.unit
def test_finish_rule_not_started_is_refused(storage: Storage) -> None:
    rule = _make_rule(storage, _make_account(storage).id)
    following = _shift_period(current_period(), 1)
    storage.recurring_rules.save(rule.model_copy(update={"start_period": following}))
    with pytest.raises(DomainError, match="not started"):
        finish_rule(rule.id, storage)
    assert list_rules(storage)[0].end_period is None


@pytest.mark.unit
def test_post_chosen_leaves_the_others_pending(storage: Storage) -> None:
    account_id = _make_account(storage).id
    usual, other_amount, left_out = (_make_rule(storage, account_id) for _ in range(3))
    period = current_period()
    amounts = {usual.id: usual.amount_cents, other_amount.id: 95_50}
    post_chosen(period, amounts, storage)
    assert {t.recurring_id: t.amount_cents for t in storage.txns.all()} == amounts
    events = storage.recurring_events.for_period(period)
    assert {e.rule_id: e.amount_cents for e in events} == amounts
    assert [r.id for r in pending_for_period(period, storage)] == [left_out.id]
    assert {r.amount_cents for r in list_rules(storage)} == {usual.amount_cents}


@pytest.mark.unit
def test_post_chosen_posts_nothing_if_one_is_not_pending(storage: Storage) -> None:
    account_id = _make_account(storage).id
    pending, posted = _make_rule(storage, account_id), _make_rule(storage, account_id)
    period = current_period()
    post_rule(posted.id, period, storage)
    with pytest.raises(DomainError, match="not pending"):
        post_chosen(period, {pending.id: 100, posted.id: 100}, storage)
    assert len(storage.txns.all()) == 1


@pytest.mark.unit
def test_installments_left(storage: Storage) -> None:
    account = _make_account(storage)
    this = current_period()

    def rule(**other: object) -> RecurringRule:
        data = {"kind": "installment", "description": "Loan", "to_account": account.id}
        data |= {"amount_cents": 5000}
        return create_rule(RecurringRuleCreate.model_validate(data | other), storage)

    counted = rule(installments=10)
    for months in range(4):
        post_rule(counted.id, _shift_period(this, -months), storage)
    skip_rule(counted.id, _shift_period(this, 1), storage)
    assert installments_left(counted, storage) == 6  # the skipped one is paid later

    start = _shift_period(this, -2)
    dated = rule(installments=5, start_period=start)
    post_rule(dated.id, start, storage)
    assert installments_left(dated, storage) == 4  # last month was forgotten
    skip_rule(dated.id, _shift_period(this, -1), storage)
    assert installments_left(dated, storage) == 3
    assert installments_left(finish_rule(dated.id, storage), storage) == 0

    assert installments_left(rule(), storage) is None
    assert installments_left(rule(kind="fixed", end_period=this), storage) is None
    assert overview(this, storage).left == {counted.id: 6, dated.id: 0}
