from typing import Annotated

from fastapi import APIRouter, Form, Request, UploadFile
from fastapi.responses import HTMLResponse

from patrimonio_core.models import PayslipProblem
from patrimonio_core.services.payslip_reader import MAX_BYTES
from patrimonio_web_client.api import ApiClient, ApiDep
from patrimonio_web_client.forms import LocaleDep, OptionalForm
from patrimonio_web_client.household import household_context
from patrimonio_web_client.i18n import translate
from patrimonio_web_client.templates_env import templates

router = APIRouter(prefix="/settings/payslips")


def _refusal(problem: PayslipProblem, locale: str) -> str:
    fields = (
        translate(locale, f"cfg_salaries.col_{field.removesuffix('_cents').removesuffix('_rate')}")
        for field in problem.fields
    )
    return translate(locale, f"payslip.{problem.reason}", fields=", ".join(fields))


def _render(request: Request, api: ApiClient) -> HTMLResponse:
    context = household_context(api)
    return templates.TemplateResponse(request, "partials/_payslips_changed.html", context)


@router.post("", response_class=HTMLResponse)
def upload_payslip(
    request: Request,
    person_id: Annotated[int, Form()],
    payslip: UploadFile,
    api: ApiDep,
    locale: LocaleDep,
    period: OptionalForm = None,
) -> HTMLResponse:
    pdf = payslip.file.read(MAX_BYTES + 1)  # one more than allowed, for the API to refuse it
    reading = api.upload_payslip(person_id, pdf, period)
    if reading.problem:
        return HTMLResponse(_refusal(reading.problem, locale), status_code=422)
    response = _render(request, api)
    response.headers["X-Message"] = "payslipRead"
    return response


@router.delete("/{person_id}/{period}", response_class=HTMLResponse)
def delete_payslip(person_id: int, period: str, request: Request, api: ApiDep) -> HTMLResponse:
    api.delete_payslip(person_id, period)
    return _render(request, api)
