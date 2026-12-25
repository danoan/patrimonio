"""Smoke tests for pages and partials that lack coverage."""

import pytest
from fastapi.testclient import TestClient

from patrimonio_core.models import Account, Person
from patrimonio_core.schemas import AccountCreate, TxnCreate
from patrimonio_core.services.accounts import create_account
from patrimonio_core.services.ledger import create_txn
from patrimonio_core.storage import Storage


def _seed_account(storage: Storage, code: str, tier: str = "immediate") -> Account:
    return create_account(
        AccountCreate(code=code, name=code, tier=tier, opening_date="2024-01-01"),
        storage,
    )


@pytest.mark.integration
def test_overview_page(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert "patrimônio" in response.text.lower()


@pytest.mark.integration
def test_overview_chart_placeholder_when_no_txns(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert "<svg" not in response.text
    assert "Histórico disponível após lançamentos" in response.text


@pytest.mark.integration
def test_overview_chart_renders_with_multi_month_history(
    client: TestClient, storage: Storage
) -> None:
    acc = _seed_account(storage, "OV-CHART")
    create_txn(
        TxnCreate(date="2024-01-15", to_account=acc.id, amount_cents=10_000),
        storage,
    )
    response = client.get("/")
    assert response.status_code == 200
    assert "<svg" in response.text
    assert "2024-01" in response.text


@pytest.mark.integration
def test_overview_kpis_partial(client: TestClient) -> None:
    response = client.get("/partials/kpis")
    assert response.status_code == 200
    assert "immediate" in response.text


@pytest.mark.integration
def test_accounts_page(client: TestClient, storage: Storage) -> None:
    _seed_account(storage, "CONTAS-TEST")
    response = client.get("/accounts")
    assert response.status_code == 200
    assert "CONTAS-TEST" in response.text


@pytest.mark.integration
def test_account_detail_page(client: TestClient, storage: Storage) -> None:
    _seed_account(storage, "DETAIL-ACC")
    response = client.get("/accounts/DETAIL-ACC")
    assert response.status_code == 200
    assert "DETAIL-ACC" in response.text


@pytest.mark.integration
def test_account_detail_not_found(client: TestClient) -> None:
    response = client.get("/accounts/DOESNOTEXIST")
    assert response.status_code == 404


@pytest.mark.integration
def test_division_page(client: TestClient, storage: Storage) -> None:
    response = client.get("/division")
    assert response.status_code == 200


@pytest.mark.integration
def test_division_with_people(client: TestClient, storage: Storage) -> None:
    p = Person(
        name="Daniel",
        gross_cents=400000,
        net_before_taxes_cents=320000,
        net_taxable_cents=320000,
        net_taxable_avg_cents=320000,
        withholding_rate=0.2,
    )
    p = storage.people.save(p)
    response = client.get("/division")
    assert response.status_code == 200
    assert "Daniel" in response.text


@pytest.mark.integration
def test_division_date_range_params(client: TestClient) -> None:
    response = client.get("/division", params={"start": "2024-03-20", "end": "2024-04-05"})
    assert response.status_code == 200
    assert 'value="2024-03-20"' in response.text
    assert 'value="2024-04-05"' in response.text


@pytest.mark.integration
def test_division_invalid_dates_fall_back_to_month(client: TestClient) -> None:
    from patrimonio_core.services.division import month_range

    response = client.get("/division", params={"start": "garbage", "end": ""})
    assert response.status_code == 200
    assert f'value="{month_range()[0].isoformat()}"' in response.text


@pytest.mark.integration
def test_stocks_page(client: TestClient) -> None:
    response = client.get("/stocks")
    assert response.status_code == 200


@pytest.mark.integration
def test_stocks_usd_page(client: TestClient) -> None:
    response = client.get("/stocks-usd")
    assert response.status_code == 200


@pytest.mark.integration
def test_config_page(client: TestClient) -> None:
    response = client.get("/settings")
    assert response.status_code == 200
    assert "PFU" in response.text


@pytest.mark.integration
def test_create_person_via_config(client: TestClient) -> None:
    response = client.post(
        "/settings/people",
        data={
            "name": "Sofia",
            "gross_str": "3000.00",
            "net_before_taxes_str": "2400.00",
            "net_taxable_str": "2400.00",
            "net_taxable_avg_str": "2400.00",
            "withholding_str": "16,67",
        },
    )
    assert response.status_code == 200
    assert "Sofia" in response.text


@pytest.mark.integration
def test_rename_account_via_accounts(client: TestClient, storage: Storage) -> None:
    acc = _seed_account(storage, "RENAME-ACC")
    response = client.patch(
        f"/accounts/{acc.id}/field/name",
        data={"value": "Renamed Account"},
    )
    assert response.status_code == 200
    assert "Renamed Account" in response.text


@pytest.mark.integration
def test_delete_transaction_from_statement(client: TestClient, storage: Storage) -> None:
    acc = _seed_account(storage, "DEL-EXT")
    txn = create_txn(
        TxnCreate(date="2024-01-01", to_account=acc.id, amount_cents=1000, comment="Remove-me"),
        storage,
    )
    response = client.request("DELETE", f"/accounts/{acc.id}/transactions/{txn.id}")
    assert response.status_code == 200
    assert "Remove-me" not in response.text
    assert 'hx-swap-oob="true"' in response.text

    detail = client.get(f"/accounts/{acc.code}")
    assert "Remove-me" not in detail.text


@pytest.mark.integration
def test_update_pfu(client: TestClient) -> None:
    response = client.post("/settings/pfu", data={"pfu": "0.28"})
    assert response.status_code == 200
    assert "0.28" in response.text


@pytest.mark.integration
def test_update_fixed_expense_tag(client: TestClient) -> None:
    response = client.post("/settings/fixed-expense-tag", data={"tag": "home"})
    assert response.status_code == 200
    assert "home" in response.text
    assert 'id="fixed-expense-tag-val"' in response.text


@pytest.mark.integration
def test_config_page_lists_rule_tags(client: TestClient, storage: Storage) -> None:
    from patrimonio_core.models import RecurringRule

    storage.recurring_rules.save(
        RecurringRule(kind="fixed", description="Rent", amount_cents=1000, tags="home")
    )
    response = client.get("/settings")
    assert response.status_code == 200
    assert "home" in response.text
