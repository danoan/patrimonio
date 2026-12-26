import pytest
from fastapi.testclient import TestClient
from httpx2 import Response

from patrimonio_core.memory import InMemoryStorage
from patrimonio_core.models import PayslipAmounts, PayslipProblem, PayslipReading, Person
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


def _upload(
    client: TestClient, person: Person, content: bytes = b"%PDF-", period: str = ""
) -> Response:
    files = {"payslip": ("december.pdf", content, "application/pdf")}
    data = {"person_id": str(person.id), "period": period}
    return client.post("/settings/payslips", data=data, files=files)


def _answer(monkeypatch: pytest.MonkeyPatch, reading: PayslipReading) -> None:
    def read_pdf(_: bytes) -> PayslipReading:
        return reading

    monkeypatch.setattr(payslips, "read_pdf", read_pdf)


def test_uploading_and_removing(
    client: TestClient, storage: InMemoryStorage, alice: Person, monkeypatch: pytest.MonkeyPatch
) -> None:
    _answer(monkeypatch, PayslipReading(amounts=AMOUNTS, period="2026-12"))
    average_edit = f"/settings/people/{alice.id}/field/net_taxable_avg_cents/edit"
    assert average_edit in client.get("/settings").text

    response = _upload(client, alice)

    assert response.status_code == 200
    assert response.headers["X-Message"] == "payslipRead"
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


def test_history(
    client: TestClient, storage: InMemoryStorage, alice: Person, monkeypatch: pytest.MonkeyPatch
) -> None:
    client.cookies.set("locale", "en")
    _answer(monkeypatch, PayslipReading(amounts=AMOUNTS, period="2026-12"))
    _upload(client, alice)
    assert "Added payslip: Alice · 2026-12" in client.get("/settings/history").text

    undone = client.post("/settings/history/1/undo").text

    assert 'id="payslips"' in undone
    assert 'id="salaries"' in undone
    assert storage.people.get(alice.id) == alice
    assert storage.payslips.all() == []


def test_month_of_the_form(
    client: TestClient, storage: InMemoryStorage, alice: Person, monkeypatch: pytest.MonkeyPatch
) -> None:
    client.cookies.set("locale", "en")
    _answer(monkeypatch, PayslipReading(amounts=AMOUNTS))
    refused = _upload(client, alice)
    assert refused.status_code == 422
    assert "The month of the payslip is not clear" in refused.text
    assert _upload(client, alice, period="2026-11").status_code == 200
    assert [p.period for p in storage.payslips.all()] == ["2026-11"]


def test_refused_payslip_changes_nothing(
    client: TestClient, storage: InMemoryStorage, alice: Person, monkeypatch: pytest.MonkeyPatch
) -> None:
    client.cookies.set("locale", "en")
    problem = PayslipProblem(reason="missing", fields=["gross_cents", "withholding_rate"])
    _answer(monkeypatch, PayslipReading(problem=problem))

    response = _upload(client, alice)

    assert response.status_code == 422
    assert response.text == ("Nothing was changed. Not found in the payslip: Gross Salary, PAS.")
    assert storage.people.get(alice.id) == alice


def test_not_a_pdf(client: TestClient, storage: InMemoryStorage, alice: Person) -> None:
    client.cookies.set("locale", "en")
    response = _upload(client, alice, b"PNG")
    assert (response.status_code, response.text) == (422, "This file is not a PDF.")
    assert storage.people.get(alice.id) == alice
