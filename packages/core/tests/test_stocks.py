import pytest

from patrimonio_core.models import Instrument, Setting, Trade
from patrimonio_core.schemas import InstrumentCreate, TradeCreate
from patrimonio_core.services.stocks import (
    create_instrument,
    current_price,
    delete_trade,
    eur_totals,
    get_instrument_by_ticker,
    gross_cents,
    list_all_trades,
    net_cents,
    position_for_instrument,
    positions,
    record_trade,
    update_price,
)
from patrimonio_core.storage import Storage


def _make_instrument(storage: Storage, ticker: str = "FDJ", currency: str = "EUR") -> Instrument:
    inst = Instrument(ticker=ticker, name=ticker, currency=currency)
    return storage.instruments.save(inst)


@pytest.mark.unit
def test_weighted_average_cost_single_buy(storage: Storage) -> None:
    inst = _make_instrument(storage)
    data = TradeCreate(
        instrument_id=inst.id,
        kind="buy",
        date="2024-01-10",
        qty=10,
        price_cents=2000,  # €20.00 per share
        order_cost_cents=500,  # €5.00 commission
    )
    record_trade(data, storage)
    pos_list = positions(storage)
    assert len(pos_list) == 1
    pos = pos_list[0]
    # avg = (10*2000 + 500) / 10 = 20500 / 10 = 2050
    assert pos.avg_cost_cents == 2050
    assert pos.qty == 10


@pytest.mark.unit
def test_weighted_average_cost_multiple_buys(storage: Storage) -> None:
    inst = _make_instrument(storage, "FDJ2")
    # Buy 10 @ €20
    record_trade(
        TradeCreate(
            instrument_id=inst.id,
            kind="buy",
            date="2024-01-10",
            qty=10,
            price_cents=2000,
            order_cost_cents=0,
        ),
        storage,
    )
    # Buy 10 @ €30
    record_trade(
        TradeCreate(
            instrument_id=inst.id,
            kind="buy",
            date="2024-01-15",
            qty=10,
            price_cents=3000,
            order_cost_cents=0,
        ),
        storage,
    )

    pos_list = positions(storage)
    pos = next(p for p in pos_list if p.instrument.ticker == "FDJ2")
    # avg = (10*2000 + 10*3000) / 20 = 50000 / 20 = 2500
    assert pos.avg_cost_cents == 2500
    assert pos.qty == 20


@pytest.mark.unit
def test_realized_gain_on_sell(storage: Storage) -> None:
    inst = _make_instrument(storage, "FDJ3")
    # Buy 10 @ €20
    record_trade(
        TradeCreate(
            instrument_id=inst.id,
            kind="buy",
            date="2024-01-10",
            qty=10,
            price_cents=2000,
            order_cost_cents=0,
        ),
        storage,
    )

    # Sell 5 @ €30 (gain per share = 30 - 20 = €10)
    trade = record_trade(
        TradeCreate(
            instrument_id=inst.id,
            kind="sell",
            date="2024-01-20",
            qty=5,
            price_cents=3000,
            order_cost_cents=0,
        ),
        storage,
    )

    # realized = (3000 - 2000) * 5 = 5000 = €50.00
    assert trade.realized_cents == 5000


@pytest.mark.unit
def test_pfu_reserve_on_positive_gain(storage: Storage) -> None:
    """PFU (30%) is reserved on positive realized gains."""
    # Set PFU to 0.30
    setting = Setting(key="pfu", value="0.30")
    setting = storage.settings.save(setting)

    inst = _make_instrument(storage, "FDJ4")
    record_trade(
        TradeCreate(
            instrument_id=inst.id,
            kind="buy",
            date="2024-01-10",
            qty=10,
            price_cents=1000,
            order_cost_cents=0,
        ),
        storage,
    )

    # Sell all 10 @ €20 — realized = (2000 - 1000) * 10 = 10000
    trade = record_trade(
        TradeCreate(
            instrument_id=inst.id,
            kind="sell",
            date="2024-01-20",
            qty=10,
            price_cents=2000,
            order_cost_cents=0,
        ),
        storage,
    )

    assert trade.realized_cents == 10000
    # tax = 10000 * 0.30 = 3000
    assert trade.tax_reserved_cents == 3000


