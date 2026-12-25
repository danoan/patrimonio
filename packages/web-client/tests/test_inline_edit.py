import pytest
from fastapi.testclient import TestClient

from patrimonio_core.models import Account, Person, RecurringRule, UsdEvent
from patrimonio_core.schemas import AccountCreate, TxnCreate
from patrimonio_core.services.accounts import create_account
from patrimonio_core.services.ledger import create_txn
from patrimonio_core.storage import Storage


def _seed_account(storage: Storage, code: str, tier: str = "immediate") -> Account:
    return create_account(
        AccountCreate(code=code, name=code, tier=tier, opening_date="2024-01-01"),
        storage,
    )


# ── Txn (ledger view) ──────────────────────────────────────────────


@pytest.mark.integration
def test_the_account_of_an_entry_can_be_corrected(client: TestClient, storage: Storage) -> None:
    wrong, right, closed = (_seed_account(storage, code) for code in ("WRONG", "RIGHT", "CLOSED"))
    storage.accounts.save(closed.model_copy(update={"active": False}))
    data = TxnCreate(date="2024-01-01", from_account=wrong.id, amount_cents=1000)
    txn = create_txn(data, storage)
    url = f"/transactions/{txn.id}/field/from_account"

    editor = client.get(f"{url}/edit?view=ledger&shown=20").text
    assert f'<option value="{wrong.id}" selected>WRONG</option>' in editor
    assert "RIGHT" in editor
    assert "CLOSED" not in editor
    assert "shown=20" in editor

    assert "RIGHT" in client.patch(url, data={"value": str(right.id)}).text
    saved = storage.txns.get(txn.id)
    assert saved is not None
    assert saved.from_account == right.id

    refused = client.patch(url, data={"value": ""})
    assert "precisa de pelo menos uma conta" in refused.text
    assert refused.headers["HX-Retarget"] == "closest td"
    assert storage.txns.get(txn.id) == saved


@pytest.mark.integration
def test_txn_field_edit_widget_get(client: TestClient, storage: Storage) -> None:
    acc = _seed_account(storage, "IE-TXN1")
    txn = create_txn(
        TxnCreate(date="2024-01-01", to_account=acc.id, amount_cents=1000, comment="Orig"),
        storage,
    )
    response = client.get(f"/transactions/{txn.id}/field/comment/edit?view=ledger")
    assert response.status_code == 200
    assert "Orig" in response.text
    assert 'name="value"' in response.text


@pytest.mark.integration
def test_txn_field_patch_valid_updates_ledger(client: TestClient, storage: Storage) -> None:
    acc = _seed_account(storage, "IE-TXN2")
    txn = create_txn(
        TxnCreate(date="2024-01-01", to_account=acc.id, amount_cents=1000, comment="Orig"),
        storage,
    )
    response = client.patch(
        f"/transactions/{txn.id}/field/comment?view=ledger",
        data={"value": "Updated"},
    )
    assert response.status_code == 200
    assert "Updated" in response.text
    assert 'id="ledger"' in response.text


@pytest.mark.integration
def test_txn_field_patch_invalid_amount_returns_error(client: TestClient, storage: Storage) -> None:
    acc = _seed_account(storage, "IE-TXN3")
    txn = create_txn(
        TxnCreate(date="2024-01-01", to_account=acc.id, amount_cents=1000),
        storage,
    )
    response = client.patch(
        f"/transactions/{txn.id}/field/amount_cents?view=ledger",
        data={"value": "not-a-number"},
    )
    assert response.status_code == 200
    assert response.headers["HX-Retarget"] == "closest td"
    assert response.headers["HX-Reswap"] == "innerHTML"


