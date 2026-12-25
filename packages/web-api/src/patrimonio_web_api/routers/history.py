from typing import Annotated

from fastapi import APIRouter, Query

from patrimonio_core.models import HistoryEntry, HistoryPage, UndoBlocker
from patrimonio_core.services import history
from patrimonio_web_api.dependencies import RecordingDep, StorageDep

router = APIRouter(prefix="/history", tags=["history"])


@router.get("")
def list_history(
    storage: StorageDep,
    made_by: str | None = None,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=500)] = 20,
) -> HistoryPage:
    """Newest first. `made_by` is `web`, `cli` or the client id of an agent."""
    return history.list_history(storage, made_by, offset, limit)


@router.get("/{change_id}")
def get_change(change_id: int, storage: StorageDep) -> HistoryEntry:
    return history.get_entry(change_id, storage)


@router.get("/{change_id}/blocker")
def get_blocker(change_id: int, storage: StorageDep) -> UndoBlocker | None:
    """Why the change cannot be undone now, or null if it can."""
    return history.find_blocker(change_id, storage)


@router.post("/{change_id}/undo", status_code=204)
def undo_change(change_id: int, storage: RecordingDep) -> None:
    history.undo(change_id, storage)
