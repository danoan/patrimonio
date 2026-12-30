from typing import Annotated

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse
from pydantic import ValidationError

from patrimonio_core.models import CATEGORY_GROUPS, Person
from patrimonio_core.money import cents_to_input, fmt_eur, fmt_pct
from patrimonio_core.schemas import (
    CategoryGroupInput,
    ExceptionalTagInput,
    FixedExpenseTagInput,
    PersonCreate,
    PersonUpdate,
    PfuInput,
)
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
from patrimonio_web_client.fuzzy import search
from patrimonio_web_client.household import household_context, settings_context
from patrimonio_web_client.i18n import translate
from patrimonio_web_client.routers.history import history_context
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
    context = {
        **household_context(api),
        "agents": api.agents(),
        "category_groups": api.category_groups(),
        "group_names": CATEGORY_GROUPS,
        "brackets": api.income_tax().brackets,
        **settings_context(api.settings()),
        **history_context(api),
    }
    return templates.TemplateResponse(request, "pages/settings.html", context)


def _same_tag(tag: str, tags: list[str]) -> str | None:
    """The existing tag that was meant, even if typed with other upper or lower case letters."""
    if tag in tags:
        return tag
    return next((t for t in tags if t.casefold() == tag.casefold()), None)


def _render_tag_options(
    request: Request, typed: str, saved: str | None, available: list[str]
) -> HTMLResponse:
    tag = typed.strip()
    # Nothing was typed yet if the field still has the saved tag: offer all of them.
    query = "" if tag == saved else tag
    is_new = tag and "," not in tag and _same_tag(tag, available) is None
    context = {
        "tags": search(query, available),
        "new_tag": tag if is_new else None,
    }
    return templates.TemplateResponse(request, "partials/_tag_options.html", context)


@router.get("/fixed-expense-tag/options", response_class=HTMLResponse)
def suggest_fixed_expense_tags(request: Request, api: ApiDep, tag: str = "") -> HTMLResponse:
    household = api.settings()
    return _render_tag_options(request, tag, household.fixed_expense_tag, household.available_tags)


@router.get("/exceptional-tag/options", response_class=HTMLResponse)
def suggest_exceptional_tags(
    request: Request, api: ApiDep, exceptional_tag: str = ""
) -> HTMLResponse:
    household = api.settings()
    return _render_tag_options(
        request, exceptional_tag, household.exceptional_tag, household.available_tags
    )


async def _get_changes(request: Request) -> dict[str, str]:
    """The fields sent. As a form parameter, an emptied one would look like a missing one."""
    return {name: str(value).strip() for name, value in (await request.form()).items()}


@router.post("", response_class=HTMLResponse)
def save_settings(
    request: Request,
    api: ApiDep,
    locale: LocaleDep,
    changes: Annotated[dict[str, str], Depends(_get_changes)],
) -> HTMLResponse:
    """Save the settings that were sent, and leave the others as they are."""
    household = api.settings()
    pfu = tag = exceptional = None
    # Check everything before saving anything. The setting may be in a tab that is not shown,
    # so the messages name it.
    if "pfu" in changes:
        try:
            pfu = PfuInput(pfu=changes["pfu"])
        except ValidationError:
            return HTMLResponse(translate(locale, "settings.invalid_pfu"), status_code=422)
    try:
        if "tag" in changes:
            typed = changes["tag"]
            tag = FixedExpenseTagInput(tag=_same_tag(typed, household.available_tags) or typed)
        if "exceptional_tag" in changes:
            typed = changes["exceptional_tag"]
            typed = _same_tag(typed, household.available_tags) or typed
            exceptional = ExceptionalTagInput(tag=typed)
    except ValidationError:
        return HTMLResponse(translate(locale, "settings.tag_with_comma"), status_code=422)
    if pfu:
        household = api.set_pfu(pfu)
    if tag:
        household = api.set_fixed_expense_tag(tag)
    if exceptional:
        household = api.set_exceptional_tag(exceptional)
    context = settings_context(household)
    return templates.TemplateResponse(request, "partials/_settings_form.html", context)


@router.post("/tax-brackets/reset", response_class=HTMLResponse)
def reset_tax_brackets(request: Request, api: ApiDep) -> HTMLResponse:
    context = {"brackets": api.reset_tax_brackets().brackets}
    return templates.TemplateResponse(request, "partials/_tax_brackets.html", context)


@router.post("/category-groups", response_class=HTMLResponse)
def choose_category_group(
    request: Request, api: ApiDep, category: Annotated[str, Form()], group: Annotated[str, Form()]
) -> HTMLResponse:
    chosen = api.choose_category_group(CategoryGroupInput(category=category, group=group))
    context = {"category_groups": chosen, "group_names": CATEGORY_GROUPS}
    return templates.TemplateResponse(request, "partials/_category_groups.html", context)


# --- People ---


def _render_salaries(request: Request, api: ApiClient) -> HTMLResponse:
    context = household_context(api)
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
