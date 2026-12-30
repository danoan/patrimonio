from collections.abc import Generator
from contextlib import contextmanager
from typing import Any

import pytest
from fastapi.testclient import TestClient

from patrimonio_core.errors import DomainError
from patrimonio_core.memory import InMemoryStorage
from patrimonio_core.models import Instrument
from patrimonio_core.periods import current_period, shift_period
from patrimonio_core.services import recurring
from patrimonio_core.storage import Storage
from patrimonio_web_api.main import create_app

pytestmark = pytest.mark.integration

ACCOUNT = {"code": "A", "name": "Acc", "tier": "immediate", "opening_date": "2024-01-01"}


def _create(api: TestClient, path: str, body: dict[str, Any]) -> dict[str, Any]:
    response = api.post(path, json=body)
    assert response.status_code == 201, response.text
    return response.json()


def _txn(api: TestClient, account_id: int, **fields: Any) -> dict[str, Any]:
    body = {"date": "2024-01-05", "to_account": account_id, "amount_cents": 1234, **fields}
    return _create(api, "/transactions", body)


def test_account_lifecycle(api: TestClient) -> None:
    account = _create(api, "/accounts", {**ACCOUNT, "account_type": "savings"})
    url = f"/accounts/{account['id']}"
    assert api.get(url).json() == account
    assert api.get("/accounts/by-code/A").json() == account
    assert api.patch(url, json={"name": "New"}).json()["name"] == "New"
    _txn(api, account["id"])
    assert api.get("/balances").json() == {str(account["id"]): 1234}
    assert api.get(f"{url}/balance").json()["balance_cents"] == 1234
    statement = api.get(f"{url}/statement").json()
    assert statement["balance_cents"] == statement["rows"][0]["running_balance"] == 1234
    assert api.get("/networth").json()["grand_total"] == 1234
    assert api.get("/networth/history").json()[-1]["grand_total"] == 1234
    projection = api.get("/projection?months=2").json()
    assert len(projection["months"]) == 2
    assert projection["starting_total"] == 1234
    assert api.get(f"{url}/expected-yield").json()["annual_rate"] == 0
    assert api.put(f"{url}/expected-yield", json={"annual_rate": 0.03}).status_code == 200
    assert api.get(f"{url}/expected-yield").json()["annual_rate"] == 0.03
    assert api.put(f"{url}/expected-yield", json={"annual_rate": 1.5}).status_code == 422
    assert api.get("/accounts/99/expected-yield").status_code == 404
    assert api.put("/accounts/99/expected-yield", json={"annual_rate": 0.1}).status_code == 404
    assert api.post(f"{url}/deactivate").json()["active"] is False
    assert api.get("/accounts").json() == []
    assert len(api.get("/accounts?active_only=false").json()) == 1


def test_valuations(api: TestClient) -> None:
    url = f"/accounts/{_create(api, '/accounts', ACCOUNT)['id']}/valuations"
    assert api.post(url, json={"period": "2024-01", "balance_cents": 5}).status_code == 200
    assert api.get(url).json()["performance"]["market_value_cents"] == 5
    assert api.delete(f"{url}/2024-01").status_code == 204
    assert api.get(url).json() == {"history": [], "performance": None}
    assert api.delete(f"{url}/2024-01").status_code == 404


def test_entries_by_account(api: TestClient) -> None:
    a = _create(api, "/accounts", ACCOUNT)["id"]
    b = _create(api, "/accounts", {**ACCOUNT, "code": "B"})["id"]
    _txn(api, a, needs_resolution=True)
    _txn(api, b, from_account=a, amount_cents=234)
    _txn(api, a, date="2024-02-01")
    january = "/transactions/by-account?date_from=2024-01-01&date_to=2024-01-31"
    found = api.get(january).json()
    assert [(g["account_id"], g["net_cents"], len(g["flows"])) for g in found] == [
        (a, 1000, 2),
        (b, 234, 1),
    ]
    assert [g["account_id"] for g in api.get(f"{january}&account_id={b}").json()] == [b]


