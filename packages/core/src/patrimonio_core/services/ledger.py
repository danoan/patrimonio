from patrimonio_core.errors import DomainError, NotFoundError
from patrimonio_core.models import AccountStatement, StatementRow, Txn, TxnFilter, TxnNote, TxnPage
from patrimonio_core.schemas import TxnCreate, TxnUpdate, apply_update
from patrimonio_core.services.accounts import require_account
from patrimonio_core.services.balances import with_later_entries
from patrimonio_core.storage import Storage


def require_txn(txn_id: int, storage: Storage) -> Txn:
    txn = storage.txns.get(txn_id)
    if txn is None:
        raise NotFoundError(f"Txn {txn_id} not found")
    return txn


def create_txn(data: TxnCreate, storage: Storage, refuse_repeated: bool = False) -> Txn:
    """With `refuse_repeated`, not if there is one with the same date, amount and accounts: for
    programs, which may try again when an answer is lost."""
    for account_id in (data.from_account, data.to_account):
        if account_id is not None:
            require_account(account_id, storage)
    if refuse_repeated:
        same = ("from_account", "to_account", "amount_cents")
        for txn in storage.txns.between(data.date, data.date):
            if all(getattr(txn, name) == getattr(data, name) for name in same):
                called = txn.comment or txn.category or "without a description"
                raise DomainError(
                    f"There is already an entry with this date, amount and accounts: "
                    f"{txn.id} ({called})"
                )
    return storage.txns.save(Txn(**data.model_dump()))


def account_statement(account_id: int, storage: Storage) -> list[StatementRow]:
    """Return txns for account ordered by date ASC with running balance."""
    running = require_account(account_id, storage).opening_cents
    rows: list[StatementRow] = []
    for txn in storage.txns.for_account(account_id):
        direction = "in" if txn.to_account == account_id else "out"
        running += txn.amount_cents if direction == "in" else -txn.amount_cents
        rows.append(StatementRow(txn=txn, running_balance=running, direction=direction))
    return rows


def statement_with_balance(account_id: int, storage: Storage) -> AccountStatement:
    return AccountStatement(
        **with_later_entries(account_id, storage).model_dump(),
        rows=account_statement(account_id, storage),
    )


def update_txn(txn_id: int, changes: TxnUpdate, storage: Storage) -> Txn:
    txn = apply_update(require_txn(txn_id, storage), changes)
    if changes.model_fields_set & {"from_account", "to_account"}:
        for account_id in (changes.from_account, changes.to_account):
            if account_id is not None:
                require_account(account_id, storage)
        if txn.from_account is None and txn.to_account is None:
            raise DomainError("at least one of from_account or to_account must be set")
    return storage.txns.save(txn)


def delete_txn(txn_id: int, storage: Storage) -> None:
    """Delete a transaction with its notes, detaching whatever else refers to it."""
    require_txn(txn_id, storage)
    for dependent in storage.txns.resolved_by(txn_id):
        storage.txns.save(dependent.model_copy(update={"resolved_txn_id": None}))
    for note in storage.txn_notes.for_txn(txn_id):
        storage.txn_notes.delete(note.id)
    # The rule's month still counts as posted: deleting the entry must not re-post it.
    for event in storage.recurring_events.for_txn(txn_id):
        storage.recurring_events.save(event.model_copy(update={"txn_id": None}))
    for usd_event in storage.usd_events.all():
        if usd_event.landed_txn_id == txn_id:
            storage.usd_events.save(usd_event.model_copy(update={"landed_txn_id": None}))
    storage.txns.delete(txn_id)


def is_resolved(txn: Txn) -> bool:
    return txn.resolved_txn_id is not None or bool(txn.resolution_note)


def list_txn_notes(txn_id: int, storage: Storage) -> list[TxnNote]:
    """Newest first."""
    notes = storage.txn_notes.for_txn(txn_id)
    return sorted(notes, key=lambda n: (n.created_at, n.id), reverse=True)


def add_txn_note(txn_id: int, text: str, storage: Storage) -> TxnNote:
    require_txn(txn_id, storage)
    text = text.strip()
    if not text:
        raise DomainError("note text is required")
    return storage.txn_notes.save(TxnNote(txn_id=txn_id, text=text))


def delete_txn_note(note_id: int, storage: Storage) -> None:
    if storage.txn_notes.get(note_id) is None:
        raise NotFoundError(f"TxnNote {note_id} not found")
    storage.txn_notes.delete(note_id)


def txn_note_counts(storage: Storage) -> dict[int, int]:
    """txn_id → number of notes, for the transactions that have any."""
    return storage.txn_notes.counts()


def list_pending_txns(storage: Storage) -> list[Txn]:
    """Return every txn flagged for tracking that hasn't been resolved yet."""
    return storage.txns.pending()


def set_needs_resolution(txn_id: int, needs_resolution: bool, storage: Storage) -> Txn:
    return update_txn(txn_id, TxnUpdate(needs_resolution=needs_resolution), storage)


def resolve_txn(
    txn_id: int,
    storage: Storage,
    resolved_txn_id: int | None = None,
    resolution_note: str | None = None,
) -> Txn:
    txn = require_txn(txn_id, storage)
    resolution_note = resolution_note or None
    if resolved_txn_id is None and resolution_note is None:
        raise DomainError("at least one of resolved_txn_id or resolution_note must be set")
    if resolved_txn_id is not None:
        if resolved_txn_id == txn_id:
            raise DomainError("a transaction cannot be its own pair")
        require_txn(resolved_txn_id, storage)
    return storage.txns.save(
        txn.model_copy(
            update={"resolved_txn_id": resolved_txn_id, "resolution_note": resolution_note}
        )
    )


def unresolve_txn(txn_id: int, storage: Storage) -> Txn:
    txn = require_txn(txn_id, storage)
    return storage.txns.save(
        txn.model_copy(update={"resolved_txn_id": None, "resolution_note": None})
    )


def search_txns(query: str, exclude_id: int, storage: Storage, limit: int = 20) -> list[Txn]:
    return storage.txns.search(query, exclude_id, limit)


def recent_txns(storage: Storage, limit: int = 50) -> list[Txn]:
    return storage.txns.recent(limit)


def list_categories(storage: Storage) -> list[str]:
    """Distinct categories of transactions and recurring rules."""
    of_rules = {rule.category for rule in storage.recurring_rules.all() if rule.category}
    return sorted(of_rules | set(storage.txns.categories()))


def list_txns(
    storage: Storage, chosen: TxnFilter | None = None, page: int = 1, page_size: int = 50
) -> TxnPage:
    """Return a page of the txns that match the filter, which leaves the pending ones out by
    default: they are listed by `list_pending_txns` and shown in their own table.
    """
    chosen = chosen or TxnFilter()
    total = storage.txns.count_matching(chosen)
    total_pages = max(1, -(-total // page_size))  # ceil division
    page = min(max(page, 1), total_pages)
    txns = storage.txns.matching(chosen, offset=(page - 1) * page_size, limit=page_size)
    return TxnPage(txns=txns, page=page, page_size=page_size, total=total, total_pages=total_pages)
