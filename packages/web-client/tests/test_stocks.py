import pytest
from fastapi.testclient import TestClient

from patrimonio_core.models import Instrument
from patrimonio_core.schemas import TradeCreate
from patrimonio_core.services.stocks import record_trade
from patrimonio_core.storage import Storage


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


@pytest.mark.integration
def test_a_new_trade_updates_both_tables(client: TestClient, storage: Storage) -> None:
    inst = _seed_instrument(storage, "NEW")
    _seed_instrument(storage, "OTHER")
    trade = {"instrument_id": inst.id, "date": "2024-05-02", "order_cost_str": "1,00"}
    client.post("/stocks/trades", data={**trade, "kind": "buy", "qty": 10, "price_str": "20,00"})
    response = client.post(
        "/stocks/trades",
        data={**trade, "date": "2024-06-03", "kind": "sell", "qty": 4, "price_str": "30,00"},
    )
    assert response.status_code == 200
    positions, trades = response.text.split('id="trades"')
    assert '<td class="num">6</td>' in positions
    assert trades.index("2024-06-03") < trades.index("2024-05-02")
    # 4 × (30,00 − 20,10) − 1,00: the cost of the purchase is part of the average cost.
    assert "38,60" in trades
    assert '<option value="2">OTHER</option>' in trades


@pytest.mark.integration
@pytest.mark.parametrize("name", ["qty", "fx_str"])
def test_quantities_and_rates_are_not_formatted_as_amounts(client: TestClient, name: str) -> None:
    """On leaving an input of class num-input, the page writes it with two decimals."""
    page = client.get("/stocks").text
    assert "num-input" not in page.split(f'name="{name}"')[1].split(">")[0]