def test_transaction_lifecycle(api: TestClient) -> None:
    account_id = _create(api, "/accounts", ACCOUNT)["id"]
    pending = _txn(api, account_id, needs_resolution=True, comment="Refund")
    other = _txn(api, account_id, date="2024-02-01")
    url = f"/transactions/{pending['id']}"

    assert api.get("/transactions").json()["txns"] == [other]
    assert api.get("/transactions/pending").json() == [pending]
    account = other["to_account"] or other["from_account"]
    assert api.get(f"/transactions?account_id={account}").json()["total"] == 1
    assert api.get("/transactions?account_id=999").json()["total"] == 0
    assert api.get("/transactions?text=nowhere").json()["total"] == 0
    assert api.get("/transactions/categories").json() == []
    assert api.get("/transactions/recent?limit=1").json() == [other]
    assert api.get("/transactions/search?q=refund").json() == [pending]
    assert api.patch(url, json={"comment": None, "tags": "x"}).json()["comment"] is None

    resolved = api.put(f"{url}/resolution", json={"resolved_txn_id": other["id"]}).json()
    assert resolved["resolved_txn_id"] == other["id"]
    assert api.delete(f"{url}/resolution").json()["resolved_txn_id"] is None

    note = _create(api, f"{url}/notes", {"text": "hello"})
    account_id = pending["to_account"] or pending["from_account"]
    swapped = {"from_account": pending["to_account"], "to_account": pending["from_account"]}
    assert api.patch(url, json=swapped).json()["from_account"] == pending["to_account"]
    assert api.patch(url, json={"from_account": None, "to_account": None}).status_code == 422
    assert api.patch(url, json={"from_account": account_id + 999}).status_code == 404
    assert api.get("/transactions/note-counts").json() == {str(pending["id"]): 1}
    assert api.get(f"{url}/notes").json() == [note]
    assert api.delete(f"/transactions/notes/{note['id']}").status_code == 204

    assert api.delete(url).status_code == 204
    assert api.get(url).status_code == 404


def test_recurring_rules(api: TestClient) -> None:
    account_id = _create(api, "/accounts", ACCOUNT)["id"]
    period = current_period()
    body = {
        "kind": "fixed",
        "description": "Rent",
        "from_account": account_id,
        "amount_cents": 100,
        "start_period": shift_period(period, -2),
    }
    url = f"/recurring-rules/{_create(api, '/recurring-rules', body)['id']}"
    assert api.get("/transactions").json()["total"] == 2  # the two past months were posted
    assert api.post("/recurring-rules?refuse_repeated=true", json=body).status_code == 422
    assert len(api.get("/recurring-rules").json()) == 1
    assert len(api.get("/recurring-rules/overview").json()["pending_ids"]) == 1
    assert api.patch(url, json={"amount_cents": 200}).json()["amount_cents"] == 200
    assert api.post(f"{url}/post", json={"period": period}).status_code == 201
    assert api.post(f"{url}/post", json={"period": period}).status_code == 422
    following = shift_period(period, 1)
    assert api.post(f"{url}/skip", json={"period": following}).json()["status"] == "skipped"
    options = api.get("/recurring-rules/apply-options").json()
    assert [o["pending_count"] for o in options] == [0, 0, 1]
    last = {"period": options[-1]["period"]}
    rule_id = int(url.rsplit("/", 1)[1])
    path = "/recurring-rules/post-pending"
    nothing: dict[str, int] = {}
    assert api.post(path, json=last | {"amounts": nothing}).json() == []
    assert api.post(path, json=last | {"amounts": {str(rule_id): 0}}).status_code == 422
    assert api.post(path, json=last | {"amounts": {str(rule_id + 9): 100}}).status_code == 422
    assert len(api.post("/recurring-rules/post-pending", json=last).json()) == 1
    assert api.post(f"{url}/finish").json()["end_period"] == options[-1]["period"]
    assert api.post(f"{url}/finish").status_code == 422
    assert api.delete(f"{url}?delete_txns=true").status_code == 204
    assert api.get(url).status_code == 404
    assert api.get("/transactions").json()["total"] == 0


def test_stocks(api: TestClient, storage: InMemoryStorage) -> None:
    instrument = Instrument.model_validate(_create(api, "/instruments", {"ticker": "ABC"}))
    assert api.post("/instruments", json={"ticker": "abc"}).status_code == 422
    buy = {"instrument_id": instrument.id, "date": "2024-01-01", "price_cents": 100}
    trade = _create(api, "/trades", {**buy, "kind": "buy", "qty": 2})
    assert api.post("/trades", json={**buy, "kind": "sell", "qty": 3}).status_code == 422
    price = f"/instruments/{instrument.id}/price"
    assert api.get(price).json()["price_cents"] is None
    assert api.get("/positions").json()[0]["unrealized_cents"] is None
    assert api.put(price, json={"price_cents": 150}).json()["price_cents"] == 150
    assert api.get("/positions").json()[0]["unrealized_cents"] == 100
    assert api.get("/positions/totals").json()["value_cents"] == 300
    assert len(api.get("/instruments?currency=EUR").json()) == 1
    assert api.get("/instruments?currency=USD").json() == []
    assert api.get("/instruments/by-ticker/ABC").json()["trades"] == [trade]
    assert api.get("/trades").json() == [trade]
    assert api.delete(f"/trades/{trade['id']}").status_code == 204
    assert api.get("/instruments/by-ticker/NOPE").status_code == 404


