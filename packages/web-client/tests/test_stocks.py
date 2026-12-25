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
