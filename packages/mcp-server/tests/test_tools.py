"""Each tool as an agent uses it, with a real MCP client over the real API."""

import asyncio
import json
from collections.abc import Callable
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import httpx2
import pytest
from mcp import Client
from mcp.client.streamable_http import streamable_http_client

from patrimonio_core.memory import InMemoryStorage
from patrimonio_core.models import (
    AccountValuation,
    AgentInfo,
    PayslipAmounts,
    PayslipProblem,
    PayslipReading,
    Txn,
)
from patrimonio_core.periods import current_period, shift_period
from patrimonio_core.schemas import (
    AccountCreate,
    AccountUpdate,
    AgentCreate,
    FixedExpenseTagInput,
    PersonCreate,
    RecurringRuleCreate,
    RecurringRuleUpdate,
    TxnCreate,
)
from patrimonio_core.services import (
    accounts,
    agents,
    division,
    history,
    household,
    ledger,
    people,
    recurring,
    stocks,
)
from patrimonio_mcp_server.api import ApiClient
from patrimonio_web_api.routers import payslips

pytestmark = pytest.mark.integration

THIS = current_period()
CHANGING = {
    "create_entry",
    "create_recurring_rule",
    "post_recurring_rules",
    "record_eur_trade",
    "record_usd_event",
    "upload_payslip",
    "add_note",
    "update_entry",
    "update_recurring_rule",
}


class Agent:
    """A real client. `call` gives the answer, and `refused` the message."""

    def __init__(self, url: str, storage: InMemoryStorage) -> None:
        self._url = url
        self.info = agents.create_agent(AgentCreate(name="Claude"), storage)

    def _run(self, use: Callable[[Client], Any]) -> Any:
        async def run() -> Any:
            headers = {"Authorization": f"Bearer {self.info.token}"}
            async with (
                httpx2.AsyncClient(headers=headers) as http,
                Client(streamable_http_client(self._url, http_client=http)) as client,
            ):
                return await use(client)

        return asyncio.run(run())

    def tools(self) -> list[Any]:
        return self._run(lambda client: client.list_tools()).tools

    def call(self, name: str, **arguments: object) -> Any:
        result = self._run(lambda client: client.call_tool(name, arguments))
        assert not result.is_error, result.content
        return result.structured_content

    def refused(self, name: str, **arguments: object) -> str:
        result = self._run(lambda client: client.call_tool(name, arguments))
        assert result.is_error, result.structured_content
        return result.content[0].text


@pytest.fixture(name="agent")
def agent_fixture(url: str, storage: InMemoryStorage) -> Agent:
    for code, name in (("CC", "Checking"), ("SAV", "Savings")):
        accounts.create_account(
            AccountCreate(
                code=code,
                name=name,
                tier="immediate",
                opening_cents=100000,
                opening_date="2024-01-01",
            ),
            storage,
        )
    household.set_fixed_expense_tag(FixedExpenseTagInput(tag="shared"), storage)
    return Agent(url, storage)


CC, SAVINGS = 1, 2


def _entry(storage: InMemoryStorage, cents: int, day: str = "2026-03-10", **other: object) -> Txn:
    data = {"date": day, "from_account": CC, "amount_cents": cents}
    return ledger.create_txn(TxnCreate.model_validate(data | other), storage)


def _rule(storage: InMemoryStorage, description: str = "Rent", **other: object) -> int:
    data = {"kind": "fixed", "description": description, "from_account": CC, "amount_cents": 80000}
    return recurring.create_rule(RecurringRuleCreate.model_validate(data | other), storage).id


def _person(storage: InMemoryStorage, name: str, net: int) -> None:
    people.create_person(
        PersonCreate(
            name=name,
            gross_cents=77777701,
            net_before_taxes_cents=net,
            net_taxable_cents=0,
            net_taxable_avg_cents=88888801,
            withholding_rate=0.1234,
        ),
        storage,
    )


