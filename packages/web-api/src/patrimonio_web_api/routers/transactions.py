from typing import Annotated

from fastapi import APIRouter, Depends, Query

from patrimonio_core.models import (
    AccountFlows,
    EntrySummary,
    Maker,
    Txn,
    TxnFilter,
    TxnNote,
    TxnPage,
    WordsInUse,
)
from patrimonio_core.schemas import TxnCreate, TxnNoteCreate, TxnResolution, TxnUpdate
from patrimonio_core.services import history, ledger, summary
from patrimonio_web_api.dependencies import StorageDep

router = APIRouter(prefix="/transactions", tags=["transactions"])

Limit = Annotated[int, Query(ge=1, le=500)]


@router.get("")
def list_transactions(
    storage: StorageDep,
    chosen: Annotated[TxnFilter, Depends()],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Limit = 50,
) -> TxnPage:
    """Newest first, without the pending ones unless `pending` is `only` or `include`."""
    return ledger.list_txns(storage, chosen, page, page_size)


@router.get("/categories")
def list_categories(storage: StorageDep) -> list[str]:
    """Those of transactions and recurring rules."""
    return ledger.list_categories(storage)


@router.get("/words")
def list_words(storage: StorageDep) -> WordsInUse:
    """The categories and tags, with how many entries have each."""
    return summary.words_in_use(storage)


@router.get("/summary")
def get_summary(
    storage: StorageDep,
    chosen: Annotated[TxnFilter, Depends()],
    group_by: summary.Grouping | None = None,
) -> EntrySummary:
    """Totals of the entries that match, those to resolve always included."""
    return summary.summarize(storage, chosen, group_by)


@router.get("/by-account")
def list_flows_by_account(
    storage: StorageDep, chosen: Annotated[TxnFilter, Depends()]
) -> list[AccountFlows]:
    """What the entries that match moved in each account, those to resolve always included."""
    return summary.flows_by_account(storage, chosen)


@router.get("/agents")
def list_agents(storage: StorageDep) -> dict[int, Maker]:
    """Who created it by transaction id, for those created by an agent."""
    return history.created_by_agents("txns", storage)


@router.post("", status_code=201)
def create_transaction(data: TxnCreate, storage: StorageDep, refuse_repeated: bool = False) -> Txn:
    """`refuse_repeated`: not if one has the same date, amount and accounts."""
    return ledger.create_txn(data, storage, refuse_repeated)


@router.get("/pending")
def list_pending(storage: StorageDep) -> list[Txn]:
    """Flagged for tracking and not resolved yet."""
    return ledger.list_pending_txns(storage)


@router.get("/recent")
def list_recent(storage: StorageDep, limit: Limit = 50) -> list[Txn]:
    return ledger.recent_txns(storage, limit)


@router.get("/search")
def search_transactions(
    storage: StorageDep, q: str = "", exclude_id: int = 0, limit: Limit = 20
) -> list[Txn]:
    return ledger.search_txns(q, exclude_id, storage, limit)


@router.get("/note-counts")
def count_notes(storage: StorageDep) -> dict[int, int]:
    """Number of notes by transaction id, for the transactions that have any."""
    return ledger.txn_note_counts(storage)


@router.get("/{txn_id}")
def get_transaction(txn_id: int, storage: StorageDep) -> Txn:
    return ledger.require_txn(txn_id, storage)


@router.patch("/{txn_id}")
def update_transaction(txn_id: int, changes: TxnUpdate, storage: StorageDep) -> Txn:
    return ledger.update_txn(txn_id, changes, storage)


@router.delete("/{txn_id}", status_code=204)
def delete_transaction(txn_id: int, storage: StorageDep) -> None:
    ledger.delete_txn(txn_id, storage)


@router.put("/{txn_id}/resolution")
def resolve_transaction(txn_id: int, data: TxnResolution, storage: StorageDep) -> Txn:
    return ledger.resolve_txn(txn_id, storage, data.resolved_txn_id, data.resolution_note)


@router.delete("/{txn_id}/resolution")
def unresolve_transaction(txn_id: int, storage: StorageDep) -> Txn:
    return ledger.unresolve_txn(txn_id, storage)


@router.get("/{txn_id}/notes")
def list_notes(txn_id: int, storage: StorageDep) -> list[TxnNote]:
    ledger.require_txn(txn_id, storage)
    return ledger.list_txn_notes(txn_id, storage)


@router.post("/{txn_id}/notes", status_code=201)
def add_note(txn_id: int, data: TxnNoteCreate, storage: StorageDep) -> TxnNote:
    return ledger.add_txn_note(txn_id, data.text, storage)


@router.delete("/notes/{note_id}", status_code=204)
def delete_note(note_id: int, storage: StorageDep) -> None:
    ledger.delete_txn_note(note_id, storage)
