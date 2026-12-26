import re

import pytest
from fastapi.testclient import TestClient
from httpx2 import Response

from patrimonio_core.memory import InMemoryStorage
from patrimonio_core.models import (
    PayslipAmounts,
    PayslipProblem,
    PayslipReading,
    PayslipValues,
    Person,
)
from patrimonio_core.money import fmt_eur, fmt_pct
from patrimonio_web_api.routers import payslips

pytestmark = [
    pytest.mark.integration,
    # The time limit of an upload, which the test client does not use.
    pytest.mark.filterwarnings("ignore:You should not use the 'timeout' argument"),
]

AMOUNTS = PayslipAmounts(
    gross_cents=3900_00,
    net_before_taxes_cents=3000_00,
    net_taxable_cents=3200_00,
    withholding_rate=0.123,
)
TEXT = "Madame Alice SILVA"


@pytest.fixture(name="alice")
def alice_fixture(storage: InMemoryStorage) -> Person:
    return storage.people.save(
        Person(
            name="Alice",
            gross_cents=1,
            net_before_taxes_cents=2,
            net_taxable_cents=3,
            net_taxable_avg_cents=2500_00,
            withholding_rate=0.1,
        )
    )


FORM = {
    "gross_str": "3900,00",
    "net_before_taxes_str": "3000,00",
    "net_taxable_str": "3200,00",
    "withholding_str": "12,3",
}


def _choose(client: TestClient, content: bytes = b"%PDF-") -> Response:
    files = {"payslip": ("december.pdf", content, "application/pdf")}
    return client.post("/settings/payslips", files=files)


def _include(client: TestClient, person: Person, period: str = "2026-12", **other: str) -> Response:
    data = FORM | {"person_id": str(person.id), "period": period} | other
    return client.post("/settings/payslips/include", data=data)


def _answer(monkeypatch: pytest.MonkeyPatch, reading: PayslipReading) -> None:
    def read_pdf(_: bytes) -> PayslipReading:
        return reading

    monkeypatch.setattr(payslips, "read_pdf", read_pdf)


def _values(html: str) -> dict[str, str]:
    return dict(re.findall(r'<input[^>]* name="(\w+)" value="([^"]*)"', html))


def test_what_is_read_is_shown_and_not_saved(
    client: TestClient, storage: InMemoryStorage, alice: Person, monkeypatch: pytest.MonkeyPatch
) -> None:
    client.cookies.set("locale", "en")
    _answer(monkeypatch, PayslipReading(amounts=AMOUNTS, period="2026-12", text=TEXT))

    response = _choose(client)

    assert response.status_code == 200
    assert response.headers["X-Rejected"] == "true"  # so that it does not say that it was saved
    assert _values(response.text) == FORM | {"period": "2026-12", "replaces": ""}
    assert f'<option value="{alice.id}" selected>Alice' in response.text
    assert "These are the values" in response.text
    assert storage.payslips.all() == []
    assert storage.people.get(alice.id) == alice


def test_what_is_not_clear_is_left_empty(
    client: TestClient, alice: Person, monkeypatch: pytest.MonkeyPatch
) -> None:
    client.cookies.set("locale", "en")
    problem = PayslipProblem(reason="missing", fields=["net_before_taxes_cents"])
    certain = PayslipValues(gross_cents=3900_00)
    _answer(monkeypatch, PayslipReading(problem=problem, certain=certain, text="Madame Zoé"))

    response = _choose(client)

    assert response.status_code == 200
    assert _values(response.text) == dict.fromkeys([*FORM, "period", "replaces"], "") | {
        "gross_str": "3900,00"
    }
    assert "selected" not in response.text
    assert "What is empty was not clear" in response.text


def test_including_and_removing(
    client: TestClient, storage: InMemoryStorage, alice: Person
) -> None:
    average_edit = f"/settings/people/{alice.id}/field/net_taxable_avg_cents/edit"
    assert average_edit in client.get("/settings").text

    response = _include(client, alice)

    assert response.status_code == 200
    assert response.headers["X-Message"] == "payslipIncluded"
    assert 'id="payslip-modal-container" hx-swap-oob="true"></div>' in response.text
    payslips_table, salaries = response.text.split('id="salaries"')
    assert "2026-12" in payslips_table
    assert fmt_eur(3900_00) in payslips_table
    assert fmt_eur(3900_00) in salaries
    assert "(1/12)" in salaries
    assert fmt_pct(0.123) in payslips_table
    assert fmt_pct(0.123) in salaries
    assert average_edit not in salaries  # it is computed
    expected = AMOUNTS.model_dump() | {"net_taxable_avg_cents": 3200_00}
    assert storage.people.get(alice.id) == alice.model_copy(update=expected)

    removed = client.delete(f"/settings/payslips/{alice.id}/2026-12")
    assert "2026-12" not in removed.text
    assert average_edit in removed.text


def test_replacing_is_confirmed(
    client: TestClient, storage: InMemoryStorage, alice: Person, monkeypatch: pytest.MonkeyPatch
) -> None:
    client.cookies.set("locale", "en")
    _include(client, alice)
    warning = "There is already a payslip of Alice for 2026-12"

    # The month was corrected to one that has a payslip: what was typed is kept.
    asked = _include(client, alice, gross_str="4000", replaces=f"{alice.id}/2026-11")
    assert warning in asked.text
    assert asked.headers["HX-Retarget"] == "#payslip-modal-container"
    assert asked.headers["X-Rejected"] == "true"
    values = _values(asked.text)
    assert (values["gross_str"], values["replaces"]) == ("4000", f"{alice.id}/2026-12")
    assert [p.gross_cents for p in storage.payslips.all()] == [3900_00]

    _include(client, alice, gross_str="4000", replaces=values["replaces"])
    assert [p.gross_cents for p in storage.payslips.all()] == [4000_00]

    # It is known from the start if the payslip says the month.
    _answer(monkeypatch, PayslipReading(amounts=AMOUNTS, period="2026-12", text=TEXT))
    assert warning in _choose(client).text


def test_history(client: TestClient, storage: InMemoryStorage, alice: Person) -> None:
    client.cookies.set("locale", "en")
    _include(client, alice)
    assert "Added payslip: Alice · 2026-12" in client.get("/settings/history").text

    undone = client.post("/settings/history/1/undo").text

    assert 'id="payslips"' in undone
    assert 'id="salaries"' in undone
    assert storage.people.get(alice.id) == alice
    assert storage.payslips.all() == []


def test_values_that_are_refused(
    client: TestClient, storage: InMemoryStorage, alice: Person
) -> None:
    assert _include(client, alice, gross_str="a lot").status_code == 422
    assert _include(client, alice, gross_str="0").status_code == 422
    assert _include(client, alice, withholding_str="100").status_code == 422
    assert _include(client, alice, period="2026-13").status_code == 422
    assert storage.payslips.all() == []


def test_not_a_pdf(client: TestClient, alice: Person) -> None:
    client.cookies.set("locale", "en")
    response = _choose(client, b"PNG")
    assert (response.status_code, response.text) == (422, "This file is not a PDF.")