def test_only_the_tools_that_record_are_declared_so(agent: Agent) -> None:
    tools = {tool.name: tool for tool in agent.tools()}
    assert len(tools) == 18
    assert {n for n, tool in tools.items() if not tool.annotations.read_only_hint} == CHANGING
    destructive = {n for n, tool in tools.items() if tool.annotations.destructive_hint}
    assert destructive & CHANGING == {"update_entry", "update_recurring_rule"}
    for tool in tools.values():
        assert tool.description
        assert tool.input_schema["type"] == "object"


def test_people_without_their_income(agent: Agent, storage: InMemoryStorage) -> None:
    _person(storage, "Ana", 200000)
    _person(storage, "Bruno", 300000)
    assert agent.call("list_people") == {"names": ["Ana", "Bruno"]}


def test_no_tool_gives_gross_salaries_or_rates(agent: Agent, storage: InMemoryStorage) -> None:
    _person(storage, "Ana", 200000)
    entry = _entry(storage, 100, tags="shared")
    _rule(storage)
    for tool in agent.tools():
        if tool.name in CHANGING:
            continue
        needed = {"entry_id": entry.id} if tool.name == "get_entry" else {}
        answer = json.dumps(agent.call(tool.name, **needed))
        for secret in ("777777", "888888", "0.1234", "12.34"):
            assert secret not in answer, tool.name


def test_rules(agent: Agent, storage: InMemoryStorage) -> None:
    loan = _rule(storage, "Loan", kind="installment", amount_cents=5000, installments=10)
    for months in range(1, 5):
        recurring.post_rule(loan, shift_period(THIS, -months), storage)
    rent = _rule(storage, start_period=shift_period(THIS, -1), notes="Paid to Marie")
    old = _rule(storage, "Old", to_account=SAVINGS)
    recurring.finish_rule(old, storage)

    found = agent.call("list_recurring_rules")
    assert found["month"] == THIS
    by_name = {rule["description"]: rule for rule in found["rules"]}
    assert set(by_name) == {"Loan", "Rent"}
    assert by_name["Loan"]["installments_left"] == 6
    assert by_name["Loan"]["amount_left"] == "300.00"
    assert by_name["Rent"] == {
        "id": rent,
        "description": "Rent",
        "kind": "fixed",
        "direction": "goes out",
        "amount": "800.00",
        "currency": "EUR",
        "from_account": "Checking",
        "to_account": None,
        "category": None,
        "tags": None,
        "day_of_month": 1,
        "first_month": shift_period(THIS, -1),
        "last_month": None,
        "notes": "Paid to Marie",
        "status_in_month": "pending",
        "installments_left": None,
        "amount_left": None,
    }

    def names(**chosen: object) -> list[str]:
        rules = agent.call("list_recurring_rules", **chosen)["rules"]
        return [rule["description"] for rule in rules]

    assert names(kind="installment") == ["Loan"]
    finished = agent.call("list_recurring_rules", status="finished")["rules"]
    assert [(r["description"], r["direction"]) for r in finished] == [("Old", "between accounts")]
    # Neither posted nor skipped last month, and found although it is over.
    assert "Rent" in names(status="pending", month=shift_period(THIS, -1))
    assert "Loan" not in names(status="pending", month=shift_period(THIS, -1))


def test_words_in_use(agent: Agent, storage: InMemoryStorage) -> None:
    _entry(storage, 100, category="Travel", tags="shared")
    _rule(storage, category="Housing")
    words = agent.call("list_categories_and_tags")
    assert words["expense_tag"] == "shared"
    assert words["categories"] == [
        {"word": "Housing", "entries": 0, "last_date": None},
        {"word": "Travel", "entries": 1, "last_date": "2026-03-10"},
    ]


