import pytest

from patrimonio_core.memory import InMemoryStorage
from patrimonio_core.models import Account, AccountFlows, EntryTotals, Person, Txn, TxnFilter
from patrimonio_core.periods import current_period, shift_period
from patrimonio_core.schemas import FixedExpenseTagInput, RecurringRuleCreate
from patrimonio_core.services import household, recurring
from patrimonio_core.services.division import compute_split, month_range
from patrimonio_core.services.summary import flows_by_account, summarize, words_in_use
from patrimonio_core.storage import Storage

pytestmark = pytest.mark.unit


@pytest.fixture(name="storage")
def storage_fixture() -> Storage:
    storage = InMemoryStorage()
    household.set_fixed_expense_tag(FixedExpenseTagInput(tag="shared"), storage)
    for code, currency in (("CC", "EUR"), ("SAV", "EUR"), ("USD", "USD")):
        storage.accounts.save(
            Account(
                code=code,
                name=code,
                tier="immediate",
                currency=currency,
                opening_date="2024-01-01",
                opening_cents=0,
            )
        )
    return storage


CC, SAVINGS, DOLLARS = 1, 2, 3


def _add(
    storage: Storage,
    cents: int,
    source: int | None = CC,
    target: int | None = None,
    tags: str | None = None,
    category: str | None = None,
    day: str = "2026-03-10",
    needs_resolution: bool = False,
) -> Txn:
    return storage.txns.save(
        Txn(
            date=day,
            from_account=source,
            to_account=target,
            amount_cents=cents,
            tags=tags,
            category=category,
            needs_resolution=needs_resolution,
        )
    )


def _figures(totals: EntryTotals) -> tuple[str | None, int, int, int, int]:
    return (
        totals.group,
        totals.expenses_cents,
        totals.other_out_cents,
        totals.other_in_cents,
        totals.entries,
    )


def test_expenses_and_the_other_money(storage: Storage) -> None:
    _add(storage, 10000, category="Travel", tags="shared, summer")
    _add(storage, 4000, category="Travel")
    _add(storage, 700, category="Food")
    _add(storage, 900, category="Travel", day="2026-04-01")
    _add(storage, 50, category="Travel", source=None, target=CC, day="2026-03-31")
    march = TxnFilter(date_from="2026-03-01", date_to="2026-03-31", category="Travel")
    summary = summarize(storage, march)
    assert [_figures(t) for t in summary.totals] == [(None, 10000, 4000, 50, 3)]
    assert summary.groups == []


def test_transfers_count_only_as_expenses(storage: Storage) -> None:
    _add(storage, 20000, target=SAVINGS)  # put aside
    assert summarize(storage).totals == []
    _add(storage, 30000, source=SAVINGS, target=CC)  # taken from the savings
    _add(storage, 10000, target=SAVINGS, tags="shared")  # and paid back
    assert [_figures(t) for t in summarize(storage).totals] == [(None, 10000, 0, 0, 1)]


def test_expenses_are_those_of_the_split(storage: Storage) -> None:
    storage.people.save(
        Person(
            name="Ana",
            gross_cents=1,
            net_before_taxes_cents=1,
            net_taxable_cents=1,
            net_taxable_avg_cents=1,
            withholding_rate=0,
        )
    )
    start, end = month_range()
    day = start.isoformat()
    _add(storage, 10000, tags="shared", day=day, needs_resolution=True)
    _add(storage, 5000, tags="shared", source=None, target=CC, day=day)
    _add(storage, 700, tags="shared", target=SAVINGS, day=day)
    _add(storage, 9, tags="shared too", day=day)
    chosen = TxnFilter(date_from=day, date_to=end.isoformat())
    expenses = summarize(storage, chosen).totals[0].expenses_cents
    assert expenses == compute_split(storage, start, end).total_fixed_cents == 15700


def test_without_a_tag_for_expenses(storage: Storage) -> None:
    household.set_fixed_expense_tag(FixedExpenseTagInput(tag=None), storage)
    _add(storage, 100, tags="shared")
    summary = summarize(storage)
    assert summary.expense_tag is None
    assert [_figures(t) for t in summary.totals] == [(None, 0, 100, 0, 1)]


def test_groups(storage: Storage) -> None:
    _add(storage, 100, tags="shared, summer", category="Travel")
    _add(storage, 20, category="", source=None, target=SAVINGS, day="2026-04-01")
    _add(storage, 3, source=DOLLARS, category="Travel")
    totals = summarize(storage).totals
    assert [(t.currency, t.entries) for t in totals] == [("EUR", 2), ("USD", 1)]

    def groups(grouping: object) -> list[tuple[str | None, str, int]]:
        found = summarize(storage, None, grouping).groups  # type: ignore[arg-type]
        return [(g.group, g.currency, g.entries) for g in found]

    assert groups("category") == [(None, "EUR", 1), ("Travel", "EUR", 1), ("Travel", "USD", 1)]
    assert groups("tag") == [
        (None, "EUR", 1),
        (None, "USD", 1),
        ("shared", "EUR", 1),
        ("summer", "EUR", 1),
    ]
    assert groups("month") == [("2026-03", "EUR", 1), ("2026-03", "USD", 1), ("2026-04", "EUR", 1)]
    assert groups("account") == [("CC", "EUR", 1), ("SAV", "EUR", 1), ("USD", "USD", 1)]


