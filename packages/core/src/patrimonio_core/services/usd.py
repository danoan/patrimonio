from decimal import Decimal

from patrimonio_core.errors import NotFoundError
from patrimonio_core.models import UsdEvent, UsdReport, UsdTotals
from patrimonio_core.schemas import UsdEventCreate, UsdEventUpdate, apply_update
from patrimonio_core.storage import Storage


def require_event(event_id: int, storage: Storage) -> UsdEvent:
    event = storage.usd_events.get(event_id)
    if event is None:
        raise NotFoundError(f"UsdEvent {event_id} not found")
    return event


def record_event(data: UsdEventCreate, storage: Storage) -> UsdEvent:
    return storage.usd_events.save(UsdEvent(**data.model_dump()))


def withholding_cents(event: UsdEvent) -> int:
    return event.gross_usd_cents - event.net_usd_cents


def euro_net_cents(event: UsdEvent) -> int:
    return int(Decimal(event.net_usd_cents) * Decimal(str(event.fx_eur_per_usd)))


def usd_totals(storage: Storage) -> UsdTotals:
    events = storage.usd_events.all()
    return UsdTotals(
        total_gross_usd_cents=sum(e.gross_usd_cents for e in events),
        total_net_usd_cents=sum(e.net_usd_cents for e in events),
        total_withholding_usd_cents=sum(withholding_cents(e) for e in events),
        total_euro_net_cents=sum(euro_net_cents(e) for e in events),
    )


def list_events(storage: Storage) -> list[UsdEvent]:
    return sorted(storage.usd_events.all(), key=lambda e: (e.date, e.id))


def report(storage: Storage) -> UsdReport:
    return UsdReport(events=list_events(storage), totals=usd_totals(storage))


def update_event(event_id: int, changes: UsdEventUpdate, storage: Storage) -> UsdEvent:
    event = require_event(event_id, storage)
    return storage.usd_events.save(apply_update(event, changes))
