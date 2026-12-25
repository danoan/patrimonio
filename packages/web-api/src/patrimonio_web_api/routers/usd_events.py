from fastapi import APIRouter

from patrimonio_core.models import UsdEvent, UsdReport
from patrimonio_core.schemas import UsdEventCreate, UsdEventUpdate
from patrimonio_core.services import usd
from patrimonio_web_api.dependencies import StorageDep

router = APIRouter(prefix="/usd-events", tags=["USD equity"])


@router.get("")
def list_events(storage: StorageDep) -> UsdReport:
    return usd.report(storage)


@router.post("", status_code=201)
def record_event(
    data: UsdEventCreate, storage: StorageDep, refuse_repeated: bool = False
) -> UsdEvent:
    """`refuse_repeated`: not if one has the same date, type, stock and quantity."""
    return usd.record_event(data, storage, refuse_repeated)


@router.get("/{event_id}")
def get_event(event_id: int, storage: StorageDep) -> UsdEvent:
    return usd.require_event(event_id, storage)


@router.patch("/{event_id}")
def update_event(event_id: int, changes: UsdEventUpdate, storage: StorageDep) -> UsdEvent:
    return usd.update_event(event_id, changes, storage)
