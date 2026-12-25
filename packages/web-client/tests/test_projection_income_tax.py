import pytest
from fastapi.testclient import TestClient

from patrimonio_core.models import Account, Person, TaxBracket
from patrimonio_core.schemas import AccountCreate
from patrimonio_core.services.accounts import create_account
from patrimonio_core.services.income_tax import seed_default_brackets
from patrimonio_core.storage import Storage


def _seed_account(storage: Storage, code: str, opening: int = 100_000) -> Account:
    return create_account(
        AccountCreate(
            code=code,
            name=code,
            tier="immediate",
            opening_cents=opening,
            opening_date="2024-01-01",
        ),
        storage,
    )


@pytest.mark.integration
def test_projection_page_empty(client: TestClient) -> None:
    response = client.get("/projection")
    assert response.status_code == 200


@pytest.mark.integration
def test_projection_page_with_accounts(client: TestClient, storage: Storage) -> None:
    _seed_account(storage, "PROJ1", opening=500_000)
    response = client.get("/projection")
    assert response.status_code == 200
    assert "PROJ1" not in response.text  # account codes aren't on this page
    assert "immediate" in response.text


@pytest.mark.integration
def test_projection_months_param(client: TestClient, storage: Storage) -> None:
    _seed_account(storage, "PROJ2")
    response = client.get("/projection?months=12")
    assert response.status_code == 200


@pytest.mark.integration
def test_brackets_are_shown_in_the_settings(client: TestClient) -> None:
    tax_page = client.get("/income-tax").text
    assert 'href="/settings#taxes"' in tax_page
    assert "11294 €" not in tax_page
    # None are stored yet: the default ones are used.
    assert "11294 €" in client.get("/settings").text


@pytest.mark.integration
def test_income_tax_page_with_people(client: TestClient, storage: Storage) -> None:
    seed_default_brackets(storage)
    p = Person(
        name="Daniel",
        gross_cents=400_000,
        net_before_taxes_cents=320_000,
        net_taxable_cents=320_000,
        net_taxable_avg_cents=320_000,
        withholding_rate=0.125,
    )
    p = storage.people.save(p)
    response = client.get("/income-tax")
    assert response.status_code == 200
    assert "Daniel" in response.text


@pytest.mark.integration
def test_restoring_the_brackets_updates_their_table(client: TestClient, storage: Storage) -> None:
    storage.tax_brackets.save(TaxBracket(lower_cents=0, upper_cents=777_700, rate=0.05))
    assert "7777 €" in client.get("/settings").text
    response = client.post("/settings/tax-brackets/reset")
    assert response.status_code == 200
    assert 'id="tax-brackets"' in response.text
    assert "11294 €" in response.text
    assert "7777 €" not in response.text
