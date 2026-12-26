from collections.abc import Callable
from typing import Any

import pytest

from patrimonio_core import storage as storage_module
from patrimonio_core.errors import DomainError, NotFoundError
from patrimonio_core.memory import InMemoryStorage
from patrimonio_core.models import HistoryEntry, Maker
from patrimonio_core.recording import NOT_RECORDED, RECORDED, RecordingStorage, recording
from patrimonio_core.schemas import (
    AccountCreate,
    AgentCreate,
    InstrumentCreate,
    RecurringRuleCreate,
    TradeCreate,
    TxnCreate,
    TxnUpdate,
)
from patrimonio_core.services import accounts, agents, history, ledger, recurring, stocks
from patrimonio_core.storage import Storage

pytestmark = pytest.mark.unit

WEB = Maker(made_by="web")


class Household:
    """An in-memory storage whose changes are recorded, like the interfaces do."""

    def __init__(self) -> None:
        self.storage = InMemoryStorage()

    def do[T](self, operation: Callable[[RecordingStorage], T], maker: Maker = WEB) -> T:
        with recording(self.storage, maker) as storage:
            return operation(storage)

    def undo(self, change_id: int) -> None:
        self.do(lambda s: history.undo(change_id, s))

    def entries(self) -> list[HistoryEntry]:
        return history.list_history(self.storage).entries

    def last(self) -> int:
        return self.entries()[0].change.id

    def blocked_by(self, change_id: int) -> int:
        """The later change that is in the way of undoing this one."""
        with pytest.raises(DomainError, match="cannot be undone: change"):
            self.undo(change_id)
        blocker = history.find_blocker(change_id, self.storage)
        assert blocker is not None
        assert blocker.reason == "later_change"
        assert blocker.change is not None
        return blocker.change.change.id

    def reason(self, change_id: int) -> str:
        with pytest.raises(DomainError):
            self.undo(change_id)
        blocker = history.find_blocker(change_id, self.storage)
        assert blocker is not None
        return blocker.reason

    def account(self, code: str = "A") -> int:
        data = AccountCreate(code=code, name=code, tier="immediate", opening_date="2024-01-01")
        return self.do(lambda s: accounts.create_account(data, s)).id

    def txn(self, account_id: int, amount: int = 5_000, comment: str = "Lunch") -> int:
        data = TxnCreate(
            date="2026-01-05", from_account=account_id, amount_cents=amount, comment=comment
        )
        return self.do(lambda s: ledger.create_txn(data, s)).id

    def amount(self, txn_id: int, amount: int) -> None:
        self.do(lambda s: ledger.update_txn(txn_id, TxnUpdate(amount_cents=amount), s))

    def rule(self, account_id: int, description: str = "Rent") -> int:
        data = RecurringRuleCreate(
            kind="fixed", description=description, amount_cents=100, from_account=account_id
        )
        return self.do(lambda s: recurring.create_rule(data, s)).id

    def stock(self, ticker: str = "FDJ") -> int:
        data = InstrumentCreate(ticker=ticker)
        return self.do(lambda s: stocks.create_instrument(data, s)).id

    def trade(self, instrument_id: int, kind: str, qty: int, date: str = "2026-01-05") -> int:
        data = TradeCreate.model_validate(
            {
                "instrument_id": instrument_id,
                "kind": kind,
                "date": date,
                "qty": qty,
                "price_cents": 10,
            }
        )
        return self.do(lambda s: stocks.record_trade(data, s)).id


@pytest.fixture(name="home")
def home_fixture() -> Household:
    return Household()


def _data(storage: InMemoryStorage) -> dict[str, list[Any]]:
    """Everything but the history."""
    return {name: sorted(map(repr, getattr(storage, name).all())) for name in RECORDED}


def test_every_repository_is_recorded_or_left_out_on_purpose() -> None:
    repositories = {
        name for name, value in vars(storage_module.Storage).items() if isinstance(value, property)
    }
    assert repositories == set(RECORDED) | set(NOT_RECORDED)
    assert set(RECORDED).isdisjoint(NOT_RECORDED)


def test_a_correction_keeps_both_values(home: Household) -> None:
    txn = home.txn(home.account())
    home.amount(txn, 5_500)
    entry = home.entries()[0]
    assert (entry.change.made_by, entry.kind, entry.undoable) == ("web", "change", True)
    (row,) = entry.rows
    assert row.before is not None
    assert row.after is not None
    assert (row.entity, row.key) == ("txns", str(txn))
    assert (row.before["amount_cents"], row.after["amount_cents"]) == (5_000, 5_500)
    assert entry.names == {"accounts/1": "A"}