def test_totals(agent: Agent, storage: InMemoryStorage) -> None:
    _entry(storage, 10000, category="Travel", tags="shared")
    _entry(storage, 4000, category="Travel")
    _entry(storage, 700, category="Food")
    _rule(storage, category="Travel", start_period=THIS)
    march = {"date_from": "2026-03-01", "date_to": "2026-03-31"}
    summary = agent.call("summarize_entries", **march, category="travel")
    totals = {"other_money_out": "40.00", "other_money_in": "0.00", "entries": 2}
    assert summary["totals"] == [{"currency": "EUR", "expenses": "100.00"} | totals]
    assert summary["not_posted_yet"] == []

    groups = agent.call("summarize_entries", **march, account="cc", group_by="category")["groups"]
    assert [(g["group"], g["other_money_out"]) for g in groups] == [
        ("Food", "7.00"),
        ("Travel", "40.00"),
    ]
    missing = agent.call("summarize_entries", date_from=f"{THIS}-01", date_to=f"{THIS}-28")
    assert [(m["month"], m["description"]) for m in missing["not_posted_yet"]] == [(THIS, "Rent")]

    assert "Food, Travel" in agent.refused("summarize_entries", category="Trips")
    assert "in use are: shared" in agent.refused("summarize_entries", tag="other")


def test_finding_entries(agent: Agent, storage: InMemoryStorage) -> None:
    noted = _entry(storage, 100, tags="home")
    ledger.add_txn_note(noted.id, "Ask the plumber", storage)
    lent = _entry(storage, 5000, "2026-01-10", comment="Lent to Leo", needs_resolution=True)
    for _ in range(50):
        _entry(storage, 1, "2025-01-01")

    def ids(**chosen: object) -> list[int]:
        return [entry["id"] for entry in agent.call("find_entries", **chosen)["entries"]]

    assert ids(text="PLUMBER") == ids(tag="home") == [noted.id]
    assert ids(date_from="2026-01-01") == [noted.id, lent.id]
    assert ids(date_from="2026-01-01", to_resolve=False) == [noted.id]
    waiting = agent.call("find_entries", to_resolve=True)
    assert [(e["id"], e["waiting_since"]) for e in waiting["entries"]] == [(lent.id, "2026-01-10")]
    everything = agent.call("find_entries", page=2)
    assert (everything["total"], everything["total_pages"]) == (52, 2)
    assert len(everything["entries"]) == 2
    assert ids(account="Savings") == []


def test_one_entry_in_full(agent: Agent, storage: InMemoryStorage) -> None:
    lent = _entry(storage, 5000, needs_resolution=True, category="Loans")
    for text in ("First", "Second"):
        ledger.add_txn_note(lent.id, text, storage)
    back = _entry(storage, 5000, from_account=None, to_account=CC, comment="Leo paid")
    ledger.resolve_txn(lent.id, storage, back.id, None)
    entry = agent.call("get_entry", entry_id=lent.id)
    assert [note["text"] for note in entry["notes"]] == ["Second", "First"]
    assert all(note["written_at"] for note in entry["notes"])
    assert entry["resolved_by"]["description"] == "Leo paid"
    assert entry["waiting_since"] is None
    assert entry["created_by_agent"] is None

    event = recurring.post_rule(_rule(storage), THIS, storage)
    assert agent.call("get_entry", entry_id=event.txn_id)["recurring_rule"] == "Rent"
    assert "not found" in agent.refused("get_entry", entry_id=999)


def test_split(agent: Agent, storage: InMemoryStorage) -> None:
    _person(storage, "Ana", 200000)
    _person(storage, "Bruno", 300000)
    _entry(storage, 10000, f"{THIS}-01", tags="shared")
    _rule(storage, tags="shared", start_period=THIS)
    _rule(storage, "Gym", start_period=THIS)
    split = agent.call("get_split")
    assert (split["month"], split["expenses"]) == (THIS, "100.00")
    assert split["people"] == [
        {
            "name": "Ana",
            "net_income": "2000.00",
            "income_is_estimate": True,
            "contribution": "40.00",
            "personal_money": "1960.00",
        },
        {
            "name": "Bruno",
            "net_income": "3000.00",
            "income_is_estimate": True,
            "contribution": "60.00",
            "personal_money": "2940.00",
        },
    ]
    assert [missing["description"] for missing in split["not_posted_yet"]] == ["Rent"]
    assert agent.call("get_split", month="2025-01")["expenses"] == "0.00"

    household.set_fixed_expense_tag(FixedExpenseTagInput(tag=None), storage)
    split = agent.call("get_split")
    assert (split["expense_tag"], split["expenses"], split["not_posted_yet"]) == (None, "0.00", [])


