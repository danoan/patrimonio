from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from patrimonio_core.memory import InMemoryStorage
from patrimonio_core.models import PayslipAmounts, PayslipReading
from patrimonio_core.periods import current_period, shift_period
from patrimonio_core.recording import RECORDED
from patrimonio_web_api.routers import payslips

pytestmark = pytest.mark.integration

_TXN = {"date": "2026-01-05", "from_account": 1, "amount_cents": 100}
_RULE = {"kind": "fixed", "description": "Rent", "amount_cents": 100, "from_account": 1}
_PERSON = {
    "name": "Ana",
    "gross_cents": 1,
    "net_before_taxes_cents": 1,
    "net_taxable_cents": 1,
    "net_taxable_avg_cents": 1,
    "withholding_rate": 0.1,
}
_PAYSLIP = {
    "gross_cents": 10,
    "net_before_taxes_cents": 8,
    "net_taxable_cents": 9,
    "withholding_rate": 0.1,
}
_USD = {
    "date": "2026-01-05",
    "kind": "vesting",
    "gross_usd_cents": 2,
    "net_usd_cents": 1,
    "fx_eur_per_usd": 0.9,
}
_TRADE = {"instrument_id": 1, "kind": "buy", "date": "2026-01-05", "qty": 1, "price_cents": 5}

# Each changes something, in this order. The path is the one of the route.
_OPERATIONS: list[tuple[str, str, Any]] = [
    (
        "POST",
        "/accounts",
        {"code": "A", "name": "A", "tier": "immediate", "opening_date": "2024-01-01"},
    ),
    ("PATCH", "/accounts/{account_id}", {"name": "New"}),
    ("POST", "/accounts/{account_id}/valuations", {"period": "2026-01", "balance_cents": 5}),
    ("DELETE", "/accounts/{account_id}/valuations/{period}", None),
    ("PUT", "/accounts/{account_id}/expected-yield", {"annual_rate": 0.03}),
    ("POST", "/transactions", {**_TXN, "category": "Travel", "needs_resolution": True}),
    ("PUT", "/category-groups", {"category": "Travel", "group": "leisure"}),
    ("PATCH", "/transactions/{txn_id}", {"amount_cents": 200}),
    ("PUT", "/transactions/{txn_id}/resolution", {"resolution_note": "Paid"}),
    ("DELETE", "/transactions/{txn_id}/resolution", None),
    ("POST", "/transactions/{txn_id}/notes", {"text": "Hello"}),
    ("DELETE", "/transactions/notes/{note_id}", None),
    ("DELETE", "/transactions/{txn_id}", None),
    ("POST", "/recurring-rules", _RULE),
    ("PATCH", "/recurring-rules/{rule_id}", {"amount_cents": 300}),
    ("POST", "/recurring-rules/{rule_id}/post", {"period": "2026-01"}),
    ("POST", "/recurring-rules/{rule_id}/skip", {"period": "2026-02"}),
    ("POST", "/recurring-rules/post-pending", {"period": shift_period(current_period(), 1)}),
    ("POST", "/recurring-rules/{rule_id}/finish", None),
    ("DELETE", "/recurring-rules/{rule_id}", None),
    ("POST", "/instruments", {"ticker": "FDJ"}),
    ("PUT", "/instruments/{instrument_id}/price", {"price_cents": 5}),
    ("POST", "/trades", _TRADE),
    ("DELETE", "/trades/{trade_id}", None),
    ("POST", "/usd-events", _USD),
    ("PATCH", "/usd-events/{event_id}", {"net_usd_cents": 2}),
    ("POST", "/people", _PERSON),
    ("PATCH", "/people/{person_id}", {"name": "Bea"}),
    ("POST", "/payslips", "a PDF, whose reading is replaced below"),
    ("PUT", "/people/{person_id}/payslips/{period}", _PAYSLIP),
    ("DELETE", "/people/{person_id}/payslips/{period}", None),
    ("PUT", "/income-tax/brackets", [{"lower_cents": 0, "upper_cents": 5, "rate": 0.1}]),
    ("POST", "/income-tax/brackets/reset", None),
    ("PUT", "/settings/pfu", {"pfu": "0.31"}),
    ("PUT", "/settings/fixed-expense-tag", {"tag": "fixed"}),
    ("PUT", "/settings/exceptional-tag", {"tag": "one-off"}),
    ("POST", "/accounts/{account_id}/deactivate", None),
]
_NOT_UNDONE = {
    ("POST", "/payslips/reading"),  # it changes nothing
    ("POST", "/agents"),
    ("POST", "/agents/recognize"),
    ("DELETE", "/agents/{agent_id}"),
    ("POST", "/history/{change_id}/undo"),
}


