"""A storage that keeps everything in memory: for tests, scripts and library use."""

from collections import Counter
from collections.abc import Callable, Generator, Iterable
from contextlib import contextmanager

from pydantic import BaseModel

from patrimonio_core.models import (
    Account,
    AccountValuation,
    Agent,
    CategoryGroup,
    Change,
    ChangedRow,
    ExpectedYield,
    Instrument,
    Maker,
    NetworthSnapshot,
    Payslip,
    Person,
    Price,
    RecurringEvent,
    RecurringRule,
    Setting,
    TaxBracket,
    Trade,
    Txn,
    TxnFilter,
    TxnNote,
    UsdEvent,
)
from patrimonio_core.tags import split_tags


class MemoryRepository[T: BaseModel, K]:
    def __init__(self, key: Callable[[T], K]) -> None:
        self._key = key
        self._last_id = 0
        self._rows: dict[K, T] = {}

    def get(self, key: K, /) -> T | None:
        row = self._rows.get(key)
        return row.model_copy() if row is not None else None

    def all(self) -> list[T]:
        return [row.model_copy() for row in self._rows.values()]

    def save(self, entity: T, /) -> T:
        row = entity.model_copy()
        row_id = getattr(row, "id", None)
        if row_id is not None:
            if row_id == 0:
                row = row.model_copy(update={"id": self._last_id + 1})
            self._last_id = max(self._last_id, getattr(row, "id"))  # noqa: B009
        self._rows[self._key(row)] = row
        return row.model_copy()

    def delete(self, key: K, /) -> None:
        self._rows.pop(key, None)

    def snapshot(self) -> tuple[int, dict[K, T]]:
        return self._last_id, dict(self._rows)

    def restore(self, snapshot: tuple[int, dict[K, T]]) -> None:
        self._last_id, self._rows = snapshot


def _oldest_first(txns: Iterable[Txn]) -> list[Txn]:
    return sorted(txns, key=lambda t: (t.date, t.id))


def _newest_first(txns: Iterable[Txn]) -> list[Txn]:
    return sorted(txns, key=lambda t: (t.date, t.id), reverse=True)


def _within(txn: Txn, start: str | None, end: str | None) -> bool:
    return (start is None or txn.date >= start) and (end is None or txn.date <= end)


def _contains(needle: str, *texts: str | None) -> bool:
    return any(needle.lower() in (text or "").lower() for text in texts)


def _is_pending(txn: Txn) -> bool:
    return txn.needs_resolution and txn.resolved_txn_id is None and not txn.resolution_note


class MemoryTxnRepository(MemoryRepository[Txn, int]):
    def __init__(self, key: Callable[[Txn], int], notes: MemoryRepository[TxnNote, int]) -> None:
        super().__init__(key)
        self._notes = notes

    def for_account(self, account_id: int) -> list[Txn]:
        return _oldest_first(t for t in self.all() if account_id in (t.from_account, t.to_account))

    def for_rule(self, rule_id: int) -> list[Txn]:
        return [t for t in self.all() if t.recurring_id == rule_id]

    def resolved_by(self, txn_id: int) -> list[Txn]:
        return [t for t in self.all() if t.resolved_txn_id == txn_id]

    def between(self, start: str, end: str) -> list[Txn]:
        return [t for t in self.all() if _within(t, start, end)]

    def net_flow(self, account_id: int, start: str | None = None, end: str | None = None) -> int:
        txns = [t for t in self.all() if _within(t, start, end)]
        inflow = sum(t.amount_cents for t in txns if t.to_account == account_id)
        return inflow - sum(t.amount_cents for t in txns if t.from_account == account_id)

    def tags(self) -> list[str]:
        return sorted({t.tags for t in self.all() if t.tags})

    def first_date(self) -> str | None:
        return min((t.date for t in self.all()), default=None)

    def recent(self, limit: int) -> list[Txn]:
        return _newest_first(self.all())[:limit]

    def search(self, query: str, exclude_id: int, limit: int) -> list[Txn]:
        found = (
            t
            for t in self.all()
            if t.id != exclude_id and _contains(query, t.comment, t.category, t.date)
        )
        return _newest_first(found)[:limit]

    def pending(self) -> list[Txn]:
        return _newest_first(t for t in self.all() if _is_pending(t))

    def categories(self) -> list[str]:
        return sorted({t.category for t in self.all() if t.category})

    def _matching(self, chosen: TxnFilter) -> list[Txn]:
        texts: dict[int, list[str]] = {}
        for note in self._notes.all():
            texts.setdefault(note.txn_id, []).append(note.text)

        def matches(txn: Txn) -> bool:
            words = (txn.comment, txn.category, txn.tags, *texts.get(txn.id, []))
            return (
                _within(txn, chosen.date_from, chosen.date_to)
                and (chosen.text is None or _contains(chosen.text, *words))
                and chosen.category in (None, txn.category)
                and (chosen.tag is None or chosen.tag in split_tags(txn.tags))
                and chosen.account_id in (None, txn.from_account, txn.to_account)
                and (chosen.pending == "include" or (chosen.pending == "only") == _is_pending(txn))
            )

        return _newest_first(t for t in self.all() if matches(t))

    def matching(self, chosen: TxnFilter, offset: int, limit: int) -> list[Txn]:
        return self._matching(chosen)[offset : offset + limit]

    def count_matching(self, chosen: TxnFilter) -> int:
        return len(self._matching(chosen))


class MemoryTxnNoteRepository(MemoryRepository[TxnNote, int]):
    def for_txn(self, txn_id: int) -> list[TxnNote]:
        return [n for n in self.all() if n.txn_id == txn_id]

    def counts(self) -> dict[int, int]:
        return dict(Counter(n.txn_id for n in self.all()))