def test_usd_events(api: TestClient) -> None:
    body = {
        "date": "2024-01-01",
        "kind": "vesting",
        "qty": 2,
        "gross_usd_cents": 1000,
        "net_usd_cents": 600,
        "fx_eur_per_usd": 0.5,
    }
    url = f"/usd-events/{_create(api, '/usd-events', body)['id']}"
    assert api.patch(url, json={"net_usd_cents": 800}).json() == api.get(url).json()
    assert api.get("/usd-events").json()["totals"]["total_euro_net_cents"] == 400


def test_household(api: TestClient) -> None:
    person = _create(
        api,
        "/people",
        {
            "name": "Ana",
            "gross_cents": 500_000,
            "net_before_taxes_cents": 400_000,
            "net_taxable_cents": 400_000,
            "net_taxable_avg_cents": 400_000,
            "withholding_rate": 0.1,
        },
    )
    url = f"/people/{person['id']}"
    assert api.patch(url, json={"withholding_rate": 0.2}).json() == api.get(url).json()
    assert api.get("/people").json()[0]["withholding_cents"] == 80_000
    split = api.get("/split?start=2024-01-01&end=2024-01-31").json()
    assert split["people"][0]["proportion"] == "1"
    assert api.get("/split/months").json() == []
    assert api.get("/split/months?months=0").status_code == 422

    assert len(api.get("/income-tax").json()["brackets"]) == 5
    one = [{"lower_cents": 0, "upper_cents": 100, "rate": 0.5}]
    assert len(api.put("/income-tax/brackets", json=one).json()["brackets"]) == 1
    assert len(api.post("/income-tax/brackets/reset").json()["brackets"]) == 5

    assert api.get("/settings").json()["pfu"] == "0.30"
    assert api.put("/settings/pfu", json={"pfu": "0,31"}).json()["pfu"] == "0.31"
    tag = api.put("/settings/fixed-expense-tag", json={"tag": "fixed"}).json()
    assert tag["fixed_expense_tag"] == "fixed"
    tag = api.put("/settings/exceptional-tag", json={"tag": "one-off"}).json()
    assert (tag["exceptional_tag"], tag["fixed_expense_tag"]) == ("one-off", "fixed")
    assert tag["available_tags"] == ["fixed", "one-off"]


@pytest.mark.parametrize(
    ("body", "detail"),
    [
        ({**ACCOUNT, "tier": "Other"}, "tier must be one of immediate, deferred, allocated"),
        ({**ACCOUNT, "opening_cents": "abc"}, "opening_cents: "),
        ({**ACCOUNT, "unknown": 1}, "unknown: "),
        (ACCOUNT, "already exists"),
    ],
)
def test_invalid_input_is_a_422_with_a_message(
    api: TestClient, body: dict[str, Any], detail: str
) -> None:
    _create(api, "/accounts", ACCOUNT)
    response = api.post("/accounts", json=body)
    assert response.status_code == 422
    assert detail in response.json()["detail"]


def test_a_failed_request_changes_nothing(
    api: TestClient, storage: InMemoryStorage, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The rule is stored before its past months are posted; both are undone together."""

    def fail(rule_id: int, storage: Storage) -> None:
        raise DomainError("cannot post")

    monkeypatch.setattr(recurring, "backfill_past_periods", fail)
    body = {"kind": "fixed", "description": "x", "amount_cents": 1}
    assert api.post("/recurring-rules", json=body).status_code == 422
    assert storage.recurring_rules.all() == []


def test_success_is_only_reported_once_committed(storage: InMemoryStorage) -> None:
    class FailingCommit:
        @contextmanager
        def transaction(self) -> Generator[Storage]:
            yield storage
            raise RuntimeError("commit failed")

    api = TestClient(create_app(FailingCommit()), raise_server_exceptions=False)
    assert api.post("/accounts", json=ACCOUNT).status_code == 500


def test_agents_are_added_recognized_and_revoked(api: TestClient) -> None:
    new = _create(api, "/agents", {"name": "Claude Code"})
    agent, token = new["agent"], new["token"]
    recognize = "/agents/recognize"
    assert api.post(recognize, json={"token": token}).json()["client_id"] == agent["client_id"]
    listed = api.get("/agents")
    assert [a["name"] for a in listed.json()] == ["Claude Code"]
    assert token not in listed.text
    assert "hash" not in listed.text
    assert api.post("/agents", json={"name": " "}).status_code == 422
    assert api.delete(f"/agents/{agent['id']}").status_code == 204
    assert api.delete(f"/agents/{agent['id']}").status_code == 404
    assert api.post(recognize, json={"token": token}).status_code == 404
