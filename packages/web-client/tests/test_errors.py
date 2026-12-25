"""What the user is told when something is refused or fails."""

import httpx2
import pytest
from fastapi.testclient import TestClient

from patrimonio_core.models import Account
from patrimonio_core.storage import Storage
from patrimonio_web_client.i18n import translate
from patrimonio_web_client.main import create_app

pytestmark = pytest.mark.integration


def _text(key: str) -> str:
    return translate("pt-BR", key)


@pytest.mark.parametrize(
    ("url", "form"),
    [
        ("/transactions", {"date": "2024-01-01", "amount_str": "abc", "to_account": "1"}),
        ("/transactions", {"date": "2024-01-01", "amount_str": "1", "to_account": "x"}),
        ("/recurring", {"kind": "fixed", "description": "R", "amount_str": "abc"}),
        ("/income-tax/brackets", {"brackets_json": "[[1]]"}),
        ("/income-tax/brackets", {"brackets_json": "not json"}),
        (
            "/stocks-usd/events",
            {
                "date": "2024-01-01",
                "kind": "sale",
                "gross_str": "1",
                "net_str": "1",
                "fx_str": "abc",
            },
        ),
    ],
)
def test_a_value_that_cannot_be_read_is_a_translated_422(
    client: TestClient, url: str, form: dict[str, str]
) -> None:
    response = client.post(url, data=form)
    assert response.status_code == 422
    assert response.text == _text("common.invalid_value")


def test_a_rule_broken_in_the_api_reaches_the_user(client: TestClient, storage: Storage) -> None:
    storage.accounts.save(
        Account(code="DUP", name="x", tier="immediate", opening_date="2024-01-01")
    )
    form = {"code": "DUP", "name": "y", "tier": "immediate", "opening_date": "2024-01-01"}
    response = client.post("/accounts", data=form)
    assert (response.status_code, response.text) == (422, "Account code 'DUP' already exists")


def test_settings_echo_is_escaped(client: TestClient) -> None:
    response = client.post("/settings/fixed-expense-tag", data={"tag": "<b>x</b>"})
    assert "<b>" not in response.text
    assert "&lt;b&gt;x&lt;/b&gt;" in response.text


def _client_of(handler: httpx2.MockTransport) -> TestClient:
    return TestClient(create_app(httpx2.Client(transport=handler, base_url="http://api")))


def test_api_failure() -> None:
    def fail(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(500, text="Internal Server Error")

    response = _client_of(httpx2.MockTransport(fail)).get("/")
    assert (response.status_code, response.text) == (502, _text("common.error_generic"))


def test_api_unreachable() -> None:
    def refuse(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError("refused")

    response = _client_of(httpx2.MockTransport(refuse)).get("/")
    assert (response.status_code, response.text) == (503, _text("common.service_unavailable"))