@pytest.mark.integration
def test_txn_field_patch_tags(client: TestClient, storage: Storage) -> None:
    acc = _seed_account(storage, "IE-TXN5")
    txn = create_txn(
        TxnCreate(date="2024-01-01", to_account=acc.id, amount_cents=1000),
        storage,
    )
    response = client.patch(
        f"/transactions/{txn.id}/field/tags?view=ledger",
        data={"value": "home, groceries"},
    )
    assert response.status_code == 200
    assert "home, groceries" in response.text
    assert 'id="ledger"' in response.text


@pytest.mark.integration
def test_txn_field_edit_via_statement_view(client: TestClient, storage: Storage) -> None:
    acc = _seed_account(storage, "IE-TXN4")
    txn = create_txn(
        TxnCreate(date="2024-01-01", to_account=acc.id, amount_cents=1000),
        storage,
    )
    response = client.patch(
        f"/transactions/{txn.id}/field/amount_cents?view=statement&account_id={acc.id}",
        data={"value": "20,00"},
    )
    assert response.status_code == 200
    assert 'id="account-statement"' in response.text


# ── Account ─────────────────────────────────────────────────────────


@pytest.mark.integration
def test_account_field_edit_widget_get(client: TestClient, storage: Storage) -> None:
    acc = _seed_account(storage, "IE-ACC1")
    response = client.get(f"/accounts/{acc.id}/field/tier/edit")
    assert response.status_code == 200
    assert "<select" in response.text


@pytest.mark.integration
def test_account_field_patch_valid(client: TestClient, storage: Storage) -> None:
    acc = _seed_account(storage, "IE-ACC2")
    response = client.patch(f"/accounts/{acc.id}/field/tier", data={"value": "deferred"})
    assert response.status_code == 200
    assert 'id="account-list"' in response.text


@pytest.mark.integration
def test_account_field_patch_account_type(client: TestClient, storage: Storage) -> None:
    acc = _seed_account(storage, "IE-ACC4")
    response = client.patch(f"/accounts/{acc.id}/field/account_type", data={"value": "savings"})
    assert response.status_code == 200
    assert 'id="account-list"' in response.text


@pytest.mark.integration
def test_account_field_patch_invalid_currency(client: TestClient, storage: Storage) -> None:
    acc = _seed_account(storage, "IE-ACC3")
    response = client.patch(f"/accounts/{acc.id}/field/currency", data={"value": "GBP"})
    assert response.status_code == 200
    assert response.headers["HX-Retarget"] == "closest td"


# ── RecurringRule ────────────────────────────────────────────────────


def _seed_rule(storage: Storage, account_id: int) -> RecurringRule:
    rule = RecurringRule(
        kind="fixed",
        description="Rent",
        to_account=account_id,
        amount_cents=50000,
        day_of_month=5,
    )
    return storage.recurring_rules.save(rule)


@pytest.mark.integration
def test_rule_field_edit_widget_get(client: TestClient, storage: Storage) -> None:
    acc = _seed_account(storage, "IE-RULE1")
    rule = _seed_rule(storage, acc.id)
    response = client.get(f"/recurring/{rule.id}/field/description/edit")
    assert response.status_code == 200
    assert "Rent" in response.text


@pytest.mark.integration
def test_rule_field_patch_valid(client: TestClient, storage: Storage) -> None:
    acc = _seed_account(storage, "IE-RULE2")
    rule = _seed_rule(storage, acc.id)
    response = client.patch(f"/recurring/{rule.id}/field/description", data={"value": "Condo fees"})
    assert response.status_code == 200
    assert "Condo fees" in response.text


@pytest.mark.integration
def test_rule_field_patch_invalid_day(client: TestClient, storage: Storage) -> None:
    acc = _seed_account(storage, "IE-RULE3")
    rule = _seed_rule(storage, acc.id)
    response = client.patch(f"/recurring/{rule.id}/field/day_of_month", data={"value": "99"})
    assert response.status_code == 200
    assert response.headers["HX-Retarget"] == "closest td"


