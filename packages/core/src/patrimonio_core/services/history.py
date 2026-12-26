"""The changes made to the household's data, and undoing them. See `recording.py`."""

from datetime import datetime
from typing import Any, cast

from patrimonio_core.errors import DomainError, NotFoundError
from patrimonio_core.models import (
    Change,
    ChangedRow,
    HistoryEntry,
    HistoryPage,
    Maker,
    Trade,
    UndoBlocker,
)
from patrimonio_core.recording import RECORDED, RecordingStorage, Row
from patrimonio_core.storage import Repository, Storage

# How to call what a row refers to: the first of these fields that has something.
_NAMES = {
    "accounts": ("code",),
    "recurring_rules": ("description",),
    "instruments": ("ticker",),
    "people": ("name",),
    "txns": ("comment", "category", "date"),
}


def _repository(entity: str, storage: Storage) -> Repository[Any, Any]:
    return cast(Repository[Any, Any], getattr(storage, entity))


def _stored(entity: str, key: Any, storage: Storage) -> Row | None:
    found = _repository(entity, storage).get(key)
    return RECORDED[entity].row(found) if found is not None else None


def _name(entity: str, key: int, storage: Storage) -> str | None:
    row = _stored(entity, key, storage)
    if row is None:  # deleted since
        last = storage.changed_rows.last_for(entity, str(key))
        row = last.before if last else None
    fields = _NAMES.get(entity, ())
    return next((str(row[name]) for name in fields if row[name]), None) if row else None


def _entry(change: Change, storage: Storage, names: dict[str, str | None]) -> HistoryEntry:
    """`names` keeps those already looked for."""
    rows = storage.changed_rows.for_change(change.id)
    referred: set[str] = set()
    for row in rows:
        for name, target in RECORDED[row.entity].references.items():
            for state in (row.before, row.after):
                if state and (key := state.get(name)) is not None:
                    reference = f"{target}/{key}"
                    if reference not in names:
                        names[reference] = _name(target, key, storage)
                    referred.add(reference)

    undone, kind = change.undoes, "change"
    while undone is not None:
        kind = "redo" if kind == "undo" else "undo"
        earlier = storage.changes.get(undone)
        undone = earlier.undoes if earlier else None
    return HistoryEntry(
        change=change,
        kind=kind,
        undoable=change.undone_by is None and all(row.entity != "agents" for row in rows),
        rows=rows,
        names={reference: name for reference in sorted(referred) if (name := names[reference])},
    )


def created_by_agents(entity: str, storage: Storage) -> dict[int, Maker]:
    """id → agent, for those of a repository that an agent created. It may be revoked since."""
    return {
        int(key): maker for key, maker in storage.changed_rows.created_by_agents(entity).items()
    }


def require_change(change_id: int, storage: Storage) -> Change:
    change = storage.changes.get(change_id)
    if change is None:
        raise NotFoundError(f"Change {change_id} not found")
    return change


def get_entry(change_id: int, storage: Storage) -> HistoryEntry:
    return _entry(require_change(change_id, storage), storage, {})


def list_history(
    storage: Storage, made_by: str | None = None, offset: int = 0, limit: int = 20
) -> HistoryPage:
    names: dict[str, str | None] = {}
    return HistoryPage(
        entries=[_entry(c, storage, names) for c in storage.changes.page(made_by, offset, limit)],
        total=storage.changes.count(made_by),
        makers=storage.changes.makers(),
    )


type _RowId = tuple[str, str]  # its repository, and its key as text


