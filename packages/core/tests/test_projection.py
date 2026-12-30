import pytest

from patrimonio_core.models import Account, ExpectedYield, RecurringRule, Txn
from patrimonio_core.periods import current_period, next_period, shift_period
from patrimonio_core.schemas import (
    AccountCreate,
    ExceptionalTagInput,
    ExpectedYieldInput,
    RecurringRuleCreate,
)
from patrimonio_core.services.accounts import create_account
from patrimonio_core.services.balances import balance
from patrimonio_core.services.expected_yields import set_expected_yield
from patrimonio_core.services.household import set_exceptional_tag
from patrimonio_core.services.projection import project
from patrimonio_core.services.recurring import create_rule, finish_rule, post_rule, skip_rule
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
    result = project(storage, months=12).months
    assert len(result) == 12


@pytest.mark.unit
def test_projection_periods_are_sequential(storage: Storage) -> None:
    _make_account(storage, "P2", opening=500_000)
    result = project(storage, months=6).months
    periods = [p.period for p in result]
    # Each period should be later than the previous
    for i in range(1, len(periods)):
        assert periods[i] > periods[i - 1]


@pytest.mark.unit
def test_fixed_inflow_increases_balance_each_month(storage: Storage) -> None:
    acc = _make_account(storage, "P3", opening=0)
    _make_rule(storage, to_id=acc.id, amount=50_000)  # +500 €/month
    result = project(storage, months=3).months
    totals = [p.grand_total for p in result]
    assert totals[0] == 50_000
    assert totals[1] == 100_000
    assert totals[2] == 150_000


@pytest.mark.unit
def test_fixed_outflow_decreases_balance_each_month(storage: Storage) -> None:
    acc = _make_account(storage, "P4", opening=300_000)
    _make_rule(storage, from_id=acc.id, amount=100_000)  # -1 000 €/month
    result = project(storage, months=3).months
    totals = [p.grand_total for p in result]
    assert totals[0] == 200_000
    assert totals[1] == 100_000
    assert totals[2] == 0


@pytest.mark.unit
def test_installment_stops_after_count(storage: Storage) -> None:
    acc = _make_account(storage, "P5", opening=0)
    _make_rule(storage, to_id=acc.id, amount=10_000, kind="installment", installments=3)
    result = project(storage, months=5).months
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
    result = project(storage, months=4).months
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
    result = project(storage, months=1).months
    # 120 000 * 1.01 = 121 200
    assert result[0].grand_total == 121_200


@pytest.mark.unit
def test_tier_totals_in_projection(storage: Storage) -> None:
    _make_account(storage, "PI", opening=100_000, tier="immediate")
    _make_account(storage, "PD", opening=200_000, tier="deferred")
    result = project(storage, months=1).months
    assert result[0].tier_totals["immediate"] == 100_000
    assert result[0].tier_totals["deferred"] == 200_000


@pytest.mark.unit
def test_a_rule_posted_ahead_is_not_applied_again(storage: Storage) -> None:
    acc = _make_account(storage, "PA", opening=100_000)
    rule = _make_rule(storage, to_id=acc.id, amount=10_000)
    post_rule(rule.id, next_period(current_period()), storage, amount_cents=12_000)
    # Next month has the amount that was posted, the following one that of the rule.
    assert [p.grand_total for p in project(storage, months=2).months] == [112_000, 122_000]


@pytest.mark.unit
def test_a_rule_skipped_ahead_is_not_applied(storage: Storage) -> None:
    acc = _make_account(storage, "PS", opening=100_000)
    rule = _make_rule(storage, to_id=acc.id, amount=10_000, kind="installment", installments=1)
    skip_rule(rule.id, next_period(current_period()), storage)
    # The installment is still to come.
    assert [p.grand_total for p in project(storage, months=3).months] == [100_000, 110_000, 110_000]


@pytest.mark.unit
def test_installments_posted_ahead_are_counted_once(storage: Storage) -> None:
    acc = _make_account(storage, "PI", opening=0)
    rule = _make_rule(storage, to_id=acc.id, amount=10_000, kind="installment", installments=2)
    post_rule(rule.id, next_period(current_period()), storage)
    assert [p.grand_total for p in project(storage, months=3).months] == [10_000, 20_000, 20_000]


