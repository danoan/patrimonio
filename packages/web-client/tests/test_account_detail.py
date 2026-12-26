from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from patrimonio_core.models import Account
from patrimonio_core.money import fmt_eur
from patrimonio_core.schemas import AccountCreate
from patrimonio_core.services.accounts import create_account
from patrimonio_core.storage import Storage


def _seed_account(storage: Storage, code: str = "CD-TEST") -> Account:
    return create_account(
        AccountCreate(code=code, name=code, tier="immediate", opening_date="2024-01-01"),
        storage,
    )


@pytest.mark.integration
def test_account_detail_shows_add_txn_modal(client: TestClient, storage: Storage) -> None:
    _seed_account(storage)
    response = client.get("/accounts/CD-TEST")
    assert response.status_code == 200
    assert 'id="add-txn-modal"' in response.text
    assert 'data-tab="once"' in response.text
    assert 'data-tab="recurring"' in response.text


@pytest.mark.integration
def test_post_account_transaction_creates_txn(client: TestClient, storage: Storage) -> None:
    acc = _seed_account(storage)
    response = client.post(
        f"/accounts/{acc.id}/transactions",
        data={
            "date": "2024-06-01",
            "to_account": str(acc.id),
            "amount_str": "150,00",
            "comment": "One-time deposit",
        },
    )
    assert response.status_code == 200
    assert "One-time deposit" in response.text
    assert 'id="account-statement"' in response.text

    txn = next((x for x in storage.txns.all() if x.comment == "One-time deposit"), None)
    assert txn is not None
    assert txn.amount_cents == 15_000
    assert txn.to_account == acc.id


@pytest.mark.integration
def test_post_account_transaction_updates_balance_oob(client: TestClient, storage: Storage) -> None:
    acc = _seed_account(storage)
    response = client.post(
        f"/accounts/{acc.id}/transactions",
        data={"date": "2024-06-01", "to_account": str(acc.id), "amount_str": "100,00"},
    )
    assert 'id="current-balance"' in response.text
    assert 'hx-swap-oob="true"' in response.text


@pytest.mark.integration
def test_create_rule_with_statement_view_returns_account_statement(
    client: TestClient, storage: Storage
) -> None:
    acc = _seed_account(storage)
    response = client.post(
        f"/recurring?view=statement&account_id={acc.id}",
        data={
            "kind": "fixed",
            "description": "Monthly contribution",
            "to_account": str(acc.id),
            "amount_str": "80,00",
            "day_of_month": "5",
        },
    )
    assert response.status_code == 200
    assert 'id="account-statement"' in response.text

    rule = next(
        (x for x in storage.recurring_rules.all() if x.description == "Monthly contribution"), None
    )
    assert rule is not None
    assert rule.to_account == acc.id


@pytest.mark.integration
def test_create_rule_without_statement_view_returns_recurring_list(
    client: TestClient, storage: Storage
) -> None:
    acc = _seed_account(storage)
    response = client.post(
        "/recurring",
        data={
            "kind": "fixed",
            "description": "No view",
            "to_account": str(acc.id),
            "amount_str": "10,00",
        },
    )
    assert response.status_code == 200
    assert 'id="recurring-list"' in response.text


@pytest.mark.integration
def test_later_entries_are_apart_from_the_current_balance(
    client: TestClient, storage: Storage
) -> None:
    acc = _seed_account(storage)

    def post(day: date, amount: str) -> str:
        return client.post(
            f"/accounts/{acc.id}/transactions",
            data={"date": day.isoformat(), "to_account": str(acc.id), "amount_str": amount},
        ).text

    text = post(date.today(), "100,00")
    assert "movimentos futuros" not in text
    assert 'class="later"' not in text

    post(date.today() + timedelta(days=1), "50,00")
    page = client.get("/accounts/CD-TEST").text
    assert f"{fmt_eur(15_000)} com os movimentos futuros" in page
    assert page.count('class="later"') == 1
