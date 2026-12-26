import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from httpx2 import Response

from patrimonio_core.memory import InMemoryStorage
from patrimonio_core.models import Person
from patrimonio_core.services.payslip_reader import MAX_BYTES
from patrimonio_web_api import payslip_pdf

pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("alice")]

needs_poppler = pytest.mark.skipif(not shutil.which("pdftotext"), reason="needs poppler-utils")
needs_ocr = pytest.mark.skipif(
    not (shutil.which("pdftoppm") and shutil.which("tesseract")),
    reason="needs poppler-utils and tesseract",
)

LINES = [
    ("Madame Alice SILVA", "12 rue des Lilas"),
    ("Bulletin de paie", "Decembre 2026"),
    ("Salaire brut", "3 900.00"),
    ("Net a payer avant impot sur le revenu", "3 000.00"),
    ("Impot preleve a la source - PAS", "3 200.00   10.0000   320.00"),
]
AMOUNTS = {
    "gross_cents": 390000,
    "net_before_taxes_cents": 300000,
    "net_taxable_cents": 320000,
    "withholding_rate": 0.1,
}

READING = {
    "amounts": AMOUNTS,
    "certain": dict.fromkeys(AMOUNTS),
    "period": "2026-12",
    "person_id": 1,
    "problem": None,
}


def _pdf(page: bytes, resources: bytes, *others: bytes) -> bytes:
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources << "
        + resources
        + b" >> >>",
        b"<< /Length %d >>\nstream\n%s\nendstream" % (len(page), page),
        *others,
    ]
    pdf, offsets = b"%PDF-1.4\n", list[int]()
    for number, content in enumerate(objects, 1):
        offsets.append(len(pdf))
        pdf += b"%d 0 obj\n%s\nendobj\n" % (number, content)
    table = b"".join(b"%010d 00000 n \n" % offset for offset in offsets)
    size = len(objects) + 1
    end = b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF" % (size, len(pdf))
    return pdf + b"xref\n0 %d\n0000000000 65535 f \n" % size + table + end


def _payslip() -> bytes:
    page = b"BT /F 12 Tf\n"
    for row, texts in enumerate(LINES):
        for x, text in zip((50, 400), texts, strict=True):
            page += b"1 0 0 1 %d %d Tm (%s) Tj\n" % (x, 700 - 30 * row, text.encode())
    font = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"
    return _pdf(page + b"ET", b"/Font << /F 5 0 R >>", font)


def _scan(pdf: bytes) -> bytes:
    """The same page as an image."""
    command = ["pdftoppm", "-r", "150", "-gray", "-singlefile", "-"]
    image = subprocess.run(command, input=pdf, capture_output=True, check=True).stdout
    _, size, _, pixels = image.split(b"\n", 3)
    width, height = map(int, size.split())
    picture = (
        b"<< /Type /XObject /Subtype /Image /Width %d /Height %d /ColorSpace /DeviceGray "
        b"/BitsPerComponent 8 /Length %d >>\nstream\n%s\nendstream"
        % (width, height, len(pixels), pixels)
    )
    return _pdf(b"595 0 0 842 0 0 cm /I Do", b"/XObject << /I 5 0 R >>", picture)


@pytest.fixture(name="alice")
def alice_fixture(storage: InMemoryStorage) -> Person:
    return storage.people.save(
        Person(
            name="Alice",
            gross_cents=1,
            net_before_taxes_cents=2,
            net_taxable_cents=3,
            net_taxable_avg_cents=4,
            withholding_rate=0.5,
        )
    )


def _upload(
    api: TestClient, content: bytes, period: str = "", person_id: int | None = None
) -> Response:
    return api.post(
        "/payslips",
        content=content,
        headers={"Content-Type": "application/pdf"},
        params={k: v for k, v in {"period": period, "person_id": person_id}.items() if v},
    )