@pytest.mark.unit
def test_entries_of_later_months_are_added_in_their_month(storage: Storage) -> None:
    acc = _make_account(storage, "PE", opening=100_000)
    in_two_months = next_period(next_period(current_period()))
    storage.txns.save(Txn(date=f"{in_two_months}-10", from_account=acc.id, amount_cents=30_000))
    assert [p.grand_total for p in project(storage, months=3).months] == [100_000, 70_000, 70_000]


@pytest.mark.unit
def test_an_account_that_opens_later_is_added_in_its_month(storage: Storage) -> None:
    acc = _make_account(storage, "PO", opening=100_000)
    in_two_months = next_period(next_period(current_period()))
    storage.accounts.save(acc.model_copy(update={"opening_date": f"{in_two_months}-01"}))
    assert [p.grand_total for p in project(storage, months=3).months] == [0, 100_000, 100_000]


@pytest.mark.unit
def test_entries_of_the_rest_of_the_month_are_in_the_first_one(storage: Storage) -> None:
    acc = _make_account(storage, "PM", opening=100_000)
    storage.txns.save(Txn(date=f"{current_period()}-31", from_account=acc.id, amount_cents=30_000))
    assert project(storage, months=1).months[0].grand_total == 70_000


def _totals(storage: Storage, months: int) -> list[int]:
    return [p.grand_total for p in project(storage, months=months).months]


def _entry(
    storage: Storage, months_ago: int, cents: int, account: Account, **fields: object
) -> Txn:
    """In a past month: into the account, or out of it if negative."""
    side = "to_account" if cents > 0 else "from_account"
    period = shift_period(current_period(), -months_ago)
    data = {"date": f"{period}-10", side: account.id, "amount_cents": abs(cents), **fields}
    return storage.txns.save(Txn.model_validate(data))


@pytest.mark.unit
def test_a_finished_rule_is_not_applied(storage: Storage) -> None:
    acc = _make_account(storage, "RF", opening=100_000)
    finish_rule(_make_rule(storage, to_id=acc.id, amount=10_000).id, storage)
    assert _totals(storage, 2) == [100_000, 100_000]


@pytest.mark.unit
@pytest.mark.parametrize("kind", ["fixed", "installment"])
def test_a_rule_counts_from_its_first_month_to_its_last_one(storage: Storage, kind: str) -> None:
    acc = _make_account(storage, "RD", opening=0)
    rule = _make_rule(storage, to_id=acc.id, amount=10_000, kind=kind)
    this = current_period()
    dates = {"start_period": shift_period(this, 2), "end_period": shift_period(this, 3)}
    storage.recurring_rules.save(rule.model_copy(update=dates))
    assert _totals(storage, 4) == [0, 10_000, 20_000, 20_000]


@pytest.mark.unit
def test_irregular_money_is_averaged_since_the_first_entry(storage: Storage) -> None:
    acc = _make_account(storage, "IR", opening=100_000)
    _entry(storage, 4, 1, acc, recurring_id=99)  # of a rule: only tells that the months began
    _entry(storage, 2, -40_000, acc)
    projection = project(storage, months=2)
    assert [p.grand_total for p in projection.months] == [50_001, 40_001]
    irregular = projection.irregular
    assert irregular.first_period == shift_period(current_period(), -4)
    assert irregular.last_period == shift_period(current_period(), -1)
    assert (irregular.monthly_in_cents, irregular.monthly_out_cents) == (0, 10_000)


@pytest.mark.unit
def test_irregular_money_of_other_months_is_not_averaged(storage: Storage) -> None:
    acc = _make_account(storage, "IO", opening=0)
    _entry(storage, 13, 50_000, acc)
    _entry(storage, 0, 1_000, acc)
    projection = project(storage, months=1)
    assert projection.months[0].grand_total == 51_000
    assert projection.irregular.first_period is None
    # The oldest month that counts is 12 months ago: the 12 of them share it.
    _entry(storage, 12, 12_000, acc)
    assert project(storage, months=1).months[0].grand_total == 63_000 + 1_000


@pytest.mark.unit
def test_exceptional_entries_are_left_out(storage: Storage) -> None:
    acc = _make_account(storage, "IE", opening=100_000)
    _entry(storage, 1, -10_000, acc)
    _entry(storage, 1, -50_000, acc, tags="home, one-off")
    assert _totals(storage, 1) == [-20_000]
    set_exceptional_tag(ExceptionalTagInput(tag="one-off"), storage)
    projection = project(storage, months=1)
    assert projection.months[0].grand_total == 30_000
    assert projection.irregular.exceptional_tag == "one-off"


