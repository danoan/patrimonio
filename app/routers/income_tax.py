from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse
from sqlmodel import Session

from app.db import get_session
from app.money import Money
from app.services import income_tax as income_tax_svc
from app.templates_env import templates

router = APIRouter(prefix="/income-tax")


@router.get("", response_class=HTMLResponse)
def show_income_tax(request: Request, session: Session = Depends(get_session)) -> HTMLResponse:
    income_tax_svc.seed_default_brackets(session)
    results = income_tax_svc.compute_income_tax(session)
    brackets = income_tax_svc.list_brackets(session)
    return templates.TemplateResponse(
        request,
        "pages/income_tax.html",
        {"results": results, "brackets": brackets},
    )


@router.post("/brackets/reset", response_class=HTMLResponse)
def reset_brackets(request: Request, session: Session = Depends(get_session)) -> HTMLResponse:
    """Reload the default French 2024 brackets."""
    income_tax_svc.replace_brackets(income_tax_svc.DEFAULT_BRACKETS, session)
    brackets = income_tax_svc.list_brackets(session)
    results = income_tax_svc.compute_income_tax(session)
    return templates.TemplateResponse(
        request,
        "partials/_income_tax_results.html",
        {"results": results, "brackets": brackets},
    )


@router.post("/brackets", response_class=HTMLResponse)
def update_brackets(
    request: Request,
    brackets_json: Annotated[str, Form()],
    session: Session = Depends(get_session),
) -> HTMLResponse:
    """
    Accept a JSON array of [lower_eur, upper_eur, rate] tuples from a form field.
    Converts EUR amounts to cents internally.
    """
    import json

    raw: list[list[Decimal]] = json.loads(brackets_json, parse_float=Decimal, parse_int=Decimal)
    parsed = [(Money(r[0]).to_cents(), Money(r[1]).to_cents(), float(r[2])) for r in raw]
    income_tax_svc.replace_brackets(parsed, session)
    brackets = income_tax_svc.list_brackets(session)
    results = income_tax_svc.compute_income_tax(session)
    return templates.TemplateResponse(
        request,
        "partials/_income_tax_results.html",
        {"results": results, "brackets": brackets},
    )
