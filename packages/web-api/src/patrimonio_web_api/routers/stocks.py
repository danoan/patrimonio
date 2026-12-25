from fastapi import APIRouter

from patrimonio_core.models import (
    Instrument,
    InstrumentDetail,
    InstrumentPrice,
    Position,
    StockTotals,
    Trade,
)
from patrimonio_core.schemas import InstrumentCreate, PriceInput, TradeCreate
from patrimonio_core.services import stocks
from patrimonio_web_api.dependencies import StorageDep

router = APIRouter(tags=["stocks"])


@router.get("/positions")
def list_positions(storage: StorageDep) -> list[Position]:
    return stocks.positions(storage)


@router.get("/positions/totals")
def get_totals(storage: StorageDep) -> StockTotals:
    """Of the stocks in euros."""
    return stocks.eur_totals(storage)


@router.get("/instruments")
def list_instruments(storage: StorageDep, currency: str | None = None) -> list[Instrument]:
    return stocks.list_instruments(storage, currency)


@router.post("/instruments", status_code=201)
def create_instrument(data: InstrumentCreate, storage: StorageDep) -> Instrument:
    return stocks.create_instrument(data, storage)


@router.get("/instruments/by-ticker/{ticker:path}")
def get_instrument_detail(ticker: str, storage: StorageDep) -> InstrumentDetail:
    return stocks.instrument_detail(ticker, storage)


@router.get("/instruments/{instrument_id}/price")
def get_price(instrument_id: int, storage: StorageDep) -> InstrumentPrice:
    stocks.require_instrument(instrument_id, storage)
    cents = stocks.current_price(instrument_id, storage)
    return InstrumentPrice(instrument_id=instrument_id, price_cents=cents)


@router.put("/instruments/{instrument_id}/price")
def set_price(instrument_id: int, data: PriceInput, storage: StorageDep) -> InstrumentPrice:
    """Set today's price."""
    price = stocks.update_price(instrument_id, data.price_cents, storage)
    return InstrumentPrice(instrument_id=instrument_id, price_cents=price.price_cents)


@router.get("/trades")
def list_trades(storage: StorageDep) -> list[Trade]:
    """Of every instrument, newest first."""
    return stocks.list_all_trades(storage)


@router.post("/trades", status_code=201)
def record_trade(data: TradeCreate, storage: StorageDep, refuse_repeated: bool = False) -> Trade:
    """`refuse_repeated`: not if one has the same date, type, stock and quantity."""
    return stocks.record_trade(data, storage, refuse_repeated)


@router.delete("/trades/{trade_id}", status_code=204)
def delete_trade(trade_id: int, storage: StorageDep) -> None:
    stocks.delete_trade(trade_id, storage)