def _data(storage: InMemoryStorage) -> dict[str, list[str]]:
    return {name: sorted(map(repr, getattr(storage, name).all())) for name in RECORDED}


def test_every_operation_can_be_undone_and_redone(
    api: TestClient, storage: InMemoryStorage, monkeypatch: pytest.MonkeyPatch
) -> None:
    amounts = PayslipAmounts(
        gross_cents=9, net_before_taxes_cents=7, net_taxable_cents=8, withholding_rate=0.2
    )

    def read_pdf(_: bytes) -> PayslipReading:
        return PayslipReading(amounts=amounts, period="2026-01", text="Madame Bea SILVA")

    monkeypatch.setattr(payslips, "read_pdf", read_pdf)
    app = api.app
    assert isinstance(app, FastAPI)
    paths = app.openapi()["paths"]
    routes = {(m.upper(), path) for path, ms in paths.items() for m in ms if m != "get"}
    assert routes == {(method, path) for method, path, _ in _OPERATIONS} | _NOT_UNDONE

    def undo_last() -> None:
        change_id = api.get("/history").json()["entries"][0]["change"]["id"]
        assert api.get(f"/history/{change_id}/blocker").json() is None
        assert api.post(f"/history/{change_id}/undo").status_code == 204

    for method, path, body in _OPERATIONS:
        before = _data(storage)
        ids = dict.fromkeys(("account_id", "rule_id", "instrument_id", "trade_id"), 1)
        ids |= dict.fromkeys(("txn_id", "note_id", "event_id", "person_id"), 1)
        response = api.request(method, path.format(**ids, period="2026-01"), json=body)
        assert response.is_success, (path, response.text)
        after = _data(storage)
        assert before != after, path
        undo_last()
        assert _data(storage) == before, path
        undo_last()
        assert _data(storage) == after, path


def test_reading_is_never_a_change(api: TestClient, storage: InMemoryStorage) -> None:
    assert api.get("/income-tax").status_code == 200
    assert storage.tax_brackets.all() != []  # the defaults are stored when first needed
    assert api.get("/history").json() == {"entries": [], "total": 0, "makers": []}


def test_changes_of_an_agent(api: TestClient) -> None:
    client_id = api.post("/agents", json={"name": "Claude"}).json()["agent"]["client_id"]
    agent = {"X-Agent": client_id}
    account = _OPERATIONS[0][2]
    assert api.post("/accounts", json=account, headers=agent).status_code == 201
    page = api.get("/history", params={"made_by": client_id}).json()
    assert page["total"] == 1
    change = page["entries"][0]["change"]
    assert (change["made_by"], change["agent_name"]) == (client_id, "Claude")
    assert [m["made_by"] for m in page["makers"]] == sorted([client_id, "web"])

    # One that was just revoked changes nothing any more.
    assert api.delete("/agents/1").status_code == 204
    body = {**account, "code": "B"}
    assert api.post("/accounts", json=body, headers=agent).status_code == 404
    assert len(api.get("/accounts").json()) == 1


def test_a_change_that_cannot_be_undone(api: TestClient) -> None:
    api.post("/accounts", json=_OPERATIONS[0][2])
    api.post("/transactions", json=_TXN)
    blocker = api.get("/history/1/blocker").json()
    assert (blocker["reason"], blocker["change"]["change"]["id"]) == ("later_change", 2)
    response = api.post("/history/1/undo")
    assert response.status_code == 422
    assert response.json() == {"detail": "Change 1 cannot be undone: change 2 depends on it"}
    assert api.get("/history/1").json()["undoable"] is True
    assert api.get("/history/9").status_code == api.post("/history/9/undo").status_code == 404