def test_balances(agent: Agent, storage: InMemoryStorage) -> None:
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    _entry(storage, 1050)
    _entry(storage, 100, tomorrow)
    storage.valuations.save(AccountValuation(account_id=SAVINGS, period="2026-01", balance_cents=5))
    checking, savings = agent.call("get_balance")["accounts"]
    assert checking == {
        "account": "Checking",
        "code": "CC",
        "type": "checking",
        "currency": "EUR",
        "balance": "989.50",
        "with_later_entries": "988.50",
        "valued_in": None,
    }
    assert (savings["balance"], savings["valued_in"]) == ("0.05", "2026-01")
    assert agent.call("get_balance", account=" checking ")["accounts"] == [checking]
    assert "Checking (CC), Savings (SAV)" in agent.refused("get_balance", account="Other")


def test_recording_an_entry(agent: Agent, storage: InMemoryStorage) -> None:
    _entry(storage, 1, category="Food", tags="shared")
    typed = {"date": "2026-03-10", "amount": "1234.56", "from_account": "Checking"}
    created = agent.call(
        "create_entry", **typed, category="food", tags=["Shared", "party"], description="Cake"
    )
    entry = created["entry"]
    assert (entry["amount"], entry["category"]) == ("1234.56", "Food")
    assert (entry["tags"], entry["is_expense"]) == (["shared", "party"], True)
    assert created["remarks"] == ["The tag 'party' is new."]
    stored = ledger.require_txn(entry["id"], storage)
    assert (stored.amount_cents, stored.from_account, stored.comment) == (123456, CC, "Cake")

    # It is the agent that created it, also in the history.
    client_id = agent.info.agent.client_id
    assert history.list_history(storage).entries[0].change.made_by == client_id
    assert agent.call("get_entry", entry_id=entry["id"])["created_by_agent"] == "Claude"

    # The answer was lost, and the agent tries again.
    refusal = agent.refused("create_entry", **typed)
    assert f"{entry['id']} (Cake)" in refusal
    assert len(storage.txns.all()) == 2
    assert agent.call("create_entry", **typed, another_one=True)["entry"]["id"] != entry["id"]


def test_remarks_on_an_entry(agent: Agent) -> None:
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    created = agent.call(
        "create_entry", date=tomorrow, amount="5", to_account="SAV", category="Gifts"
    )
    assert "The category 'Gifts' is new." in created["remarks"]
    assert "dated after today" in created["remarks"][1]


def test_entries_that_are_refused(agent: Agent, storage: InMemoryStorage) -> None:
    accounts.update_account(SAVINGS, AccountUpdate(name="Old"), storage)
    accounts.deactivate_account(SAVINGS, storage)
    fine = {"date": "2026-03-10", "amount": "5", "from_account": "CC"}
    assert "at least one" in agent.refused("create_entry", date="2026-03-10", amount="5")
    assert "positive" in agent.refused("create_entry", **fine | {"amount": "0"})
    for amount in ("1.234", "-5", "5 EUR", "1,234.56"):
        assert "amount" in agent.refused("create_entry", **fine | {"amount": amount})
    assert "The accounts are: Checking" in agent.refused("create_entry", **fine, to_account="Old")
    assert "date" in agent.refused("create_entry", **fine | {"date": "2026-02-30"})
    assert storage.txns.all() == []