def _problem(api: TestClient, content: bytes) -> dict[str, object]:
    response = _upload(api, content)
    assert response.status_code == 200
    assert api.get("/payslips").json() == []
    return response.json()["problem"]


@needs_poppler
def test_payslip_with_text(api: TestClient, alice: Person) -> None:
    answer = _upload(api, _payslip()).json()
    assert answer == READING

    person = api.get(f"/people/{alice.id}").json()
    assert person == alice.model_dump() | AMOUNTS | {"net_taxable_avg_cents": 320000}
    saved = api.get("/payslips").json()
    assert [(p["person_id"], p["period"]) for p in saved] == [(alice.id, "2026-12")]
    assert len(api.get("/history").json()["entries"]) == 1

    assert api.delete(f"/people/{alice.id}/payslips/2026-12").status_code == 204
    assert api.delete(f"/people/{alice.id}/payslips/2026-12").status_code == 404


@needs_ocr
def test_scanned_payslip(api: TestClient) -> None:
    answer = _upload(api, _scan(_payslip())).json()
    assert answer == READING


@needs_poppler
def test_month_and_person_are_checked(api: TestClient, alice: Person) -> None:
    assert _upload(api, _payslip(), "2026-11").json()["period"] == "2026-11"
    assert _upload(api, _payslip(), "2026-13").status_code == 422
    assert _upload(api, _payslip(), person_id=alice.id + 1).status_code == 404


@needs_poppler
def test_reading_and_then_saving(api: TestClient, alice: Person) -> None:
    pdf = {"Content-Type": "application/pdf"}
    read = api.post("/payslips/reading", content=_payslip(), headers=pdf)
    assert read.json() == READING
    assert api.get("/payslips").json() == []
    assert api.get("/history").json()["entries"] == []

    path = f"/people/{alice.id}/payslips/2026-12"
    checked = AMOUNTS | {"gross_cents": 400000}
    for _ in range(2):  # the second one takes its place
        assert api.put(path, json=checked).json()["gross_cents"] == 400000
    assert len(api.get("/payslips").json()) == 1
    assert api.get(f"/people/{alice.id}").json()["gross_cents"] == 400000

    assert api.put(path, json=AMOUNTS | {"gross_cents": 0}).status_code == 422
    assert api.put(path, json=AMOUNTS | {"withholding_rate": 1}).status_code == 422
    assert api.put(path.replace("-12", "-13"), json=AMOUNTS).status_code == 422
    assert api.put("/people/99/payslips/2026-12", json=AMOUNTS).status_code == 404


def test_not_a_pdf(api: TestClient) -> None:
    assert _problem(api, b"PNG") == {"reason": "not_pdf", "fields": []}


def test_too_large(api: TestClient) -> None:
    problem = _problem(api, b"%PDF-" + bytes(MAX_BYTES))
    assert problem == {"reason": "too_large", "fields": []}


@needs_poppler
def test_damaged_pdf(api: TestClient) -> None:
    problem = _problem(api, b"%PDF-1.4 and nothing else")
    assert problem == {"reason": "unreadable", "fields": []}


def test_programs_not_installed(api: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PATH", "")
    assert _problem(api, _payslip()) == {"reason": "no_reader", "fields": []}


@needs_poppler
def test_script(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    file = tmp_path / "payslip.pdf"
    file.write_bytes(_payslip())
    monkeypatch.setattr(sys, "argv", ["payslip_pdf", str(file)])
    payslip_pdf.main()
    assert [line.split()[0] for line in capsys.readouterr().out.splitlines()] == [
        "month",
        "gross",
        "net_before_taxes",
        "net_taxable",
        "withholding_rate",
    ]

    file.write_bytes(b"PNG")
    with pytest.raises(SystemExit, match="Refused: not_pdf"):
        payslip_pdf.main()
    file.unlink()
    with pytest.raises(SystemExit, match="Error"):
        payslip_pdf.main()