def test_rules_that_are_not_in_the_totals(storage: Storage) -> None:
    this, last = current_period(), shift_period(current_period(), -1)

    def rule(description: str, start: str | None, day: int = 5, **other: object) -> int:
        data = RecurringRuleCreate.model_validate(
            {"kind": "fixed", "description": description, "from_account": CC, "amount_cents": 5}
            | {"start_period": start, "day_of_month": day, "tags": "shared, home"}
            | other
        )
        return recurring.create_rule(data, storage).id

    rule("Rent", last)
    rule("Gym", None, category="Sport", tags=None)  # known since this month
    recurring.post_rule(rule("Posted", this), this, storage)
    recurring.skip_rule(rule("Skipped", this), this, storage)
    rule("Later", shift_period(this, 2))

    def missing(**chosen: object) -> list[tuple[str, str]]:
        found = summarize(storage, TxnFilter.model_validate(chosen)).pending_rules
        return sorted((p.period, p.rule.description) for p in found)

    dates = {"date_from": f"{this}-01", "date_to": f"{this}-28"}
    assert missing(**dates) == [(this, "Gym"), (this, "Rent")]
    assert missing(**dates, tag="home") == [(this, "Rent")]
    assert missing(**dates, category="Sport") == [(this, "Gym")]
    assert missing(**dates, account_id=SAVINGS) == []
    assert missing(date_from=f"{this}-06", date_to=f"{this}-28") == []  # they are on the 5th
    assert missing(date_from=f"{last}-01", date_to=f"{last}-28") == [(last, "Rent")]
    assert max(missing(date_from=f"{last}-01"))[0] == shift_period(this, 1)
    assert (this, "Rent") in missing()


def test_words_in_use(storage: Storage) -> None:
    _add(storage, 1, category="Food", tags="home, shared", day="2026-01-02")
    _add(storage, 1, category="Food", tags="home", day="2026-01-01")
    recurring.create_rule(
        RecurringRuleCreate(
            kind="fixed", description="Rent", from_account=CC, amount_cents=1, category="Housing"
        ),
        storage,
    )
    words = words_in_use(storage)
    assert words.expense_tag == "shared"
    assert [(w.word, w.entries, w.last_date) for w in words.categories] == [
        ("Food", 2, "2026-01-02"),
        ("Housing", 0, None),
    ]
    assert [(w.word, w.entries) for w in words.tags] == [("home", 2), ("shared", 1)]


def test_entries_without_accounts(storage: Storage) -> None:
    """Recurring rules can create them. Without a tag, no money moved that is known of."""
    _add(storage, 1800, source=None, tags="shared", category="Home")
    _add(storage, 500, source=None, category="Home")
    summary = summarize(storage, None, "category")
    assert [_figures(t) for t in summary.totals] == [(None, 1800, 0, 0, 1)]
    assert [_figures(t) for t in summary.groups] == [("Home", 1800, 0, 0, 1)]
    assert summary.totals[0].currency == "EUR"
    assert [g.group for g in summarize(storage, None, "account").groups] == [None]


def _moved(account: AccountFlows) -> tuple[int, int, int, int, int]:
    return (
        account.account_id,
        account.in_cents,
        account.out_cents,
        account.net_cents,
        len(account.flows),
    )


def test_flows_by_account_have_transfers_in_both(storage: Storage) -> None:
    _add(storage, 300_000, source=None, target=CC, day="2026-03-01")
    _add(storage, 100_000, day="2026-03-02")
    _add(storage, 50_000, target=SAVINGS, day="2026-03-03")
    _add(storage, 9_900, day="2026-04-01")
    march = TxnFilter(date_from="2026-03-01", date_to="2026-03-31")

    found = flows_by_account(storage, march)
    assert [_moved(account) for account in found] == [
        (CC, 300_000, 150_000, 150_000, 3),
        (SAVINGS, 50_000, 0, 50_000, 1),
    ]
    flows = [(flow.txn.date, flow.direction) for flow in found[0].flows]
    assert flows == [("2026-03-03", "out"), ("2026-03-02", "out"), ("2026-03-01", "in")]

    only = march.model_copy(update={"account_id": SAVINGS})
    assert [_moved(account) for account in flows_by_account(storage, only)] == [
        (SAVINGS, 50_000, 0, 50_000, 1)
    ]


def test_flows_by_account_include_the_entries_to_resolve(storage: Storage) -> None:
    _add(storage, 20_000, needs_resolution=True)
    assert [_moved(account) for account in flows_by_account(storage)] == [
        (CC, 0, 20_000, -20_000, 1)
    ]


def test_flows_by_account_keep_the_currency_and_leave_out_what_has_no_account(
    storage: Storage,
) -> None:
    _add(storage, 100, source=None)
    _add(storage, 200, source=None, target=DOLLARS)
    assert [(a.account_id, a.currency) for a in flows_by_account(storage)] == [(DOLLARS, "USD")]