def test_creating_installments(agent: Agent, storage: InMemoryStorage) -> None:
    _entry(storage, 1, category="Refund", tags="shared")
    first = shift_period(THIS, 2)
    typed = {
        "kind": "installment",
        "description": "Put back",
        "amount": "20",
        "to_account": "savings",
        "first_month": first,
        "installments": 20,
    }
    created = agent.call(
        "create_recurring_rule", **typed, category="refund", tags=["Shared", "toys"], notes="Toys"
    )
    rule = created["rule"]
    assert (rule["direction"], rule["to_account"], rule["amount"]) == (
        "comes in",
        "Savings",
        "20.00",
    )
    assert (rule["first_month"], rule["last_month"]) == (first, shift_period(first, 19))
    assert (rule["installments_left"], rule["amount_left"]) == (20, "400.00")
    assert (rule["category"], rule["tags"], rule["notes"]) == ("Refund", "shared, toys", "Toys")
    assert rule["status_in_month"] == "not due"
    assert "No entry was created" in created["remarks"][0]
    assert created["remarks"][1:] == ["The tag 'toys' is new."]
    assert len(storage.txns.all()) == 1
    client_id = agent.info.agent.client_id
    assert history.list_history(storage).entries[0].change.made_by == client_id

    # The answer was lost, and the agent tries again.
    assert f"{rule['id']} (Put back)" in agent.refused("create_recurring_rule", **typed)
    another = agent.call("create_recurring_rule", **typed, another_one=True)
    assert another["rule"]["id"] != rule["id"]


def test_creating_a_fixed_rule(agent: Agent, storage: InMemoryStorage) -> None:
    last = shift_period(THIS, 1)
    typed = {"kind": "fixed", "description": "Gym", "amount": "30.50", "from_account": "CC"}
    rule = agent.call(
        "create_recurring_rule", **typed, first_month=THIS, last_month=last, day_of_month=9
    )["rule"]
    assert (rule["last_month"], rule["installments_left"]) == (last, None)
    assert (rule["day_of_month"], rule["status_in_month"]) == (9, "pending")
    chosen = [{"rule_id": rule["id"]}]
    posted = agent.call("post_recurring_rules", month=THIS, rules=chosen)["entries"]
    assert [(e["date"], e["amount"]) for e in posted] == [(f"{THIS}-09", "30.50")]


def test_rules_that_are_refused(agent: Agent, storage: InMemoryStorage) -> None:
    fixed = {
        "kind": "fixed",
        "description": "Gym",
        "amount": "30",
        "from_account": "CC",
        "first_month": THIS,
    }
    several = fixed | {"kind": "installment"}
    for wrong, message in (
        (fixed | {"from_account": None}, "at least one account"),
        (fixed | {"first_month": shift_period(THIS, -1)}, "cannot be before"),
        (fixed | {"last_month": shift_period(THIS, -1)}, "end_period"),
        (fixed | {"installments": 3}, "no installments"),
        (fixed | {"amount": "0"}, "positive"),
        (fixed | {"description": "  "}, "required"),
        (fixed | {"from_account": "Other"}, "The accounts are"),
        (fixed | {"day_of_month": 31}, "day_of_month"),
        (several, "how many"),
        (several | {"installments": 0}, "installments"),
        (several | {"installments": 3, "last_month": THIS}, "comes from their number"),
    ):
        assert message in agent.refused("create_recurring_rule", **wrong)
    assert storage.recurring_rules.all() == []
    assert storage.txns.all() == []


def test_posting_rules(agent: Agent, storage: InMemoryStorage) -> None:
    rent, water = _rule(storage), _rule(storage, "Water", amount_cents=3000, day_of_month=9)
    month = shift_period(THIS, 1)
    chosen = [{"rule_id": rent}, {"rule_id": water, "amount": "31.50"}]
    posted = agent.call("post_recurring_rules", month=month, rules=chosen)
    assert [(e["date"], e["amount"]) for e in posted["entries"]] == [
        (f"{month}-01", "800.00"),
        (f"{month}-09", "31.50"),
    ]
    agent_entries = history.created_by_agents("txns", storage)
    assert set(agent_entries) == {entry["id"] for entry in posted["entries"]}

    # One of them was posted already, so none is.
    recurring.post_rule(water, THIS, storage)
    before = len(storage.txns.all())
    refusal = agent.refused("post_recurring_rules", month=THIS, rules=chosen)
    assert f"Rule {water} is not pending" in refusal
    later = shift_period(THIS, 2)
    only_rent = [{"rule_id": rent}]
    assert "up to next month" in agent.refused("post_recurring_rules", month=later, rules=only_rent)
    assert "only once" in agent.refused("post_recurring_rules", month=THIS, rules=only_rent * 2)
    zero = [{"rule_id": rent, "amount": "0"}]
    assert "positive" in agent.refused("post_recurring_rules", month=THIS, rules=zero)
    assert agent.refused("post_recurring_rules", month=THIS, rules=[])
    assert len(storage.txns.all()) == before