@pytest.mark.unit
def test_no_pfu_on_loss(storage: Storage) -> None:
    """No PFU reserved when selling at a loss."""
    setting = Setting(key="pfu", value="0.30")
    setting = storage.settings.save(setting)

    inst = _make_instrument(storage, "FDJ5")
    record_trade(
        TradeCreate(
            instrument_id=inst.id,
            kind="buy",
            date="2024-01-10",
            qty=10,
            price_cents=3000,
            order_cost_cents=0,
        ),
        storage,
    )

    trade = record_trade(
        TradeCreate(
            instrument_id=inst.id,
            kind="sell",
            date="2024-01-20",
            qty=10,
            price_cents=2000,
            order_cost_cents=0,
        ),
        storage,
    )

    assert trade.realized_cents is not None and trade.realized_cents < 0
    assert trade.tax_reserved_cents == 0


@pytest.mark.unit
def test_partial_sell_leaves_remaining_position(storage: Storage) -> None:
    inst = _make_instrument(storage, "FDJ6")
    record_trade(
        TradeCreate(
            instrument_id=inst.id,
            kind="buy",
            date="2024-01-10",
            qty=20,
            price_cents=1000,
            order_cost_cents=0,
        ),
        storage,
    )
    record_trade(
        TradeCreate(
            instrument_id=inst.id,
            kind="sell",
            date="2024-01-20",
            qty=8,
            price_cents=1500,
            order_cost_cents=0,
        ),
        storage,
    )

    pos_list = positions(storage)
    pos = next((p for p in pos_list if p.instrument.ticker == "FDJ6"), None)
    assert pos is not None
    assert pos.qty == 12


@pytest.mark.unit
def test_update_price_creates_price_row(storage: Storage) -> None:
    inst = _make_instrument(storage, "FDJ7")
    price = update_price(inst.id, 5000, storage)
    assert price.price_cents == 5000
    assert current_price(inst.id, storage) == 5000


@pytest.mark.unit
def test_update_price_twice_same_day_updates_existing_row(storage: Storage) -> None:
    inst = _make_instrument(storage, "FDJ8")
    update_price(inst.id, 5000, storage)
    update_price(inst.id, 6000, storage)
    assert current_price(inst.id, storage) == 6000


@pytest.mark.unit
def test_update_price_unknown_instrument_raises(storage: Storage) -> None:
    with pytest.raises(ValueError, match="not found"):
        update_price(9999, 1000, storage)


@pytest.mark.unit
def test_get_instrument_by_ticker(storage: Storage) -> None:
    inst = _make_instrument(storage, "FDJ9")
    found = get_instrument_by_ticker("FDJ9", storage)
    assert found is not None
    assert found.id == inst.id
    assert get_instrument_by_ticker("MISSING", storage) is None


@pytest.mark.unit
def test_position_for_instrument(storage: Storage) -> None:
    inst = _make_instrument(storage, "FDJ10")
    record_trade(
        TradeCreate(
            instrument_id=inst.id,
            kind="buy",
            date="2024-01-10",
            qty=10,
            price_cents=2000,
            order_cost_cents=0,
        ),
        storage,
    )
    pos = position_for_instrument(inst.id, storage)
    assert pos is not None
    assert pos.qty == 10


@pytest.mark.unit
def test_position_for_instrument_none_without_trades(storage: Storage) -> None:
    inst = _make_instrument(storage, "FDJ11")
    assert position_for_instrument(inst.id, storage) is None


@pytest.mark.unit
def test_delete_trade_removes_position(storage: Storage) -> None:
    inst = _make_instrument(storage, "FDJ12")
    trade = record_trade(
        TradeCreate(
            instrument_id=inst.id,
            kind="buy",
            date="2024-01-10",
            qty=10,
            price_cents=2000,
            order_cost_cents=0,
        ),
        storage,
    )
    delete_trade(trade.id, storage)
    assert position_for_instrument(inst.id, storage) is None