@pytest.mark.unit
def test_transfers_between_savings_do_not_change_the_total(storage: Storage) -> None:
    one, other = (_make_account(storage, code, opening=100_000) for code in ("T1", "T2"))
    _entry(storage, 2, 30_000, one, from_account=other.id)
    projection = project(storage, months=1)
    [month] = projection.months
    assert month.balances == {one.id: 145_000, other.id: 55_000}
    assert month.cautious_total == month.grand_total == month.optimistic_total == 200_000
    irregular = projection.irregular
    assert (irregular.monthly_in_cents, irregular.monthly_out_cents) == (0, 0)


@pytest.mark.unit
def test_money_from_a_checking_account_comes_in(storage: Storage) -> None:
    savings, checking = (_make_account(storage, code, opening=0) for code in ("S", "C"))
    storage.accounts.save(checking.model_copy(update={"account_type": "checking"}))
    _entry(storage, 1, 30_000, savings, from_account=checking.id)
    projection = project(storage, months=1)
    assert projection.months[0].grand_total == 60_000
    assert projection.irregular.monthly_in_cents == projection.change.irregular_cents == 30_000


@pytest.mark.unit
def test_the_rounding_of_the_average_does_not_add_up(storage: Storage) -> None:
    acc = _make_account(storage, "RO", opening=0)
    _entry(storage, 3, 100, acc)  # 33.33 cents per month
    assert project(storage, months=30).change.irregular_cents == 1_000


@pytest.mark.unit
def test_the_range_is_wider_the_further_ahead(storage: Storage) -> None:
    acc = _make_account(storage, "RA", opening=0)
    _entry(storage, 2, 1, acc, recurring_id=99)
    _entry(storage, 1, 200, acc)
    # Months of 0 and 200: a variance of 20 000. √(20 000 × (1 + 1/2)), √(20 000 × (2 + 4/2)).
    months = project(storage, months=2).months
    assert [p.optimistic_total - p.grand_total for p in months] == [173, 283]
    assert [p.grand_total - p.cautious_total for p in months] == [173, 283]


@pytest.mark.unit
def test_one_past_month_does_not_tell_how_much_it_varies(storage: Storage) -> None:
    acc = _make_account(storage, "R1", opening=0)
    _entry(storage, 1, 200, acc)
    [month] = project(storage, months=1).months
    assert month.cautious_total == month.grand_total == month.optimistic_total


@pytest.mark.unit
def test_the_range_counts_half_of_the_return_more_or_less(storage: Storage) -> None:
    acc = _make_account(storage, "RR", opening=120_000)
    set_expected_yield(acc.id, ExpectedYieldInput(annual_rate=0.12), storage)
    [month] = project(storage, months=1).months
    totals = (month.cautious_total, month.grand_total, month.optimistic_total)
    assert totals == (120_600, 121_200, 121_800)


@pytest.mark.unit
def test_a_debt_has_no_return(storage: Storage) -> None:
    acc = _make_account(storage, "RN", opening=-120_000)
    set_expected_yield(acc.id, ExpectedYieldInput(annual_rate=0.12), storage)
    assert _totals(storage, 2) == [-120_000, -120_000]


@pytest.mark.unit
def test_what_the_change_is_made_of_adds_up(storage: Storage) -> None:
    acc = _make_account(storage, "MO", opening=100_000)
    set_expected_yield(acc.id, ExpectedYieldInput(annual_rate=0.05), storage)
    _make_rule(storage, to_id=acc.id, amount=10_000)
    _entry(storage, 3, -7_777, acc)
    _entry(storage, -2, 4_000, acc)
    projection = project(storage, months=12)
    change = projection.change
    assert (change.rules_cents, change.recorded_cents) == (120_000, 4_000)
    assert change.irregular_cents == -31_108  # 7 777 / 3 × 12
    assert change.returns_cents > 0
    made_of = change.rules_cents + change.recorded_cents
    made_of += change.irregular_cents + change.returns_cents
    assert projection.starting_total + made_of == projection.months[-1].grand_total


@pytest.mark.unit
def test_no_months_ahead(storage: Storage) -> None:
    _make_account(storage, "M0", opening=100_000)
    projection = project(storage, months=0)
    assert (projection.starting_total, projection.months) == (100_000, [])
