from collections.abc import Iterable
from datetime import UTC, datetime
from decimal import Decimal

from patrimonio_core.errors import DomainError, NotFoundError
from patrimonio_core.models import (
    Instrument,
    InstrumentDetail,
    Position,
    Price,
    StockTotals,
    Trade,
    UsdEvent,
)
from patrimonio_core.schemas import InstrumentCreate, TradeCreate, UsdEventCreate
from patrimonio_core.storage import Storage

PFU_KEY = "pfu"
DEFAULT_PFU = "0.30"


def pfu_rate(storage: Storage) -> Decimal:
    """PFU: the French flat tax on capital gains."""
    setting = storage.settings.get(PFU_KEY)
    return Decimal(setting.value if setting else DEFAULT_PFU)


def require_instrument(instrument_id: int, storage: Storage) -> Instrument:
    instrument = storage.instruments.get(instrument_id)
    if instrument is None:
        raise NotFoundError(f"Instrument {instrument_id} not found")
    return instrument


def list_instruments(storage: Storage, currency: str | None = None) -> list[Instrument]:
    instruments = sorted(storage.instruments.all(), key=lambda i: i.id)
    return [i for i in instruments if currency is None or i.currency == currency]


def get_instrument_by_ticker(ticker: str, storage: Storage) -> Instrument | None:
    return next((i for i in storage.instruments.all() if i.ticker == ticker), None)


def create_instrument(data: InstrumentCreate, storage: Storage) -> Instrument:
    if get_instrument_by_ticker(data.ticker, storage) is not None:
        raise DomainError(f"Instrument '{data.ticker}' already exists")
    return storage.instruments.save(Instrument(**data.model_dump()))


def current_price(instrument_id: int, storage: Storage) -> int | None:
    price = storage.prices.latest(instrument_id)
    return price.price_cents if price else None


def update_price(instrument_id: int, price_cents: int, storage: Storage) -> Price:
    """Set today's price."""
    require_instrument(instrument_id, storage)
    today = datetime.now(UTC).date().isoformat()
    return storage.prices.save(
        Price(instrument_id=instrument_id, as_of=today, price_cents=price_cents)
    )


def gross_cents(trade: Trade) -> int:
    return trade.qty * trade.price_cents


def net_cents(trade: Trade) -> int:
    """What was paid for a purchase, or received for a sale."""
    costs = trade.order_cost_cents
    return gross_cents(trade) + (costs if trade.kind == "buy" else -costs)


def _holding(trades: list[Trade]) -> tuple[int, int]:
    """(quantity held, weighted average cost in cents) after replaying the trades."""
    qty = 0
    avg_cost_cents = 0
    for trade in trades:
        if trade.kind == "buy":
            total_cost = (
                qty * avg_cost_cents + trade.qty * trade.price_cents + trade.order_cost_cents
            )
            qty += trade.qty
            avg_cost_cents = total_cost // qty if qty > 0 else 0
        else:  # the average cost is unchanged by a sell
            qty = max(0, qty - trade.qty)
    return qty, avg_cost_cents


def positions(storage: Storage) -> list[Position]:
    """Open positions, computed by replaying all trades (weighted average cost)."""
    result: list[Position] = []
    for instrument in list_instruments(storage):
        qty, avg_cost_cents = _holding(storage.trades.for_instrument(instrument.id))
        if qty <= 0:
            continue
        price_cents = current_price(instrument.id, storage)
        result.append(
            Position(
                instrument=instrument,
                qty=qty,
                avg_cost_cents=avg_cost_cents,
                current_price_cents=price_cents,
                unrealized_cents=(
                    None if price_cents is None else (price_cents - avg_cost_cents) * qty
                ),
            )
        )
    return result


def eur_totals(storage: Storage) -> StockTotals:
    held = [p for p in positions(storage) if p.instrument.currency == "EUR"]
    eur_ids = {i.id for i in list_instruments(storage, "EUR")}
    invested = sum(p.avg_cost_cents * p.qty for p in held)
    without_price = [p.instrument.ticker for p in held if p.current_price_cents is None]
    # A total that leaves some stocks out would look like a loss.
    value = None if without_price else sum((p.current_price_cents or 0) * p.qty for p in held)
    return StockTotals(
        invested_cents=invested,
        value_cents=value,
        unrealized_cents=None if value is None else value - invested,
        realized_cents=sum(
            t.realized_cents or 0 for t in storage.trades.all() if t.instrument_id in eur_ids
        ),
        tickers_without_price=without_price,
    )


def position_for_instrument(instrument_id: int, storage: Storage) -> Position | None:
    return next((p for p in positions(storage) if p.instrument.id == instrument_id), None)


def refuse_repeated_operation(
    data: TradeCreate | UsdEventCreate, recorded: Iterable[Trade | UsdEvent]
) -> None:
    """For programs, which may try again when an answer is lost."""
    same = ("instrument_id", "date", "kind", "qty")
    for operation in recorded:
        if all(getattr(operation, name) == getattr(data, name) for name in same):
            raise DomainError(
                f"There is already one with this date, type, stock and quantity: {operation.id}"
            )


def record_trade(data: TradeCreate, storage: Storage, refuse_repeated: bool = False) -> Trade:
    require_instrument(data.instrument_id, storage)
    if refuse_repeated:
        refuse_repeated_operation(data, storage.trades.for_instrument(data.instrument_id))
    trade = Trade(**data.model_dump())

    if data.kind == "sell":
        held, avg_cost_cents = _holding(storage.trades.for_instrument(data.instrument_id))
        if data.qty > held:
            raise DomainError(f"Cannot sell {data.qty} shares; only {held} available")
        realized = (data.price_cents - avg_cost_cents) * data.qty - data.order_cost_cents
        trade.realized_cents = realized
        trade.tax_reserved_cents = max(0, int(Decimal(realized) * pfu_rate(storage)))

    return storage.trades.save(trade)


def list_trades(instrument_id: int, storage: Storage) -> list[Trade]:
    """Newest first."""
    return storage.trades.for_instrument(instrument_id)[::-1]


def list_all_trades(storage: Storage) -> list[Trade]:
    """Of every instrument, newest first."""
    return sorted(storage.trades.all(), key=lambda t: (t.date, t.id), reverse=True)


def delete_trade(trade_id: int, storage: Storage) -> None:
    if storage.trades.get(trade_id) is None:
        raise NotFoundError(f"Trade {trade_id} not found")
    storage.trades.delete(trade_id)


def instrument_detail(ticker: str, storage: Storage) -> InstrumentDetail:
    instrument = get_instrument_by_ticker(ticker, storage)
    if instrument is None:
        raise NotFoundError(f"Instrument '{ticker}' not found")
    return InstrumentDetail(
        instrument=instrument,
        position=position_for_instrument(instrument.id, storage),
        trades=list_trades(instrument.id, storage),
    )