def _in_the_way(rows: list[ChangedRow], storage: Storage) -> _RowId | None:
    """A row that is not as the change left it, or that would not fit with the old ones."""
    restored = {(row.entity, row.key): row.before for row in rows}
    for row in rows:
        entity = RECORDED[row.entity]
        key = entity.key_of(cast(Row, row.after or row.before))
        if _stored(row.entity, key, storage) != row.after:
            return row.entity, row.key

    def exists(entity: str, key: int) -> bool:
        if (entity, str(key)) in restored:
            return restored[entity, str(key)] is not None
        return _repository(entity, storage).get(key) is not None

    for name, entity in RECORDED.items():
        returning = [state for (e, _), state in restored.items() if e == name and state]
        for field, target in entity.references.items():
            for state in returning:  # it refers to something that was deleted since
                if state[field] is not None and not exists(target, state[field]):
                    return target, str(state[field])
        leaving = {
            field: {key for (e, key), state in restored.items() if e == target and state is None}
            for field, target in entity.references.items()
        }
        taken = [tuple(state[field] for field in entity.unique) for state in returning]
        if not any(leaving.values()) and not (entity.unique and taken):
            continue
        for stored in _repository(name, storage).all():
            state = entity.row(stored)
            key = entity.key_text(state)
            if (name, key) in restored:
                continue
            if any(str(state[field]) in keys for field, keys in leaving.items()):
                return name, key
            if entity.unique and tuple(state[field] for field in entity.unique) in taken:
                return name, key
    return None


def _is_oversold(trades: list[Trade]) -> bool:
    held = 0
    for trade in sorted(trades, key=lambda t: (t.date, t.id)):
        held += trade.qty if trade.kind == "buy" else -trade.qty
        if held < 0:
            return True
    return False


def _shares_blocker(change: Change, rows: list[ChangedRow], storage: Storage) -> UndoBlocker | None:
    """The gain of a sale was computed from the trades before it, which therefore have to stay."""
    restored = {int(row.key): row.before for row in rows if row.entity == "trades"}
    instruments = {
        state["instrument_id"]
        for row in rows
        if row.entity == "trades"
        for state in (row.before, row.after)
        if state
    }
    for instrument_id in instruments:
        now = storage.trades.for_instrument(instrument_id)
        others = [trade for trade in now if trade.id not in restored]
        moment = datetime.fromisoformat(change.at)
        for trade in others:
            if trade.kind == "sell" and datetime.fromisoformat(trade.created_at) > moment:
                return _later("trades", str(trade.id), change, storage)
        returning = [Trade.model_validate(state) for state in restored.values() if state]
        if _is_oversold(others + returning) and not _is_oversold(now):
            return UndoBlocker(reason="shares")
    return None


def _later(entity: str, key: str, change: Change, storage: Storage) -> UndoBlocker:
    last = storage.changed_rows.last_for(entity, key)
    if last is None or last.change_id <= change.id:
        return UndoBlocker(reason="outside")  # by something that is not recorded
    return UndoBlocker(reason="later_change", change=get_entry(last.change_id, storage))


def find_blocker(change_id: int, storage: Storage) -> UndoBlocker | None:
    """Why this change cannot be undone now, or None if it can."""
    change = require_change(change_id, storage)
    if change.undone_by is not None:
        return UndoBlocker(reason="undone")
    rows = storage.changed_rows.for_change(change_id)
    if any(row.entity == "agents" for row in rows):
        return UndoBlocker(reason="agent")
    if found := _in_the_way(rows, storage):
        return _later(*found, change, storage)
    return _shares_blocker(change, rows, storage)


_REFUSALS = {
    "undone": "it is already undone",
    "agent": "adding and revoking agents cannot be undone",
    "shares": "more shares would be sold than held",
    "outside": "the data was changed since",
}


def undo(change_id: int, storage: RecordingStorage) -> None:
    """Put everything back as it was before the change. This is recorded as another change."""
    if blocker := find_blocker(change_id, storage):
        later = blocker.change
        reason = f"change {later.change.id} depends on it" if later else _REFUSALS[blocker.reason]
        raise DomainError(f"Change {change_id} cannot be undone: {reason}")

    rows = storage.changed_rows.for_change(change_id)
    deleted = [row for row in reversed(rows) if row.after is None]
    updated = [row for row in rows if row.before and row.after]
    created = [row for row in reversed(rows) if row.before is None]
    # In this order, nothing ever refers to a row that does not exist.
    for row in deleted + updated:
        entity = RECORDED[row.entity]
        _repository(row.entity, storage).save(entity.model.model_validate(row.before))
    for row in created:
        key = RECORDED[row.entity].key_of(cast(Row, row.after))
        _repository(row.entity, storage).delete(key)
    storage.undoing = require_change(change_id, storage)