class MemoryRecurringEventRepository(MemoryRepository[RecurringEvent, int]):
    def for_rule(self, rule_id: int) -> list[RecurringEvent]:
        return [e for e in self.all() if e.rule_id == rule_id]

    def for_period(self, period: str) -> list[RecurringEvent]:
        return [e for e in self.all() if e.period == period]

    def for_txn(self, txn_id: int) -> list[RecurringEvent]:
        return [e for e in self.all() if e.txn_id == txn_id]


class MemoryTradeRepository(MemoryRepository[Trade, int]):
    def for_instrument(self, instrument_id: int) -> list[Trade]:
        trades = [t for t in self.all() if t.instrument_id == instrument_id]
        return sorted(trades, key=lambda t: (t.date, t.id))


class MemoryValuationRepository(MemoryRepository[AccountValuation, tuple[int, str]]):
    def for_account(self, account_id: int) -> list[AccountValuation]:
        rows = [v for v in self.all() if v.account_id == account_id]
        return sorted(rows, key=lambda v: v.period)


class MemoryPriceRepository(MemoryRepository[Price, tuple[int, str]]):
    def latest(self, instrument_id: int) -> Price | None:
        prices = [p for p in self.all() if p.instrument_id == instrument_id]
        return max(prices, key=lambda p: p.as_of, default=None)


class MemoryAgentRepository(MemoryRepository[Agent, int]):
    def for_token_hash(self, token_hash: str) -> Agent | None:
        return next((a for a in self.all() if a.token_hash == token_hash), None)

    def mark_used(self, agent_id: int, at: str) -> None:
        if agent := self.get(agent_id):
            self.save(agent.model_copy(update={"last_used_at": at}))


class MemoryChangeRepository(MemoryRepository[Change, int]):
    def _of(self, made_by: str | None) -> list[Change]:
        return [c for c in self.all() if made_by in (None, c.made_by)]

    def page(self, made_by: str | None, offset: int, limit: int) -> list[Change]:
        found = sorted(self._of(made_by), key=lambda c: c.id, reverse=True)
        return found[offset : offset + limit]

    def count(self, made_by: str | None) -> int:
        return len(self._of(made_by))

    def makers(self) -> list[Maker]:
        names = {c.made_by: c.agent_name for c in self.all()}
        return [Maker(made_by=made_by, agent_name=names[made_by]) for made_by in sorted(names)]


class MemoryChangedRowRepository(MemoryRepository[ChangedRow, int]):
    def __init__(
        self, key: Callable[[ChangedRow], int], changes: MemoryRepository[Change, int]
    ) -> None:
        super().__init__(key)
        self._changes = changes

    def for_change(self, change_id: int) -> list[ChangedRow]:
        return [r for r in self.all() if r.change_id == change_id]

    def last_for(self, entity: str, key: str) -> ChangedRow | None:
        found = (r for r in self.all() if (r.entity, r.key) == (entity, key))
        return max(found, key=lambda r: r.id, default=None)

    def created_by_agents(self, entity: str) -> dict[str, Maker]:
        agents = {c.id: c for c in self._changes.all() if c.agent_name is not None}
        return {
            r.key: Maker(made_by=agent.made_by, agent_name=agent.agent_name)
            for r in self.all()
            if r.entity == entity and r.before is None and (agent := agents.get(r.change_id))
        }


class InMemoryStorage:
    """Both a `Storage` and its own `Connector`."""

    def __init__(self) -> None:
        self.accounts = MemoryRepository[Account, int](lambda e: e.id)
        self.valuations = MemoryValuationRepository(lambda e: (e.account_id, e.period))
        self.txn_notes = MemoryTxnNoteRepository(lambda e: e.id)
        self.txns = MemoryTxnRepository(lambda e: e.id, self.txn_notes)
        self.recurring_rules = MemoryRepository[RecurringRule, int](lambda e: e.id)
        self.recurring_events = MemoryRecurringEventRepository(lambda e: e.id)
        self.instruments = MemoryRepository[Instrument, int](lambda e: e.id)
        self.trades = MemoryTradeRepository(lambda e: e.id)
        self.prices = MemoryPriceRepository(lambda e: (e.instrument_id, e.as_of))
        self.usd_events = MemoryRepository[UsdEvent, int](lambda e: e.id)
        self.people = MemoryRepository[Person, int](lambda e: e.id)
        self.payslips = MemoryRepository[Payslip, tuple[int, str]](
            lambda e: (e.person_id, e.period)
        )
        self.agents = MemoryAgentRepository(lambda e: e.id)
        self.tax_brackets = MemoryRepository[TaxBracket, int](lambda e: e.id)
        self.expected_yields = MemoryRepository[ExpectedYield, int](lambda e: e.account_id)
        self.settings = MemoryRepository[Setting, str](lambda e: e.key)
        self.category_groups = MemoryRepository[CategoryGroup, str](lambda e: e.category)
        self.networth_snapshots = MemoryRepository[NetworthSnapshot, tuple[str, str]](
            lambda e: (e.period, e.tier)
        )
        self.changes = MemoryChangeRepository(lambda e: e.id)
        self.changed_rows = MemoryChangedRowRepository(lambda e: e.id, self.changes)

    @contextmanager
    def transaction(self) -> Generator["InMemoryStorage"]:
        before = {name: repo.snapshot() for name, repo in vars(self).items()}
        try:
            yield self
        except BaseException:
            for name, repo in vars(self).items():
                repo.restore(before[name])
            raise
