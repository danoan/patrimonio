import re

import pytest
from fastapi.testclient import TestClient

from patrimonio_core.models import Instrument, UsdEvent
from patrimonio_core.schemas import TradeCreate
from patrimonio_core.services.stocks import record_trade
from patrimonio_core.storage import Storage
from patrimonio_web_client.i18n import translate


def _seed_instrument(storage: Storage, ticker: str = "FDJ") -> Instrument:
    inst = Instrument(ticker=ticker, name=ticker, currency="EUR")
    return storage.instruments.save(inst)


def _seed_trade(storage: Storage, instrument_id: int, qty: int = 10, price_cents: int = 2000):
    return record_trade(
        TradeCreate(
            instrument_id=instrument_id,
            kind="buy",
            date="2024-01-10",
            qty=qty,
            price_cents=price_cents,
            order_cost_cents=0,
        ),
        storage,
    )


@pytest.mark.integration
def test_price_field_edit_widget_get(client: TestClient, storage: Storage) -> None:
    inst = _seed_instrument(storage, "ACP1")
    response = client.get(f"/stocks/instruments/{inst.id}/price/edit")
    assert response.status_code == 200
    assert 'name="value"' in response.text


@pytest.mark.integration
def test_price_field_edit_widget_unknown_instrument(client: TestClient) -> None:
    response = client.get("/stocks/instruments/9999/price/edit")
    assert response.status_code == 404


@pytest.mark.integration
def test_price_field_patch_valid(client: TestClient, storage: Storage) -> None:
    inst = _seed_instrument(storage, "ACP2")
    _seed_trade(storage, inst.id)
    response = client.patch(f"/stocks/instruments/{inst.id}/price", data={"value": "45,50"})
    assert response.status_code == 200
    assert 'id="positions"' in response.text
    assert "45,50" in response.text


@pytest.mark.integration
def test_price_field_patch_invalid(client: TestClient, storage: Storage) -> None:
    inst = _seed_instrument(storage, "ACP3")
    response = client.patch(f"/stocks/instruments/{inst.id}/price", data={"value": "abc"})
    assert response.status_code == 200
    assert response.headers["HX-Retarget"] == "closest td"


@pytest.mark.integration
def test_stock_detail_page(client: TestClient, storage: Storage) -> None:
    inst = _seed_instrument(storage, "ACP4")
    _seed_trade(storage, inst.id)
    response = client.get(f"/stocks/{inst.ticker}")
    assert response.status_code == 200
    assert "ACP4" in response.text
    assert "2024-01-10" in response.text


@pytest.mark.integration
def test_stock_detail_page_unknown_ticker(client: TestClient) -> None:
    response = client.get("/stocks/UNKNOWN")
    assert response.status_code == 404


@pytest.mark.integration
def test_delete_trade(client: TestClient, storage: Storage) -> None:
    inst = _seed_instrument(storage, "ACP5")
    trade = _seed_trade(storage, inst.id)
    response = client.delete(f"/stocks/{inst.ticker}/trades/{trade.id}")
    assert response.status_code == 200
    assert 'id="instrument-detail"' in response.text
    assert "2024-01-10" not in response.text


@pytest.mark.integration
def test_delete_trade_unknown_ticker(client: TestClient) -> None:
    response = client.delete("/stocks/UNKNOWN/trades/1")
    assert response.status_code == 404


def _trade(**changes: object) -> dict[str, object]:
    trade = {"date": "2024-05-02", "kind": "buy", "ticker": "NEW", "qty": 10, "price_str": "20,00"}
    return {**trade, "order_cost_str": "1,00", **changes}


def _event(**changes: object) -> dict[str, object]:
    event = {"date": "2024-05-02", "kind": "sale", "ticker": "SOUN", "qty": 3, "fx_str": "0.92"}
    return {**event, "gross_str": "1000,00", "net_str": "600,00", **changes}


def _plain(text: str) -> str:
    return text.replace("\xa0", " ").replace("\u202f", " ")


@pytest.mark.integration
def test_a_new_trade_updates_both_tables(client: TestClient, storage: Storage) -> None:
    _seed_instrument(storage, "OTHER")
    client.post("/stocks/trades", data=_trade())
    sale = _trade(date="2024-06-03", kind="sell", ticker="new ", qty=4, price_str="30,00")
    response = client.post("/stocks/trades", data=sale)
    assert response.status_code == 200
    positions, trades = _plain(response.text).split('id="trades"')
    assert '<td class="num">6</td>' in positions
    assert trades.index("2024-06-03") < trades.index("2024-05-02")
    # 4 × (30,00 − 20,10) − 1,00: the cost of the purchase is part of the average cost.
    for amount in ("38,60 €", "120,00 €", "119,00 €", "200,00 €", "201,00 €"):
        assert amount in trades
    assert '<option value="OTHER">' in trades
    assert [i.ticker for i in storage.instruments.all()] == ["OTHER", "NEW"]