def test_what_changes_nothing_is_not_recorded(home: Household) -> None:
    txn = home.txn(home.account())
    before = len(home.entries())
    home.amount(txn, 5_000)  # the same as before
    home.do(lambda s: ledger.recent_txns(s))
    home.do(lambda s: s.txns.delete(999))
    assert len(home.entries()) == before


def test_a_refused_operation_leaves_no_record(home: Household) -> None:
    account = home.account()

    def fail(storage: Storage) -> None:
        accounts.deactivate_account(account, storage)
        raise DomainError("no")

    with pytest.raises(DomainError):
        home.do(fail)
    assert len(home.entries()) == 1


def test_several_rules_posted_together_are_undone_together(home: Household) -> None:
    account = home.account()
    for number in range(8):
        home.rule(account, f"R{number}")
    before = _data(home.storage)
    home.do(lambda s: recurring.post_all_pending("2026-03", s))
    posted = _data(home.storage)
    entry = home.entries()[0]
    assert sum(row.entity == "txns" for row in entry.rows) == 8
    assert entry.names["recurring_rules/1"] == "R0"

    home.undo(entry.change.id)
    assert _data(home.storage) == before
    assert len(recurring.pending_for_period("2026-03", home.storage)) == 8

    home.undo(home.last())  # the undoing
    assert _data(home.storage) == posted


def test_a_deleted_entry_comes_back_with_everything(home: Household) -> None:
    account = home.account()
    rule = home.rule(account)
    home.do(lambda s: recurring.post_rule(rule, "2026-03", s))
    (posted,) = home.storage.txns.all()
    other = home.txn(account)
    home.do(lambda s: ledger.resolve_txn(other, s, resolved_txn_id=posted.id))
    for text in ("one", "two"):
        home.do(lambda s, text=text: ledger.add_txn_note(posted.id, text, s))
    before = _data(home.storage)

    home.do(lambda s: ledger.delete_txn(posted.id, s))
    home.undo(home.last())
    assert _data(home.storage) == before

    home.do(lambda s: recurring.delete_rule(rule, s, delete_txns=True))
    entry = home.entries()[0]
    home.undo(entry.change.id)
    assert _data(home.storage) == before


def test_undoing_and_redoing_as_often_as_wanted(home: Household) -> None:
    txn = home.txn(home.account())
    home.amount(txn, 5_500)
    correction = home.last()

    def state() -> tuple[int, str, bool, bool]:
        stored = home.storage.txns.get(txn)
        assert stored is not None
        newest = home.entries()[0]
        undoable = {e.change.id: e.undoable for e in home.entries()}
        return stored.amount_cents, newest.kind, newest.undoable, undoable[correction]

    assert state() == (5_500, "change", True, True)
    home.undo(correction)
    assert state() == (5_000, "undo", True, False)
    assert home.reason(correction) == "undone"
    home.undo(home.last())
    assert state() == (5_500, "redo", True, True)
    home.undo(home.last())  # the same as undoing the correction again
    assert state() == (5_000, "undo", True, False)
    home.undo(home.last())
    assert state() == (5_500, "redo", True, True)
    home.undo(correction)
    assert state() == (5_000, "undo", True, False)


def test_corrected_twice(home: Household) -> None:
    txn = home.txn(home.account())
    home.amount(txn, 5_500)
    first = home.last()
    home.amount(txn, 6_000)
    second = home.last()
    assert home.blocked_by(first) == second
    home.undo(second)
    home.undo(first)
    assert home.storage.txns.get(txn) is not None


def test_an_account_in_use(home: Household) -> None:
    account = home.account()
    added = home.last()
    home.txn(account)
    recorded = home.last()
    assert home.blocked_by(added) == recorded
    home.undo(recorded)
    home.undo(added)
    assert home.storage.accounts.all() == []


def test_something_it_referred_to_was_deleted_since(home: Household) -> None:
    txn = home.txn(home.account())
    note = home.do(lambda s: ledger.add_txn_note(txn, "hello", s))
    home.do(lambda s: ledger.delete_txn_note(note.id, s))
    note_deleted = home.last()
    home.do(lambda s: ledger.delete_txn(txn, s))
    assert home.blocked_by(note_deleted) == home.last()


def test_a_code_taken_since(home: Household) -> None:
    home.account("A")
    home.undo(home.last())
    undoing = home.last()
    home.account("A")
    assert home.blocked_by(undoing) == home.last()


