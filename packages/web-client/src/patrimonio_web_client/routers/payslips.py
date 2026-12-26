from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Form, Request, UploadFile
from fastapi.responses import HTMLResponse

from patrimonio_core.money import cents_to_input
from patrimonio_core.schemas import PayslipInput
from patrimonio_core.services.payslip_reader import MAX_BYTES
from patrimonio_web_client.api import ApiClient, ApiDep
from patrimonio_web_client.forms import LocaleDep, cents, percent, rejected, whole_number
from patrimonio_web_client.household import household_context
from patrimonio_web_client.i18n import translate
from patrimonio_web_client.templates_env import templates

router = APIRouter(prefix="/settings/payslips")


def _render(request: Request, api: ApiClient) -> HTMLResponse:
    context = household_context(api)
    return templates.TemplateResponse(request, "partials/_payslips_changed.html", context)


def _render_check(request: Request, api: ApiClient, values: dict[str, str]) -> HTMLResponse:
    """The dialog to check a payslip, which says if there is already one of that month."""
    context = household_context(api)
    saved = {f"{payslip.person_id}/{payslip.period}" for payslip in api.payslips()}
    month = f"{values['person_id']}/{values['period']}"
    context |= {"values": values, "replaces": month if month in saved else ""}
    response = templates.TemplateResponse(request, "partials/_payslip_modal.html", context)
    return rejected(response)  # nothing is saved yet


@router.post("", response_class=HTMLResponse)
def read_payslip(
    request: Request, payslip: UploadFile, api: ApiDep, locale: LocaleDep
) -> HTMLResponse:
    """What the payslip says, to be checked. What is not certain is left empty."""
    pdf = payslip.file.read(MAX_BYTES + 1)  # one more than allowed, for the API to refuse it
    reading = api.read_payslip(pdf)
    if reading.problem and not reading.problem.fields:  # the file itself
        text = translate(locale, f"payslip.{reading.problem.reason}")
        return HTMLResponse(text, status_code=422)
    found = reading.amounts or reading.certain
    rate = found.withholding_rate
    values = {
        "person_id": str(reading.person_id or ""),
        "period": reading.period or "",
        "gross_str": cents_to_input(found.gross_cents) if found.gross_cents else "",
        "net_before_taxes_str": cents_to_input(found.net_before_taxes_cents)
        if found.net_before_taxes_cents
        else "",
        "net_taxable_str": cents_to_input(found.net_taxable_cents)
        if found.net_taxable_cents
        else "",
        "withholding_str": ""
        if rate is None
        else f"{(Decimal(str(rate)) * 100).normalize():f}".replace(".", ","),
    }
    return _render_check(request, api, values)


@router.post("/include", response_class=HTMLResponse)
def include_payslip(
    request: Request,
    api: ApiDep,
    person_id: Annotated[str, Form()],
    period: Annotated[str, Form()],
    gross_str: Annotated[str, Form()],
    net_before_taxes_str: Annotated[str, Form()],
    net_taxable_str: Annotated[str, Form()],
    withholding_str: Annotated[str, Form()],
    replaces: Annotated[str, Form()] = "",
) -> HTMLResponse:
    """Save what was checked. `replaces` is the payslip that the user was told it is in place of."""
    data = PayslipInput(
        gross_cents=cents(gross_str),
        net_before_taxes_cents=cents(net_before_taxes_str),
        net_taxable_cents=cents(net_taxable_str),
        withholding_rate=percent(withholding_str),
    )
    person = whole_number(person_id)
    if f"{person}/{period}" != replaces and any(
        (saved.person_id, saved.period) == (person, period) for saved in api.payslips()
    ):
        values = {
            "person_id": person_id,
            "period": period,
            "gross_str": gross_str,
            "net_before_taxes_str": net_before_taxes_str,
            "net_taxable_str": net_taxable_str,
            "withholding_str": withholding_str,
        }
        response = _render_check(request, api, values)
        response.headers["HX-Retarget"] = "#payslip-modal-container"
        response.headers["HX-Reswap"] = "innerHTML"
        return response
    api.save_payslip(person, period, data)
    response = _render(request, api)
    response.headers["X-Message"] = "payslipIncluded"
    return response


@router.delete("/{person_id}/{period}", response_class=HTMLResponse)
def delete_payslip(person_id: int, period: str, request: Request, api: ApiDep) -> HTMLResponse:
    api.delete_payslip(person_id, period)
    return _render(request, api)