def test_trades_in_euros(agent: Agent, storage: InMemoryStorage) -> None:
    buy = {"kind": "buy", "ticker": "fdj", "date": "2026-01-05", "quantity": 10, "price": "20"}
    bought = agent.call("record_eur_trade", **buy, order_costs="1")
    assert "The ticker FDJ is new." in bought["remarks"]
    assert "did not change" in bought["remarks"][0]
    sale = {"kind": "sell", "ticker": "FDJ", "date": "2026-02-05", "quantity": 4, "price": "30"}
    sold = agent.call("record_eur_trade", **sale, order_costs="1,00")
    assert sold["realized_gain"] == "38.60"
    assert len(sold["remarks"]) == 1
    assert [t.qty for t in stocks.list_all_trades(storage)] == [4, 10]
    assert storage.txns.all() == []

    assert "already one with this date" in agent.refused("record_eur_trade", **sale)
    agent.call("record_eur_trade", **sale, another_one=True)
    assert "only 2 available" in agent.refused("record_eur_trade", **sale, another_one=True)
    assert "no shares of OR" in agent.refused("record_eur_trade", **sale | {"ticker": "OR"})
    assert len(storage.instruments.all()) == 1


def test_events_in_dollars(agent: Agent, storage: InMemoryStorage) -> None:
    vesting = {"kind": "vesting", "ticker": "ACME", "date": "2026-01-05", "quantity": 10}
    vesting |= {"gross_usd": "1000", "net_usd": "600.50"}
    assert "eur_per_usd" in agent.refused("record_usd_event", **vesting)
    assert "more than zero" in agent.refused("record_usd_event", **vesting, eur_per_usd="0.0")
    assert storage.instruments.all() == []
    event = agent.call("record_usd_event", **vesting, eur_per_usd="0,9")
    assert (event["net_in_eur"], event["eur_per_usd"]) == ("540.45", "0.9")
    assert len(event["remarks"]) == 2
    repeated = agent.refused("record_usd_event", **vesting, eur_per_usd="0.9")
    assert "already one with this date" in repeated
    agent.call("record_usd_event", **vesting, eur_per_usd="0.9", another_one=True)
    assert len(storage.usd_events.all()) == 2

    euro = {"kind": "buy", "date": "2026-01-05", "quantity": 1, "price": "1"}
    assert "is a stock in USD" in agent.refused("record_eur_trade", ticker="ACME", **euro)


def test_updating_an_entry(agent: Agent, storage: InMemoryStorage) -> None:
    txn = _entry(storage, 100, category="Food", tags="shared", comment="Cake")
    untouched = txn.model_copy()
    answer = agent.call("update_entry", entry_id=txn.id, amount="12.50", category="food")
    assert (answer["before"]["amount"], answer["entry"]["amount"]) == ("1.00", "12.50")
    assert answer["remarks"] == []
    stored = ledger.require_txn(txn.id, storage)
    assert stored == untouched.model_copy(update={"amount_cents": 1250})

    answer = agent.call(
        "update_entry",
        entry_id=txn.id,
        date="2026-04-01",
        to_account="Savings",
        description="Party",
        tags=["Shared", "fun"],
        to_resolve=True,
        clear=["from_account", "category"],
    )
    entry = answer["entry"]
    assert (entry["from_account"], entry["to_account"]) == (None, "Savings")
    assert (entry["date"], entry["description"]) == ("2026-04-01", "Party")
    assert (entry["category"], entry["tags"]) == (None, ["shared", "fun"])
    assert entry["waiting_since"] == "2026-04-01"
    assert answer["remarks"] == ["The tag 'fun' is new."]
    assert agent.call("update_entry", entry_id=txn.id, tags=[])["entry"]["tags"] == []

    # The history has who did it, and can undo it.
    change = history.list_history(storage).entries[0]
    assert (change.change.agent_name, change.undoable) == ("Claude", True)


