import pytest
from fastapi.testclient import TestClient

from patrimonio_core.models import Account
from patrimonio_core.money import fmt_eur
from patrimonio_core.schemas import AccountCreate
from patrimonio_core.services.accounts import create_account
from patrimonio_core.storage import Storage


def _seed_account(storage: Storage, code: str = "AV-TEST") -> Account:
    return create_account(
        AccountCreate(code=code, name=code, tier="deferred", opening_date="2024-01-01"),
        storage,
    )


@pytest.mark.integration
def test_account_detail_shows_valuation_section(client: TestClient, storage: Storage) -> None:
    _seed_account(storage)
    response = client.get("/accounts/AV-TEST")
    assert response.status_code == 200
    assert "account-valuations" in response.text


@pytest.mark.integration
def test_record_valuation(client: TestClient, storage: Storage) -> None:
    acc = _seed_account(storage)
    response = client.post(
        f"/accounts/{acc.id}/valuations",
        data={"period": "2024-01", "balance_str": "1234,56"},
    )
    assert response.status_code == 200
    assert fmt_eur(123_456) in response.text


@pytest.mark.integration
def test_record_valuation_updates_current_balance(client: TestClient, storage: Storage) -> None:
    from patrimonio_core.services.balances import balance

    acc = _seed_account(storage)
    client.post(
        f"/accounts/{acc.id}/valuations",
        data={"period": "2024-01", "balance_str": "500,00"},
    )
    assert balance(acc.id, storage) == 50_000


@pytest.mark.integration
def test_record_valuation_upsert_same_period(client: TestClient, storage: Storage) -> None:
    from patrimonio_core.services.valuations import list_valuations

    acc = _seed_account(storage)
    client.post(
        f"/accounts/{acc.id}/valuations", data={"period": "2024-01", "balance_str": "100,00"}
    )
    client.post(
        f"/accounts/{acc.id}/valuations", data={"period": "2024-01", "balance_str": "200,00"}
    )
    rows = list_valuations(acc.id, storage)
    assert len(rows) == 1
    assert rows[0].balance_cents == 20_000


@pytest.mark.integration
def test_record_valuation_invalid_amount_shows_error(client: TestClient, storage: Storage) -> None:
    acc = _seed_account(storage)
    response = client.post(
        f"/accounts/{acc.id}/valuations",
        data={"period": "2024-01", "balance_str": "not-a-number"},
    )
    assert response.status_code == 200
    assert "Valor inválido" in response.text or "Invalid value" in response.text


@pytest.mark.integration
def test_delete_valuation(client: TestClient, storage: Storage) -> None:
    from patrimonio_core.services.valuations import list_valuations

    acc = _seed_account(storage)
    client.post(
        f"/accounts/{acc.id}/valuations", data={"period": "2024-01", "balance_str": "100,00"}
    )
    response = client.request("DELETE", f"/accounts/{acc.id}/valuations/2024-01")
    assert response.status_code == 200
    assert list_valuations(acc.id, storage) == []