def test_a_month_posted_again_since(home: Household) -> None:
    rule = home.rule(home.account())
    home.do(lambda s: recurring.post_rule(rule, "2026-03", s))
    home.undo(home.last())
    undoing = home.last()
    home.do(lambda s: recurring.post_rule(rule, "2026-03", s))
    assert home.blocked_by(undoing) == home.last()


def test_shares_sold_since(home: Household) -> None:
    fdj = home.stock()
    home.trade(fdj, "buy", 10)
    bought = home.last()
    home.trade(home.stock("OTHER"), "buy", 1)
    home.trade(fdj, "sell", 4)
    sold = home.last()
    assert home.blocked_by(bought) == sold
    home.undo(sold)
    home.undo(bought)


def test_a_sale_does_not_come_back_without_its_shares(home: Household) -> None:
    fdj = home.stock()
    bought = home.trade(fdj, "buy", 10)
    sold = home.trade(fdj, "sell", 10)
    home.do(lambda s: stocks.delete_trade(sold, s))
    sale_deleted = home.last()
    home.do(lambda s: stocks.delete_trade(bought, s))
    assert home.reason(sale_deleted) == "shares"
    home.undo(home.last())
    home.undo(sale_deleted)
    assert len(home.storage.trades.all()) == 2


def test_changed_by_something_that_is_not_recorded(home: Household) -> None:
    txn = home.txn(home.account())
    added = home.last()
    stored = home.storage.txns.get(txn)
    assert stored is not None
    home.storage.txns.save(stored.model_copy(update={"amount_cents": 1}))
    assert home.reason(added) == "outside"


def test_agents_are_listed_without_their_token_and_cannot_be_undone(home: Household) -> None:
    new = home.do(lambda s: agents.create_agent(AgentCreate(name="Claude"), s))
    home.do(lambda s: agents.recognize_agent(new.token, s))  # not a change
    home.do(lambda s: agents.revoke_agent(new.agent.id, s))
    revoked, added = home.entries()
    assert not revoked.undoable
    assert not added.undoable
    assert home.reason(revoked.change.id) == home.reason(added.change.id) == "agent"
    (row,) = revoked.rows
    assert row.before is not None
    assert row.before["name"] == "Claude"
    assert "hash" not in str(home.storage.changed_rows.all())


def test_who_made_each_change(home: Household) -> None:
    home.account()
    claude = Maker(made_by="claude-1", agent_name="Claude")
    data = AccountCreate(code="B", name="B", tier="immediate", opening_date="2024-01-01")
    home.do(lambda s: accounts.create_account(data, s), claude)
    page = history.list_history(home.storage, made_by="claude-1")
    assert page.total == 1
    assert page.entries[0].change.agent_name == "Claude"
    assert page.makers == [claude, WEB]
    assert [e.change.made_by for e in home.entries()] == ["claude-1", "web"]
    page = history.list_history(home.storage, offset=1, limit=1)
    assert (page.total, [e.change.made_by for e in page.entries]) == (2, ["web"])


def test_names_of_what_was_deleted(home: Household) -> None:
    rule = home.rule(home.account())
    home.do(lambda s: recurring.skip_rule(rule, "2026-03", s))
    skipped = home.last()
    home.do(lambda s: recurring.delete_rule(rule, s))
    assert history.get_entry(skipped, home.storage).names == {"recurring_rules/1": "Rent"}


def test_an_unknown_change(home: Household) -> None:
    with pytest.raises(NotFoundError):
        home.undo(9)


def test_who_created_an_entry() -> None:
    house = Household()
    agent = house.do(lambda s: agents.create_agent(AgentCreate(name="Claude"), s)).agent
    claude = Maker(made_by=agent.client_id, agent_name=agent.name)
    account = house.do(
        lambda s: accounts.create_account(
            AccountCreate(code="A", name="A", tier="immediate", opening_date="2024-01-01"), s
        )
    )
    data = TxnCreate(date="2026-01-01", from_account=account.id, amount_cents=1)
    house.do(lambda s: ledger.create_txn(data, s))
    txn = house.do(lambda s: ledger.create_txn(data, s), claude)
    house.do(lambda s: agents.revoke_agent(agent.id, s))
    house.do(lambda s: ledger.update_txn(txn.id, TxnUpdate(amount_cents=2), s))
    assert history.created_by_agents("txns", house.storage) == {txn.id: claude}

    house.do(lambda s: ledger.delete_txn(txn.id, s))
    house.undo(house.last())
    assert history.created_by_agents("txns", house.storage) == {txn.id: claude}