def test_updates_of_entries_that_are_refused(agent: Agent, storage: InMemoryStorage) -> None:
    txn = _entry(storage, 100)
    one = {"entry_id": txn.id}
    assert "Nothing to change" in agent.refused("update_entry", **one)
    assert "not both" in agent.refused("update_entry", **one, category="A", clear=["category"])
    assert "at least one" in agent.refused("update_entry", **one, clear=["from_account"])
    assert "The accounts are" in agent.refused("update_entry", **one, to_account="Other")
    assert "positive" in agent.refused("update_entry", **one, amount="0")
    assert agent.refused("update_entry", **one, clear=["amount"])
    assert "not found" in agent.refused("update_entry", entry_id=99, amount="5")
    assert storage.txns.all() == [txn]


def test_updating_an_entry_of_a_rule(agent: Agent, storage: InMemoryStorage) -> None:
    rent = _rule(storage)
    event = recurring.post_rule(rent, THIS, storage)
    answer = agent.call("update_entry", entry_id=event.txn_id, amount="810")
    assert "which stays the same" in answer["remarks"][0]
    assert recurring.require_rule(rent, storage).amount_cents == 80000


def test_updating_a_rule(agent: Agent, storage: InMemoryStorage) -> None:
    rent = _rule(storage, category="Housing", notes="Old")
    event = recurring.post_rule(rent, THIS, storage)
    answer = agent.call(
        "update_recurring_rule",
        rule_id=rent,
        amount="850",
        day_of_month=5,
        notes="Raised in January",
        tags=["shared"],
        clear=["category"],
    )
    assert (answer["before"]["amount"], answer["before"]["notes"]) == ("800.00", "Old")
    rule = answer["rule"]
    assert (rule["amount"], rule["day_of_month"], rule["category"]) == ("850.00", 5, None)
    assert (rule["notes"], rule["tags"]) == ("Raised in January", "shared")
    assert (rule["description"], rule["status_in_month"]) == ("Rent", "posted")
    assert event.txn_id
    assert ledger.require_txn(event.txn_id, storage).amount_cents == 80000

    one = {"rule_id": rent}
    assert "Nothing to change" in agent.refused("update_recurring_rule", **one)
    assert "at least one" in agent.refused("update_recurring_rule", **one, clear=["from_account"])
    assert agent.refused("update_recurring_rule", **one, day_of_month=31)
    assert "not found" in agent.refused("update_recurring_rule", rule_id=99, amount="5")
    assert recurring.require_rule(rent, storage).amount_cents == 85000

    # In the web client, the accounts change one at a time.
    recurring.update_rule(rent, RecurringRuleUpdate(from_account=None), storage)
    assert agent.call("list_recurring_rules")["rules"][0]["from_account"] is None
    fixed = agent.call("update_recurring_rule", rule_id=rent, to_account="SAV")
    assert fixed["rule"]["to_account"] == "Savings"


def test_adding_a_note(agent: Agent, storage: InMemoryStorage) -> None:
    txn = _entry(storage, 100)
    added = agent.call("add_note", entry_id=txn.id, text="Ask the plumber")
    assert (added["entry_id"], added["text"]) == (txn.id, "Ask the plumber")
    agent.call("add_note", entry_id=txn.id, text="Done")
    notes = agent.call("get_entry", entry_id=txn.id)["notes"]
    assert [note["text"] for note in notes] == ["Done", "Ask the plumber"]
    assert "already has this note" in agent.refused("add_note", entry_id=txn.id, text=" Done ")
    assert "required" in agent.refused("add_note", entry_id=txn.id, text="  ")
    assert "not found" in agent.refused("add_note", entry_id=99, text="Hello")