@pytest.mark.unit
def test_delete_trade_unknown_raises(storage: Storage) -> None:
    with pytest.raises(ValueError, match="not found"):
        delete_trade(9999, storage)


@pytest.mark.unit
def test_all_trades_are_listed_newest_first(storage: Storage) -> None:
    first, second = _make_instrument(storage, "A"), _make_instrument(storage, "B")
    for instrument, date in ((first, "2024-02-01"), (second, "2024-03-01"), (first, "2024-01-01")):
        data = TradeCreate(
            instrument_id=instrument.id, kind="buy", date=date, qty=1, price_cents=100
        )
        record_trade(data, storage)
    assert [(t.instrument_id, t.date) for t in list_all_trades(storage)] == [
        (second.id, "2024-03-01"),
        (first.id, "2024-02-01"),
        (first.id, "2024-01-01"),
    ]


@pytest.mark.unit
def test_tickers_are_unique_and_in_capital_letters(storage: Storage) -> None:
    assert create_instrument(InstrumentCreate(ticker=" brk.b "), storage).ticker == "BRK.B"
    with pytest.raises(ValueError, match="already exists"):
        create_instrument(InstrumentCreate(ticker="BRK.B", currency="USD"), storage)
    for bad in ("", "A B", "A/B"):
        with pytest.raises(ValueError, match="ticker must have"):
            InstrumentCreate(ticker=bad)


@pytest.mark.unit
@pytest.mark.parametrize(("kind", "net"), [("buy", 6_100), ("sell", 5_900)])
def test_costs_are_added_to_purchases_and_taken_from_sales(kind: str, net: int) -> None:
    trade = Trade(
        instrument_id=1,
        kind=kind,
        date="2024-01-01",
        qty=3,
        price_cents=2_000,
        order_cost_cents=100,
    )
    assert (gross_cents(trade), net_cents(trade)) == (6_000, net)


@pytest.mark.unit
def test_a_position_without_a_price_has_no_gain(storage: Storage) -> None:
    inst = _make_instrument(storage)
    data = TradeCreate(
        instrument_id=inst.id, kind="buy", date="2024-01-01", qty=10, price_cents=2_000
    )
    record_trade(data, storage)
    [position] = positions(storage)
    assert (position.current_price_cents, position.unrealized_cents) == (None, None)
    update_price(inst.id, 0, storage)  # a stock can become worthless
    [position] = positions(storage)
    assert (position.current_price_cents, position.unrealized_cents) == (0, -20_000)


@pytest.mark.unit
def test_totals_of_stocks_in_euros(storage: Storage) -> None:
    empty = eur_totals(storage)
    assert (empty.invested_cents, empty.value_cents, empty.unrealized_cents) == (0, 0, 0)

    def trade(instrument: Instrument, kind: str, qty: int, price_cents: int) -> None:
        data = TradeCreate(
            instrument_id=instrument.id,
            kind=kind,
            date="2024-01-01",
            qty=qty,
            price_cents=price_cents,
        )
        record_trade(data, storage)

    held, sold = _make_instrument(storage, "HELD"), _make_instrument(storage, "SOLD")
    dollars = _make_instrument(storage, "USA", currency="USD")
    trade(held, "buy", 10, 2_000)
    trade(sold, "buy", 5, 1_000)
    trade(sold, "sell", 5, 1_300)
    trade(dollars, "buy", 1, 9_900)
    totals = eur_totals(storage)
    assert (totals.invested_cents, totals.realized_cents) == (20_000, 1_500)
    assert (totals.value_cents, totals.unrealized_cents) == (None, None)
    assert totals.tickers_without_price == ["HELD"]

    update_price(held.id, 1_800, storage)
    totals = eur_totals(storage)
    assert (totals.value_cents, totals.unrealized_cents) == (18_000, -2_000)
    assert totals.tickers_without_price == []
