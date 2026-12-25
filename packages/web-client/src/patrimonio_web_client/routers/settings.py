from typing import Annotated

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse
from markupsafe import escape

from patrimonio_core.models import Person
from patrimonio_core.money import cents_to_input, fmt_eur, fmt_pct
from patrimonio_core.schemas import FixedExpenseTagInput, PersonCreate, PersonUpdate, PfuInput
from patrimonio_core.services.division import withholding_cents
from patrimonio_web_client.api import ApiClient, ApiDep, ApiNotFoundError, ApiRefusedError
from patrimonio_web_client.forms import (
    MONEY,
    PERCENT,
    TEXT,
    CellEditor,
    LocaleDep,
    cents,
    parse_change,
    percent,
)
from patrimonio_web_client.i18n import translate
from patrimonio_web_client.templates_env import templates

router = APIRouter(prefix="/settings")

_FIELDS = {
    "name": TEXT,
    "gross_cents": MONEY,
    "net_before_taxes_cents": MONEY,
    "net_taxable_cents": MONEY,
    "net_taxable_avg_cents": MONEY,
    "withholding_rate": PERCENT,
}


@router.get("", response_class=HTMLResponse)
def show_settings(request: Request, api: ApiDep) -> HTMLResponse:
    household = api.settings()
    return templates.TemplateResponse(
        request,
        "pages/settings.html",
        {
            "people": api.people(),
            "pfu": household.pfu,
            "fixed_expense_tag": household.fixed_expense_tag or "",
            "available_tags": household.available_tags,
        },
    )


@router.post("/pfu", response_class=HTMLResponse)
def update_pfu(pfu: Annotated[str, Form()], api: ApiDep) -> HTMLResponse:
    saved = api.set_pfu(PfuInput(pfu=pfu)).pfu
    return HTMLResponse(f'<span id="pfu-val">{escape(saved)}</span>')


@router.post("/fixed-expense-tag", response_class=HTMLResponse)
def update_fixed_expense_tag(
    api: ApiDep, locale: LocaleDep, tag: Annotated[str, Form()] = ""
) -> HTMLResponse:
    saved = api.set_fixed_expense_tag(FixedExpenseTagInput(tag=tag)).fixed_expense_tag
    label = saved or translate(locale, "settings.no_tag_selected")
    return HTMLResponse(f'<span id="fixed-expense-tag-val">{escape(label)}</span>')


# --- People ---


def _render_salaries(request: Request, api: ApiClient) -> HTMLResponse:
    context = {"people": api.people()}
    return templates.TemplateResponse(request, "partials/_cfg_salaries.html", context)


@router.post("/people/{person_id}", response_class=HTMLResponse)
def update_person(
    person_id: int,
    request: Request,
    gross_str: Annotated[str, Form()],
    net_before_taxes_str: Annotated[str, Form()],
    net_taxable_str: Annotated[str, Form()],
    net_taxable_avg_str: Annotated[str, Form()],
    withholding_str: Annotated[str, Form()],
    api: ApiDep,
    locale: LocaleDep,
) -> HTMLResponse:
    changes = PersonUpdate(
        gross_cents=cents(gross_str),
        net_before_taxes_cents=cents(net_before_taxes_str),
        net_taxable_cents=cents(net_taxable_str),
        net_taxable_avg_cents=cents(net_taxable_avg_str),
        withholding_rate=percent(withholding_str),
    )
    try:
        api.update_person(person_id, changes)
    except ApiNotFoundError:
        return HTMLResponse(translate(locale, "common.person_not_found"), status_code=404)
    return _render_salaries(request, api)


@router.post("/people", response_class=HTMLResponse)
def create_person(
    request: Request,
    name: Annotated[str, Form()],
    gross_str: Annotated[str, Form()],
    net_before_taxes_str: Annotated[str, Form()],
    net_taxable_str: Annotated[str, Form()],
    net_taxable_avg_str: Annotated[str, Form()],
    withholding_str: Annotated[str, Form()],
    api: ApiDep,
) -> HTMLResponse:
    api.create_person(
        PersonCreate(
            name=name,
            gross_cents=cents(gross_str),
            net_before_taxes_cents=cents(net_before_taxes_str),
            net_taxable_cents=cents(net_taxable_str),
            net_taxable_avg_cents=cents(net_taxable_avg_str),
            withholding_rate=percent(withholding_str),
        )
    )
    return _render_salaries(request, api)


def _editor(person: Person, field: str) -> CellEditor:
    if field == "name":
        value = original = person.name
    elif field == "withholding_rate":
        value = f"{person.withholding_rate * 100:.2f}".replace(".", ",")
        original = f"{fmt_pct(person.withholding_rate)} ({fmt_eur(withholding_cents(person))})"
    else:
        amount: int = getattr(person, field)
        value, original = cents_to_input(amount), fmt_eur(amount)
    return CellEditor(
        kind=_FIELDS[field].kind,
        value=value,
        original=original,
        patch_url=f"/settings/people/{person.id}/field/{field}",
        target="#salaries",
    )


@router.get("/people/{person_id}/field/{field}/edit", response_class=HTMLResponse)
def edit_person_field(person_id: int, field: str, request: Request, api: ApiDep) -> HTMLResponse:
    if field not in _FIELDS:
        return HTMLResponse("Not found", status_code=404)
    return _editor(api.person(person_id), field).render(request)


@router.patch("/people/{person_id}/field/{field}", response_class=HTMLResponse)
def patch_person_field(
    person_id: int,
    field: str,
    request: Request,
    api: ApiDep,
    locale: LocaleDep,
    value: Annotated[str, Form()] = "",
) -> HTMLResponse:
    if field not in _FIELDS:
        return HTMLResponse("Not found", status_code=404)
    try:
        changes = PersonUpdate.model_validate(parse_change(_FIELDS, field, value))
        api.update_person(person_id, changes)
    except (ValueError, ApiRefusedError):
        return _editor(api.person(person_id), field).render_rejected(request, value, locale)
    return _render_salaries(request, api)
