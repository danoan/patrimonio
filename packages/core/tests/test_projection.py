import pytest

from patrimonio_core.models import Account, ExpectedYield, RecurringRule, Txn
from patrimonio_core.periods import current_period, next_period
from patrimonio_core.schemas import AccountCreate, RecurringRuleCreate
from patrimonio_core.services.accounts import create_account
from patrimonio_core.services.balances import balance
from patrimonio_core.services.projection import project
from patrimonio_core.services.recurring import create_rule, post_rule, skip_rule
from patrimonio_core.storage import Storage


def _make_account(storage: Storage, code: str, opening: int, tier: str = "immediate") -> Account:
    return create_account(
        AccountCreate(
            code=code,
            name=code,
            tier=tier,
            account_type="savings",
            opening_cents=opening,
            opening_date="2024-01-01",
        ),
        storage,
    )


def _make_rule(
    storage: Storage,
    to_id: int | None = None,
    from_id: int | None = None,
    amount: int = 100_000,
    kind: str = "fixed",
    installments: int | None = None,
) -> RecurringRule:
    return create_rule(
        RecurringRuleCreate(
            kind=kind,
            description="test",
            to_account=to_id,
            from_account=from_id,
            amount_cents=amount,
            installments=installments,
        ),
        storage,
    )


@pytest.mark.unit
def test_projection_returns_correct_month_count(storage: Storage) -> None:
    _make_account(storage, "P1", opening=1_000_000)
    result = project(storage, months=12)
    assert len(result) == 12


@pytest.mark.unit
def test_projection_periods_are_sequential(storage: Storage) -> None:
    _make_account(storage, "P2", opening=500_000)
    result = project(storage, months=6)
    periods = [p.period for p in result]
    # Each period should be later than the previous
    for i in range(1, len(periods)):
        assert periods[i] > periods[i - 1]


@pytest.mark.unit
def test_fixed_inflow_increases_balance_each_month(storage: Storage) -> None:
    acc = _make_account(storage, "P3", opening=0)
    _make_rule(storage, to_id=acc.id, amount=50_000)  # +500 €/month
    result = project(storage, months=3)
    totals = [p.grand_total for p in result]
    assert totals[0] == 50_000
    assert totals[1] == 100_000
    assert totals[2] == 150_000


@pytest.mark.unit
def test_fixed_outflow_decreases_balance_each_month(storage: Storage) -> None:
    acc = _make_account(storage, "P4", opening=300_000)
    _make_rule(storage, from_id=acc.id, amount=100_000)  # -1 000 €/month
    result = project(storage, months=3)
    totals = [p.grand_total for p in result]
    assert totals[0] == 200_000
    assert totals[1] == 100_000
    assert totals[2] == 0


@pytest.mark.unit
def test_installment_stops_after_count(storage: Storage) -> None:
    acc = _make_account(storage, "P5", opening=0)
    _make_rule(storage, to_id=acc.id, amount=10_000, kind="installment", installments=3)
    result = project(storage, months=5)
    totals = [p.grand_total for p in result]
    # Months 1–3: +10 000 each; month 4–5: no change
    assert totals[0] == 10_000
    assert totals[1] == 20_000
    assert totals[2] == 30_000
    assert totals[3] == 30_000  # stopped
    assert totals[4] == 30_000


@pytest.mark.unit
def test_installment_remaining_accounts_for_already_posted(storage: Storage) -> None:
    acc = _make_account(storage, "P6", opening=0)
    rule = _make_rule(storage, to_id=acc.id, amount=10_000, kind="installment", installments=4)
    # Post 2 months already
    post_rule(rule.id, "2024-01", storage)
    post_rule(rule.id, "2024-02", storage)
    # Only 2 remaining → should apply for 2 more months
    result = project(storage, months=4)
    totals = [p.grand_total for p in result]
    # Each month adds 10 000 to the actual balance; projection starts from current balance
    base = balance(acc.id, storage)  # 20 000 from already-posted txns
    assert totals[0] == base + 10_000
    assert totals[1] == base + 20_000
    assert totals[2] == base + 20_000  # installment exhausted
    assert totals[3] == base + 20_000


@pytest.mark.unit
def test_yield_compounds_monthly(storage: Storage) -> None:
    acc = _make_account(storage, "P7", opening=120_000)  # 1 200 €
    ey = ExpectedYield(account_id=acc.id, annual_rate=0.12)  # 12 % annual = 1 %/month
    ey = storage.expected_yields.save(ey)
    result = project(storage, months=1)
    # 120 000 * 1.01 = 121 200
    assert result[0].grand_total == 121_200


@pytest.mark.unit
def test_tier_totals_in_projection(storage: Storage) -> None:
    _make_account(storage, "PI", opening=100_000, tier="immediate")
    _make_account(storage, "PD", opening=200_000, tier="deferred")
    result = project(storage, months=1)
    assert result[0].tier_totals["immediate"] == 100_000
    assert result[0].tier_totals["deferred"] == 200_000


@pytest.mark.unit
def test_a_rule_posted_ahead_is_not_applied_again(storage: Storage) -> None:
    acc = _make_account(storage, "PA", opening=100_000)
    rule = _make_rule(storage, to_id=acc.id, amount=10_000)
    post_rule(rule.id, next_period(current_period()), storage, amount_cents=12_000)
    # Next month has the amount that was posted, the following one that of the rule.
    assert [p.grand_total for p in project(storage, months=2)] == [112_000, 122_000]


@pytest.mark.unit
def test_a_rule_skipped_ahead_is_not_applied(storage: Storage) -> None:
    acc = _make_account(storage, "PS", opening=100_000)
    rule = _make_rule(storage, to_id=acc.id, amount=10_000, kind="installment", installments=1)
    skip_rule(rule.id, next_period(current_period()), storage)
    # The installment is still to come.
    assert [p.grand_total for p in project(storage, months=3)] == [100_000, 110_000, 110_000]


@pytest.mark.unit
def test_installments_posted_ahead_are_counted_once(storage: Storage) -> None:
    acc = _make_account(storage, "PI", opening=0)
    rule = _make_rule(storage, to_id=acc.id, amount=10_000, kind="installment", installments=2)
    post_rule(rule.id, next_period(current_period()), storage)
    assert [p.grand_total for p in project(storage, months=3)] == [10_000, 20_000, 20_000]


@pytest.mark.unit
def test_entries_of_later_months_are_added_in_their_month(storage: Storage) -> None:
    acc = _make_account(storage, "PE", opening=100_000)
    in_two_months = next_period(next_period(current_period()))
    storage.txns.save(Txn(date=f"{in_two_months}-10", from_account=acc.id, amount_cents=30_000))
    assert [p.grand_total for p in project(storage, months=3)] == [100_000, 70_000, 70_000]


@pytest.mark.unit
def test_an_account_that_opens_later_is_added_in_its_month(storage: Storage) -> None:
    acc = _make_account(storage, "PO", opening=100_000)
    in_two_months = next_period(next_period(current_period()))
    storage.accounts.save(acc.model_copy(update={"opening_date": f"{in_two_months}-01"}))
    assert [p.grand_total for p in project(storage, months=3)] == [0, 100_000, 100_000]


@pytest.mark.unit
def test_entries_of_the_rest_of_the_month_are_in_the_first_one(storage: Storage) -> None:
    acc = _make_account(storage, "PM", opening=100_000)
    storage.txns.save(Txn(date=f"{current_period()}-31", from_account=acc.id, amount_cents=30_000))
    assert project(storage, months=1)[0].grand_total == 70_000
