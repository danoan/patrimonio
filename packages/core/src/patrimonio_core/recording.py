"""Records in the history whatever is changed through a storage.

Interfaces open their transactions with `recording`. As it is the storage that takes note, no
operation has to, and none can be forgotten.
"""

from collections.abc import Generator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any, cast

from pydantic import BaseModel

from patrimonio_core import models
from patrimonio_core.models import Change, ChangedRow, Maker
from patrimonio_core.storage import Connector, Repository, Storage

type Row = dict[str, Any]


@dataclass(frozen=True)
class Entity:
    model: type[BaseModel]
    key: tuple[str, ...] = ("id",)
    references: Mapping[str, str] = field(default_factory=dict[str, str])  # field -> repository
    unique: tuple[str, ...] = ()
    secret: str | None = None  # a field that must not be in the history

    def key_of(self, row: Row) -> Any:
        """As its repository takes it."""
        first, *others = (row[name] for name in self.key)
        return (first, *others) if others else first

    def key_text(self, row: Row) -> str:
        return "/".join(str(row[name]) for name in self.key)

    def row(self, entity: BaseModel) -> Row:
        return entity.model_dump(mode="json", exclude={self.secret} if self.secret else None)


# By the name of their repositories in `Storage`.
RECORDED: Mapping[str, Entity] = {
    "accounts": Entity(models.Account, unique=("code",)),
    "valuations": Entity(
        models.AccountValuation, ("account_id", "period"), {"account_id": "accounts"}
    ),
    "txns": Entity(
        models.Txn,
        references={
            "from_account": "accounts",
            "to_account": "accounts",
            "recurring_id": "recurring_rules",
            "trade_id": "trades",
            "resolved_txn_id": "txns",
        },
    ),
    "txn_notes": Entity(models.TxnNote, references={"txn_id": "txns"}),
    "recurring_rules": Entity(
        models.RecurringRule, references={"from_account": "accounts", "to_account": "accounts"}
    ),
    "recurring_events": Entity(
        models.RecurringEvent,
        references={"rule_id": "recurring_rules", "txn_id": "txns"},
        unique=("rule_id", "period"),
    ),
    "instruments": Entity(models.Instrument, unique=("ticker",)),
    "trades": Entity(models.Trade, references={"instrument_id": "instruments"}),
    "prices": Entity(models.Price, ("instrument_id", "as_of"), {"instrument_id": "instruments"}),
    "usd_events": Entity(
        models.UsdEvent, references={"instrument_id": "instruments", "landed_txn_id": "txns"}
    ),
    "people": Entity(models.Person),
    "payslips": Entity(models.Payslip, ("person_id", "period"), {"person_id": "people"}),
    "agents": Entity(models.Agent, secret="token_hash"),
    "tax_brackets": Entity(models.TaxBracket),
    "expected_yields": Entity(models.ExpectedYield, ("account_id",), {"account_id": "accounts"}),
    "settings": Entity(models.Setting, ("key",)),
    "category_groups": Entity(models.CategoryGroup, ("category",)),
}
# The totals are computed, not decided by anyone. The other two are the history.
NOT_RECORDED = ("networth_snapshots", "changes", "changed_rows")


class _RecordedRepository:
    """Takes note of `save` and `delete`, and leaves everything else to the repository."""

    def __init__(
        self,
        name: str,
        repository: Repository[Any, Any],
        noted: dict[tuple[str, str], ChangedRow],
    ) -> None:
        self._name = name
        self._entity = RECORDED[name]
        self._repository = repository
        self._noted = noted

    def __getattr__(self, name: str) -> Any:
        return getattr(self._repository, name)

    def save(self, entity: BaseModel, /) -> BaseModel:
        is_new = getattr(entity, "id", None) == 0
        old = None if is_new else self._repository.get(self._entity.key_of(entity.model_dump()))
        saved = self._repository.save(entity)
        self._note(old, saved)
        return saved

    def delete(self, key: Any, /) -> None:
        old = self._repository.get(key)
        self._repository.delete(key)
        if old is not None:
            self._note(old, None)

    def _note(self, old: BaseModel | None, new: BaseModel | None) -> None:
        before = self._entity.row(old) if old else None
        after = self._entity.row(new) if new else None
        key = self._entity.key_text(cast(Row, before or after))
        # Of several changes to a row, only the first `before` and the last `after` matter.
        earlier = self._noted.get((self._name, key))
        if after is None:
            self._noted.pop((self._name, key), None)  # to keep them in the order of deletion
        self._noted[self._name, key] = ChangedRow(
            change_id=0,
            entity=self._name,
            key=key,
            before=earlier.before if earlier else before,
            after=after,
        )


class RecordingStorage:
    """A `Storage` that takes note of what changes in another one."""

    def __init__(self, storage: Storage) -> None:
        self._storage = storage
        self._noted: dict[tuple[str, str], ChangedRow] = {}
        self.undoing: Change | None = None  # set by the operation that undoes a change
        self.accounts = self._recorded("accounts", storage.accounts)
        self.valuations = self._recorded("valuations", storage.valuations)
        self.txns = self._recorded("txns", storage.txns)
        self.txn_notes = self._recorded("txn_notes", storage.txn_notes)
        self.recurring_rules = self._recorded("recurring_rules", storage.recurring_rules)
        self.recurring_events = self._recorded("recurring_events", storage.recurring_events)
        self.instruments = self._recorded("instruments", storage.instruments)
        self.trades = self._recorded("trades", storage.trades)
        self.prices = self._recorded("prices", storage.prices)
        self.usd_events = self._recorded("usd_events", storage.usd_events)
        self.people = self._recorded("people", storage.people)
        self.payslips = self._recorded("payslips", storage.payslips)
        self.agents = self._recorded("agents", storage.agents)
        self.tax_brackets = self._recorded("tax_brackets", storage.tax_brackets)
        self.expected_yields = self._recorded("expected_yields", storage.expected_yields)
        self.settings = self._recorded("settings", storage.settings)
        self.category_groups = self._recorded("category_groups", storage.category_groups)
        self.networth_snapshots = storage.networth_snapshots
        self.changes = storage.changes
        self.changed_rows = storage.changed_rows

    def _recorded[R: Repository[Any, Any]](self, name: str, repository: R) -> R:
        return cast(R, _RecordedRepository(name, repository, self._noted))

    def write_history(self, maker: Maker) -> None:
        rows = [row for row in self._noted.values() if row.before != row.after]
        if not rows:
            return
        undone = self.undoing
        change = self.changes.save(
            Change(
                made_by=maker.made_by,
                agent_name=maker.agent_name,
                undoes=undone.id if undone else None,
            )
        )
        for row in rows:
            self.changed_rows.save(row.model_copy(update={"change_id": change.id}))
        # Undoing something that had undone a change puts that one back in effect, and so on.
        by: int | None = change.id
        while undone is not None:
            self.changes.save(undone.model_copy(update={"undone_by": by}))
            by = None if by is not None else undone.id
            undone = self.changes.get(undone.undoes) if undone.undoes is not None else None


@contextmanager
def recording(connector: Connector, maker: Maker) -> Generator[RecordingStorage]:
    """A transaction whose changes are recorded along with it, as one change of the maker."""
    with connector.transaction() as storage:
        recorder = RecordingStorage(storage)
        yield recorder
        recorder.write_history(maker)
