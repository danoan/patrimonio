import json
from decimal import Decimal, InvalidOperation
from typing import Annotated

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse

from patrimonio_core.models import IncomeTaxReport
from patrimonio_core.money import Money
from patrimonio_core.schemas import BracketInput
from patrimonio_web_client.api import ApiDep
from patrimonio_web_client.forms import InvalidInputError
from patrimonio_web_client.templates_env import templates

router = APIRouter(prefix="/income-tax")


def _render(request: Request, template: str, report: IncomeTaxReport) -> HTMLResponse:
    context = {"results": report.results, "brackets": report.brackets}
    return templates.TemplateResponse(request, template, context)


@router.get("", response_class=HTMLResponse)
def show_income_tax(request: Request, api: ApiDep) -> HTMLResponse:
    return _render(request, "pages/income_tax.html", api.income_tax())


@router.post("/brackets/reset", response_class=HTMLResponse)
def reset_brackets(request: Request, api: ApiDep) -> HTMLResponse:
    return _render(request, "partials/_income_tax_results.html", api.reset_tax_brackets())


def _parse_brackets(brackets_json: str) -> list[BracketInput]:
    """Read a JSON array of [lower_eur, upper_eur, rate]."""
    try:
        rows: list[list[Decimal]] = json.loads(
            brackets_json, parse_float=Decimal, parse_int=Decimal
        )
        return [
            BracketInput(
                lower_cents=Money(lower).to_cents(),
                upper_cents=Money(upper).to_cents(),
                rate=float(rate),
            )
            for lower, upper, rate in rows
        ]
    except (ValueError, TypeError, AttributeError, InvalidOperation) as exc:
        raise InvalidInputError(brackets_json) from exc


@router.post("/brackets", response_class=HTMLResponse)
def update_brackets(
    request: Request, brackets_json: Annotated[str, Form()], api: ApiDep
) -> HTMLResponse:
    report = api.replace_tax_brackets(_parse_brackets(brackets_json))
    return _render(request, "partials/_income_tax_results.html", report)
