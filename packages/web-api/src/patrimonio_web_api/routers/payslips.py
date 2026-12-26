from typing import Annotated

from fastapi import APIRouter, Body, Depends

from patrimonio_core.models import Payslip, PayslipReading
from patrimonio_core.schemas import Period
from patrimonio_core.services import payslips
from patrimonio_web_api.dependencies import StorageDep
from patrimonio_web_api.payslip_pdf import read_pdf

router = APIRouter(tags=["household"])


def _read(pdf: Annotated[bytes, Body(media_type="application/pdf")]) -> PayslipReading:
    return read_pdf(pdf)


@router.get("/payslips")
def list_payslips(storage: StorageDep) -> list[Payslip]:
    return payslips.list_payslips(storage)


@router.post("/people/{person_id}/payslips")
def upload_payslip(
    person_id: int,
    # Before the storage: reading takes seconds, and no transaction has to be open meanwhile.
    reading: Annotated[PayslipReading, Depends(_read)],
    storage: StorageDep,
    period: Period | None = None,
    refuse_repeated: bool = False,
) -> PayslipReading:
    """Read a payslip in PDF and keep its amounts, not the file. If it has a `problem`, nothing is
    saved. `period` is needed only if the payslip does not say its month clearly.
    A payslip of the same month is replaced, unless `refuse_repeated`."""
    return payslips.record_payslip(
        person_id, reading, storage, period, may_replace=not refuse_repeated
    )


@router.delete("/people/{person_id}/payslips/{period}", status_code=204)
def delete_payslip(person_id: int, period: str, storage: StorageDep) -> None:
    payslips.delete_payslip(person_id, period, storage)
