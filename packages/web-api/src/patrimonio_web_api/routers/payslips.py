from typing import Annotated

from fastapi import APIRouter, Body, Depends

from patrimonio_core.models import Payslip, PayslipAmounts, PayslipReading
from patrimonio_core.schemas import PayslipInput, Period
from patrimonio_core.services import payslips
from patrimonio_web_api.dependencies import StorageDep
from patrimonio_web_api.payslip_pdf import read_pdf

router = APIRouter(tags=["household"])


def _read(pdf: Annotated[bytes, Body(media_type="application/pdf")]) -> PayslipReading:
    return read_pdf(pdf)


@router.get("/payslips")
def list_payslips(storage: StorageDep) -> list[Payslip]:
    return payslips.list_payslips(storage)


@router.post("/payslips")
def upload_payslip(
    # Before the storage: reading takes seconds, and no transaction has to be open meanwhile.
    reading: Annotated[PayslipReading, Depends(_read)],
    storage: StorageDep,
    person_id: int | None = None,
    period: Period | None = None,
    refuse_repeated: bool = False,
) -> PayslipReading:
    """Read a payslip in PDF and keep its amounts, not the file. If it has a `problem`, nothing is
    saved. `person_id` and `period` are needed only if the payslip does not say them clearly.
    A payslip of the same month is replaced, unless `refuse_repeated`."""
    return payslips.record_payslip(
        reading, storage, person_id, period, may_replace=not refuse_repeated
    )


@router.post("/payslips/reading")
def read_payslip(
    reading: Annotated[PayslipReading, Depends(_read)], storage: StorageDep
) -> PayslipReading:
    """What a payslip in PDF says, for the user to check it. Nothing is saved."""
    return payslips.identified(reading, storage)


@router.put("/people/{person_id}/payslips/{period}")
def save_payslip(
    person_id: int, period: Period, data: PayslipInput, storage: StorageDep
) -> Payslip:
    """Keep a payslip with these amounts, in place of any other of its month."""
    amounts = PayslipAmounts.model_validate(data.model_dump())
    return payslips.save_payslip(person_id, period, amounts, storage)


@router.delete("/people/{person_id}/payslips/{period}", status_code=204)
def delete_payslip(person_id: int, period: str, storage: StorageDep) -> None:
    payslips.delete_payslip(person_id, period, storage)