def test_uploading_a_payslip(
    agent: Agent, storage: InMemoryStorage, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    person = people.create_person(
        PersonCreate(
            name="Alice",
            gross_cents=1,
            net_before_taxes_cents=1,
            net_taxable_cents=1,
            net_taxable_avg_cents=1,
            withholding_rate=0.5,
        ),
        storage,
    )
    amounts = PayslipAmounts(
        gross_cents=9, net_before_taxes_cents=7, net_taxable_cents=8, withholding_rate=0.2
    )
    reading = PayslipReading(amounts=amounts, period="2026-12", text="Madame Alice SILVA")
    received: list[bytes] = []

    def read_pdf(pdf: bytes) -> PayslipReading:
        received.append(pdf)
        return reading

    monkeypatch.setattr(payslips, "read_pdf", read_pdf)
    file = tmp_path / "december.pdf"
    file.write_bytes(b"%PDF-")
    december = {"file": str(file)}

    answer = agent.call("upload_payslip", **december)

    assert answer == {"person": "Alice", "month": "2026-12"}  # and no amounts
    assert received == [b"%PDF-"]
    saved = storage.people.get(person.id)
    assert saved and (saved.gross_cents, saved.withholding_rate) == (9, 0.2)
    assert history.list_history(storage).entries[0].change.agent_name == "Claude"

    # An agent does not see the amounts it would replace.
    refused = agent.refused("upload_payslip", **december)
    assert "There is already a payslip of Alice for 2026-12" in refused
    assert agent.call("upload_payslip", **december, month="2026-11")["month"] == "2026-11"

    reading = PayslipReading(problem=PayslipProblem(reason="missing", fields=["gross_cents"]))
    refused = agent.refused("upload_payslip", **december)
    assert "Not found in the payslip: gross salary. Nothing was changed" in refused
    reading = PayslipReading(amounts=amounts, period="2026-10")
    assert "whose it is: ask the user" in agent.refused("upload_payslip", **december)
    assert agent.call("upload_payslip", **december, person="alice")["person"] == "Alice"
    reading = PayslipReading(amounts=amounts, text="Madame Alice SILVA")
    assert "month clearly: ask the user" in agent.refused("upload_payslip", **december)

    received.clear()
    assert "The people are: Alice" in agent.refused("upload_payslip", person="Bob", file=str(file))
    for path in ("december.pdf", str(tmp_path / "notes.txt"), str(tmp_path / "other.pdf")):
        agent.refused("upload_payslip", person="Alice", file=path)
    assert received == []


def test_expenses_are_the_same_everywhere(agent: Agent, storage: InMemoryStorage) -> None:
    _person(storage, "Ana", 200000)
    _entry(storage, 1234, f"{THIS}-01", tags="shared", to_account=SAVINGS)
    _entry(storage, 4321, f"{THIS}-02", tags="home, shared")
    start, end = division.month_range()
    page = division.compute_split(storage, start, end).total_fixed_cents
    month = {"date_from": start.isoformat(), "date_to": end.isoformat()}
    assert page == 5555
    assert agent.call("get_split")["expenses"] == "55.55"
    assert agent.call("summarize_entries", **month)["totals"][0]["expenses"] == "55.55"


@pytest.mark.parametrize("method", ["GET", "POST"])
def test_the_api_fails(method: str) -> None:
    def fail(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ReadTimeout("too slow", request=request)

    http = httpx2.AsyncClient(transport=httpx2.MockTransport(fail), base_url="http://api")
    api = ApiClient(
        http, AgentInfo(id=1, client_id="a", name="A", created_at="2026-01-01", last_used_at=None)
    )
    data = TxnCreate(date="2026-01-01", from_account=1, amount_cents=1)
    call = api.get(Txn, "/x") if method == "GET" else api.post(Txn, "/x", data)
    with pytest.raises(Exception, match="could not answer") as error:
        asyncio.run(call)
    assert ("before trying again" in str(error.value)) == (method == "POST")