@pytest.mark.integration
def test_a_new_usd_event_is_shown_in_the_table(client: TestClient, storage: Storage) -> None:
    response = client.post("/stocks-usd/events", data=_event())
    assert response.status_code == 200
    table = _plain(response.text).split('id="usd-events"')[1]
    for shown in ("SOUN", "$333.33", "$1,000.00", "$400.00", "$600.00", "552,00 €"):
        assert shown in table
    assert [(i.ticker, i.currency) for i in storage.instruments.all()] == [("SOUN", "USD")]


@pytest.mark.integration
@pytest.mark.parametrize(
    ("url", "form", "key"),
    [
        ("/stocks/trades", _trade(ticker="SOUN"), "stocks.other_currency"),
        ("/stocks-usd/events", _event(ticker="FDJ"), "stocks.other_currency"),
        ("/stocks/trades", _trade(kind="sell"), "stocks.none_held"),
        ("/stocks/trades", _trade(ticker=" "), "common.invalid_value"),
        ("/stocks/trades", _trade(price_str="abc"), "common.invalid_value"),
        ("/stocks-usd/events", _event(gross_str="abc"), "common.invalid_value"),
    ],
)
def test_a_refused_entry_creates_no_ticker(
    client: TestClient, storage: Storage, url: str, form: dict[str, object], key: str
) -> None:
    _seed_instrument(storage, "FDJ")
    storage.instruments.save(Instrument(ticker="SOUN", currency="USD"))
    response = client.post(url, data=form)
    assert (response.status_code, response.text) == (422, translate("pt-BR", key))
    assert len(storage.instruments.all()) == 2
    assert storage.trades.all() == storage.usd_events.all() == []


@pytest.mark.integration
def test_an_older_event_can_be_completed(client: TestClient, storage: Storage) -> None:
    event = storage.usd_events.save(
        UsdEvent(
            date="2024-01-01",
            kind="vesting",
            gross_usd_cents=100_000,
            net_usd_cents=60_000,
            fx_eur_per_usd=0.9,
        )
    )
    url = f"/stocks-usd/events/{event.id}/field"
    assert client.get("/stocks").text.count("—</td>") >= 2
    assert 'value=""' in client.get(f"{url}/ticker/edit").text
    assert 'value=""' in client.get(f"{url}/qty/edit").text
    assert "SOUN" in client.patch(f"{url}/ticker", data={"value": "soun"}).text
    assert "$100.00" in client.patch(f"{url}/qty", data={"value": "10"}).text
    assert 'value="SOUN"' in client.get(f"{url}/ticker/edit").text
    for bad in ("0", "1,5", ""):
        assert client.patch(f"{url}/qty", data={"value": bad}).headers["X-Rejected"] == "true"
    _seed_instrument(storage, "FDJ")
    refused = client.patch(f"{url}/ticker", data={"value": "FDJ"})
    assert translate("pt-BR", "stocks.other_currency") in refused.text


@pytest.mark.integration
@pytest.mark.parametrize("name", ["qty", "fx_str"])
def test_quantities_and_rates_are_not_formatted_as_amounts(client: TestClient, name: str) -> None:
    """On leaving an input of class num-input, the page writes it with two decimals."""
    page = client.get("/stocks").text
    assert "num-input" not in page.split(f'name="{name}"')[1].split(">")[0]


@pytest.mark.integration
def test_a_position_without_a_price_shows_no_value_or_gain(
    client: TestClient, storage: Storage
) -> None:
    page = client.post("/stocks/trades", data=_trade()).text
    row = page.split('id="positions"')[1].split("</table>")[0].split("<tbody>")[1]
    assert row.count("—</td>") == 3  # price, value and gain
    assert "neg" not in row
    inst = storage.instruments.all()[0]
    assert 'value=""' in client.get(f"/stocks/instruments/{inst.id}/price/edit").text
    cards = client.get("/stocks/NEW").text.split("<table>")[0]
    assert cards.count("—</div>") == 2

    priced = client.patch(f"/stocks/instruments/{inst.id}/price", data={"value": "25,00"}).text
    assert "49,00" in priced  # 10 × (25,00 − 20,10)


@pytest.mark.integration
def test_cards_of_the_stocks_in_euros(client: TestClient, storage: Storage) -> None:
    def cards(page: str) -> list[str]:
        section = page.split('id="eur-section"')[1].split('id="positions"')[0]
        return re.findall(r'kpi-card__value ?(?:pos|neg)?">\s*([^<]*?)\s*<', _plain(section))

    page = client.post("/stocks/trades", data=_trade()).text
    assert cards(page) == ["201,00 €", "—", "—", "0,00 €"]
    assert page.count("Sem preço: NEW") == 2
    inst = storage.instruments.all()[0]
    # Changing a price updates the cards too.
    page = client.patch(f"/stocks/instruments/{inst.id}/price", data={"value": "25,00"}).text
    assert cards(page) == ["201,00 €", "250,00 €", "49,00 €", "0,00 €"]
    assert "Sem preço" not in page
    sale = _trade(kind="sell", date="2024-06-01", price_str="30,00")
    assert cards(client.post("/stocks/trades", data=sale).text) == [
        "0,00 €",
        "0,00 €",
        "0,00 €",
        "98,00 €",
    ]