@pytest.mark.integration
def test_rule_field_edit_widget_get_to_account(client: TestClient, storage: Storage) -> None:
    acc = _seed_account(storage, "IE-RULE4")
    rule = _seed_rule(storage, acc.id)
    response = client.get(f"/recurring/{rule.id}/field/to_account/edit")
    assert response.status_code == 200
    assert "<select" in response.text
    assert "IE-RULE4" in response.text


@pytest.mark.integration
def test_rule_field_patch_valid_to_account(client: TestClient, storage: Storage) -> None:
    acc1 = _seed_account(storage, "IE-RULE5A")
    acc2 = _seed_account(storage, "IE-RULE5B")
    rule = _seed_rule(storage, acc1.id)
    response = client.patch(f"/recurring/{rule.id}/field/to_account", data={"value": str(acc2.id)})
    assert response.status_code == 200
    assert "IE-RULE5B" in response.text


@pytest.mark.integration
def test_rule_field_patch_invalid_account(client: TestClient, storage: Storage) -> None:
    acc = _seed_account(storage, "IE-RULE6")
    rule = _seed_rule(storage, acc.id)
    response = client.patch(f"/recurring/{rule.id}/field/from_account", data={"value": "9999"})
    assert response.status_code == 200
    assert response.headers["HX-Retarget"] == "closest td"


# ── Person ────────────────────────────────────────────────────────────


def _seed_person(storage: Storage) -> Person:
    p = Person(
        name="Daniel",
        gross_cents=400000,
        net_before_taxes_cents=320000,
        net_taxable_cents=320000,
        net_taxable_avg_cents=320000,
        withholding_rate=0.2,
    )
    return storage.people.save(p)


@pytest.mark.integration
def test_person_field_edit_widget_get(client: TestClient, storage: Storage) -> None:
    p = _seed_person(storage)
    response = client.get(f"/settings/people/{p.id}/field/gross_cents/edit")
    assert response.status_code == 200
    assert 'name="value"' in response.text


@pytest.mark.integration
def test_person_field_patch_valid(client: TestClient, storage: Storage) -> None:
    p = _seed_person(storage)
    response = client.patch(f"/settings/people/{p.id}/field/name", data={"value": "Sofia"})
    assert response.status_code == 200
    assert "Sofia" in response.text


@pytest.mark.integration
def test_person_field_patch_invalid_rate(client: TestClient, storage: Storage) -> None:
    p = _seed_person(storage)
    response = client.patch(
        f"/settings/people/{p.id}/field/withholding_rate", data={"value": "abc"}
    )
    assert response.status_code == 200
    assert response.headers["HX-Retarget"] == "closest td"


# ── UsdEvent ──────────────────────────────────────────────────────────


def _seed_usd_event(storage: Storage) -> UsdEvent:
    event = UsdEvent(
        date="2024-01-01",
        kind="vesting",
        gross_usd_cents=100000,
        net_usd_cents=75000,
        fx_eur_per_usd=0.93,
    )
    return storage.usd_events.save(event)


@pytest.mark.integration
def test_usd_event_field_edit_widget_get(client: TestClient, storage: Storage) -> None:
    event = _seed_usd_event(storage)
    response = client.get(f"/stocks-usd/events/{event.id}/field/kind/edit")
    assert response.status_code == 200
    assert "<select" in response.text


@pytest.mark.integration
def test_usd_event_field_patch_valid_updates_section(client: TestClient, storage: Storage) -> None:
    event = _seed_usd_event(storage)
    response = client.patch(
        f"/stocks-usd/events/{event.id}/field/gross_usd_cents", data={"value": "2000,00"}
    )
    assert response.status_code == 200
    assert 'id="usd-section"' in response.text


@pytest.mark.integration
def test_usd_event_field_patch_invalid_kind(client: TestClient, storage: Storage) -> None:
    event = _seed_usd_event(storage)
    response = client.patch(f"/stocks-usd/events/{event.id}/field/kind", data={"value": "other"})
    assert response.status_code == 200
    assert response.headers["HX-Retarget"] == "closest td"
