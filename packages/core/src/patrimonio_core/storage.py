"""The persistence interface core depends on. Connectors implement it.

Entities returned by a storage are detached copies: changing one has no effect until
it is passed back to `save`.
"""

from contextlib import AbstractContextManager
from typing import Protocol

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


class Repository[T, K](Protocol):
    def get(self, key: K, /) -> T | None: ...

    def all(self) -> list[T]:
        """Every row, in no particular order."""
        ...

    def save(self, entity: T, /) -> T:
        """Insert the entity, or replace the stored one with the same key.
        An `id` of 0 means "new": the returned copy carries the assigned id."""
        ...

    def delete(self, key: K, /) -> None: ...


class TxnRepository(Repository[Txn, int], Protocol):
    def for_account(self, account_id: int) -> list[Txn]:
        """Oldest first."""
        ...

    def for_rule(self, rule_id: int) -> list[Txn]: ...

    def resolved_by(self, txn_id: int) -> list[Txn]:
        """Transactions that name `txn_id` as their matching pair."""
        ...

    def between(self, start: str, end: str) -> list[Txn]:
        """Dated within [start, end]."""
        ...

    def net_flow(self, account_id: int, start: str | None = None, end: str | None = None) -> int:
        """Inflows − outflows in cents, over the dates within [start, end]."""
        ...

    def tags(self) -> list[str]:
        """The distinct values of `tags`, each a comma-separated list."""
        ...

    def first_date(self) -> str | None: ...

    def recent(self, limit: int) -> list[Txn]:
        """Newest first."""
        ...

    def search(self, query: str, exclude_id: int, limit: int) -> list[Txn]:
        """Case-insensitive match on comment, category or date; newest first."""
        ...

    def pending(self) -> list[Txn]:
        """Flagged for tracking and not resolved yet; newest first."""
        ...

    def categories(self) -> list[str]:
        """The distinct categories, in order."""
        ...

    def matching(self, chosen: TxnFilter, offset: int, limit: int) -> list[Txn]:
        """Newest first."""
        ...

    def count_matching(self, chosen: TxnFilter) -> int: ...


class TxnNoteRepository(Repository[TxnNote, int], Protocol):
    def for_txn(self, txn_id: int) -> list[TxnNote]: ...

    def counts(self) -> dict[int, int]:
        """txn_id → number of notes, for the transactions that have any."""
        ...


class RecurringEventRepository(Repository[RecurringEvent, int], Protocol):
    def for_rule(self, rule_id: int) -> list[RecurringEvent]: ...

    def for_period(self, period: str) -> list[RecurringEvent]: ...

    def for_txn(self, txn_id: int) -> list[RecurringEvent]: ...


class TradeRepository(Repository[Trade, int], Protocol):
    def for_instrument(self, instrument_id: int) -> list[Trade]:
        """Oldest first."""
        ...


class ValuationRepository(Repository[AccountValuation, tuple[int, str]], Protocol):
    def for_account(self, account_id: int) -> list[AccountValuation]:
        """Oldest period first."""
        ...


class PriceRepository(Repository[Price, tuple[int, str]], Protocol):
    def latest(self, instrument_id: int) -> Price | None: ...


class AgentRepository(Repository[Agent, int], Protocol):
    def for_token_hash(self, token_hash: str) -> Agent | None: ...

    def mark_used(self, agent_id: int, at: str) -> None:
        """Do nothing if the agent is gone. `save` would bring back one that was just revoked."""
        ...


class ChangeRepository(Repository[Change, int], Protocol):
    def page(self, made_by: str | None, offset: int, limit: int) -> list[Change]:
        """Newest first; of everyone if `made_by` is None."""
        ...

    def count(self, made_by: str | None) -> int: ...

    def makers(self) -> list[Maker]:
        """Everyone who made a change, ordered by `made_by`."""
        ...


class ChangedRowRepository(Repository[ChangedRow, int], Protocol):
    def for_change(self, change_id: int) -> list[ChangedRow]:
        """In the order they were recorded."""
        ...

    def last_for(self, entity: str, key: str) -> ChangedRow | None:
        """The latest change to this entity."""
        ...

    def created_by_agents(self, entity: str) -> dict[str, Maker]:
        """key → agent, for those of this repository that an agent created."""
        ...


class Storage(Protocol):
    @property
    def accounts(self) -> Repository[Account, int]: ...
    @property
    def valuations(self) -> ValuationRepository: ...
    @property
    def txns(self) -> TxnRepository: ...
    @property
    def txn_notes(self) -> TxnNoteRepository: ...
    @property
    def recurring_rules(self) -> Repository[RecurringRule, int]: ...
    @property
    def recurring_events(self) -> RecurringEventRepository: ...
    @property
    def instruments(self) -> Repository[Instrument, int]: ...
    @property
    def trades(self) -> TradeRepository: ...
    @property
    def prices(self) -> PriceRepository: ...
    @property
    def usd_events(self) -> Repository[UsdEvent, int]: ...
    @property
    def people(self) -> Repository[Person, int]: ...
    @property
    def payslips(self) -> Repository[Payslip, tuple[int, str]]: ...
    @property
    def agents(self) -> AgentRepository: ...
    @property
    def tax_brackets(self) -> Repository[TaxBracket, int]: ...
    @property
    def expected_yields(self) -> Repository[ExpectedYield, int]: ...
    @property
    def settings(self) -> Repository[Setting, str]: ...
    @property
    def category_groups(self) -> Repository[CategoryGroup, str]: ...
    @property
    def networth_snapshots(self) -> Repository[NetworthSnapshot, tuple[str, str]]: ...
    @property
    def changes(self) -> ChangeRepository: ...
    @property
    def changed_rows(self) -> ChangedRowRepository: ...


class Connector(Protocol):
    def transaction(self) -> AbstractContextManager[Storage]:
        """A unit of work: everything done through the storage is kept if the block
        completes, and undone if it raises."""
        ...
