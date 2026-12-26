import pytest

from patrimonio_core.models import Instrument, UsdEvent
from patrimonio_core.schemas import UsdEventCreate, UsdEventUpdate
from patrimonio_core.services.usd import (
    euro_net_cents,
    list_events,
    price_cents,
    record_event,
    update_event,
    usd_totals,
    withholding_cents,
)
from patrimonio_core.storage import Storage


@pytest.mark.unit
def test_withholding_equals_gross_minus_net(storage: Storage) -> None:
    data = UsdEventCreate(
        date="2024-03-15",
        kind="vesting",
        gross_usd_cents=100000,  # $1000.00
        net_usd_cents=75000,  # $750.00 (25% withheld)
        fx_eur_per_usd=0.93,
    )
    event = record_event(data, storage)
    assert withholding_cents(event) == 25000  # 100000 - 75000


@pytest.mark.unit
def test_euro_net_calculation(storage: Storage) -> None:
    data = UsdEventCreate(
        date="2024-03-15",
        kind="vesting",
        gross_usd_cents=100000,
        net_usd_cents=75000,
        fx_eur_per_usd=1.0,  # 1:1 for easy math
    )
    event = record_event(data, storage)
    # euro_net = 75000 * 1.0 = 75000
    assert euro_net_cents(event) == 75000


@pytest.mark.unit
def test_euro_net_with_fx_rate(storage: Storage) -> None:
    data = UsdEventCreate(
        date="2024-03-15",
        kind="sale",
        gross_usd_cents=200000,  # $2000
        net_usd_cents=160000,  # $1600
        fx_eur_per_usd=0.92,
    )
    event = record_event(data, storage)
    # euro_net = 160000 * 0.92 = 147200
    assert euro_net_cents(event) == 147200


@pytest.mark.unit
def test_usd_totals_aggregate_correctly(storage: Storage) -> None:
    # Event 1: gross 100000, net 70000, fx 1.0
    record_event(
        UsdEventCreate(
            date="2024-01-01",
            kind="vesting",
            gross_usd_cents=100000,
            net_usd_cents=70000,
            fx_eur_per_usd=1.0,
        ),
        storage,
    )
    # Event 2: gross 50000, net 40000, fx 1.0
    record_event(
        UsdEventCreate(
            date="2024-02-01",
            kind="sale",
            gross_usd_cents=50000,
            net_usd_cents=40000,
            fx_eur_per_usd=1.0,
        ),
        storage,
    )

    totals = usd_totals(storage)
    assert totals.total_gross_usd_cents == 150000
    assert totals.total_net_usd_cents == 110000
    assert totals.total_withholding_usd_cents == 40000  # (30000 + 10000)
    assert totals.total_euro_net_cents == 110000  # 1:1 rate


@pytest.mark.unit
def test_withholding_is_always_non_negative(storage: Storage) -> None:
    """Withholding = gross - net; both defined, so this is always >= 0."""
    event = UsdEvent(
        date="2024-01-01",
        kind="vesting",
        gross_usd_cents=50000,
        net_usd_cents=50000,  # no withholding
        fx_eur_per_usd=1.0,
        created_at="2024-01-01T00:00:00",
    )
    assert withholding_cents(event) == 0


def _make_event(storage: Storage) -> UsdEvent:
    return record_event(
        UsdEventCreate(
            date="2024-01-01",
            kind="vesting",
            gross_usd_cents=100000,
            net_usd_cents=75000,
            fx_eur_per_usd=0.93,
        ),
        storage,
    )


@pytest.mark.unit
def test_update_field_date_and_kind(storage: Storage) -> None:
    event = _make_event(storage)
    updated = update_event(event.id, UsdEventUpdate.model_validate({"date": "2024-05-01"}), storage)
    assert updated.date == "2024-05-01"
    updated = update_event(event.id, UsdEventUpdate.model_validate({"kind": "sale"}), storage)
    assert updated.kind == "sale"


@pytest.mark.unit
def test_update_field_amounts_and_fx(storage: Storage) -> None:
    event = _make_event(storage)
    updated = update_event(
        event.id, UsdEventUpdate.model_validate({"gross_usd_cents": 50000}), storage
    )
    assert updated.gross_usd_cents == 50000
    updated = update_event(
        event.id, UsdEventUpdate.model_validate({"net_usd_cents": 40000}), storage
    )
    assert updated.net_usd_cents == 40000
    updated = update_event(
        event.id, UsdEventUpdate.model_validate({"fx_eur_per_usd": 0.95}), storage
    )
    assert updated.fx_eur_per_usd == pytest.approx(0.95)


@pytest.mark.unit
def test_update_field_invalid_kind_raises(storage: Storage) -> None:
    event = _make_event(storage)
    with pytest.raises(ValueError, match="vesting"):
        update_event(event.id, UsdEventUpdate.model_validate({"kind": "other"}), storage)


@pytest.mark.unit
def test_update_field_invalid_amount_raises(storage: Storage) -> None:
    event = _make_event(storage)
    with pytest.raises(ValueError, match="valid integer"):
        update_event(event.id, UsdEventUpdate.model_validate({"gross_usd_cents": "abc"}), storage)


@pytest.mark.unit
def test_update_field_invalid_fx_raises(storage: Storage) -> None:
    event = _make_event(storage)
    with pytest.raises(ValueError, match="valid number"):
        update_event(event.id, UsdEventUpdate.model_validate({"fx_eur_per_usd": "abc"}), storage)


@pytest.mark.unit
def test_update_field_unknown_field_raises(storage: Storage) -> None:
    event = _make_event(storage)
    with pytest.raises(ValueError, match="Extra inputs are not permitted"):
        update_event(event.id, UsdEventUpdate.model_validate({"created_at": "2024-01-01"}), storage)


@pytest.mark.unit
def test_update_field_missing_event_raises(storage: Storage) -> None:
    with pytest.raises(ValueError, match="not found"):
        update_event(9999, UsdEventUpdate.model_validate({"date": "2024-01-01"}), storage)


@pytest.mark.unit
def test_price_is_the_gross_amount_per_share(storage: Storage) -> None:
    event = _make_event(storage)
    assert price_cents(event) is None
    event = update_event(event.id, UsdEventUpdate(qty=7), storage)
    assert price_cents(event) == 14_286  # 1000 ÷ 7 = 142,857…
    with pytest.raises(ValueError, match="must be positive"):
        UsdEventUpdate(qty=0)


@pytest.mark.unit
def test_the_instrument_of_an_event_must_exist(storage: Storage) -> None:
    event = _make_event(storage)
    with pytest.raises(ValueError, match="Instrument 9 not found"):
        update_event(event.id, UsdEventUpdate(instrument_id=9), storage)
    data = UsdEventCreate.model_validate({**event.model_dump(include=_CREATE), "instrument_id": 9})
    with pytest.raises(ValueError, match="Instrument 9 not found"):
        record_event(data, storage)
    instrument = storage.instruments.save(Instrument(ticker="SOUN", currency="USD"))
    record_event(
        data.model_copy(update={"instrument_id": instrument.id, "date": "2025-01-01"}), storage
    )
    assert [e.instrument_id for e in list_events(storage)] == [instrument.id, None]  # newest first


_CREATE = {"date", "kind", "gross_usd_cents", "net_usd_cents", "fx_eur_per_usd"}
