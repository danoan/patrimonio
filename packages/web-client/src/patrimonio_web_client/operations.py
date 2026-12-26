"""Trades in euros and events in dollars, as rows of tables with the same columns."""

from dataclasses import dataclass

from patrimonio_core.models import Trade, UsdEvent
from patrimonio_core.schemas import InstrumentCreate
from patrimonio_core.services.stocks import gross_cents, net_cents
from patrimonio_core.services.usd import euro_net_cents, price_cents, withholding_cents
from patrimonio_web_client.api import ApiClient
from patrimonio_web_client.forms import InvalidInputError


@dataclass(frozen=True)
class TradeRow:
    trade: Trade
    ticker: str
    gross_cents: int
    net_cents: int


@dataclass(frozen=True)
class EventRow:
    event: UsdEvent
    ticker: str | None
    price_cents: int | None
    withholding_cents: int
    euro_net_cents: int


def trade_row(trade: Trade, ticker: str) -> TradeRow:
    return TradeRow(trade, ticker, gross_cents(trade), net_cents(trade))


def event_row(event: UsdEvent, tickers: dict[int, str]) -> EventRow:
    return EventRow(
        event=event,
        ticker=None if event.instrument_id is None else tickers[event.instrument_id],
        price_cents=price_cents(event),
        withholding_cents=withholding_cents(event),
        euro_net_cents=euro_net_cents(event),
    )


def instrument_id_for(ticker: str, currency: str, api: ApiClient, may_create: bool = True) -> int:
    """The instrument with the ticker typed, created if there is none."""
    typed = ticker.strip().upper()
    if not typed:
        raise InvalidInputError(ticker)
    found = next((i for i in api.instruments() if i.ticker.upper() == typed), None)
    if found is None:
        if not may_create:
            raise InvalidInputError(ticker, "stocks.none_held")
        return api.create_instrument(InstrumentCreate(ticker=typed, currency=currency)).id
    if found.currency != currency:
        raise InvalidInputError(ticker, "stocks.other_currency")
    return found.id
