from typing import Annotated

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse

from patrimonio_core.models import Account, RecurringOverview, RecurringRule
from patrimonio_core.money import cents_to_input, fmt_eur
from patrimonio_core.schemas import PeriodInput, RecurringRuleCreate, RecurringRuleUpdate
from patrimonio_web_client.api import ApiClient, ApiDep, ApiRefusedError
from patrimonio_web_client.forms import (
    MONEY,
    SELECT,
    TEXT,
    CellEditor,
    EditableField,
    LocaleDep,
    OptionalForm,
    cents,
    optional_int,
    parse_change,
)
from patrimonio_web_client.i18n import translate
from patrimonio_web_client.routers.transactions import render_statement
from patrimonio_web_client.templates_env import templates

router = APIRouter(prefix="/recurring")

_ACCOUNT = EditableField(SELECT.kind, optional_int)
_FIELDS = {
    "description": TEXT,
    "category": TEXT,
    "day_of_month": TEXT,
    "amount_cents": MONEY,
    "from_account": _ACCOUNT,
    "to_account": _ACCOUNT,
}


def _list_context(overview: RecurringOverview, api: ApiClient) -> dict[str, object]:
    return {
        "active_rules": overview.active_rules,
        "finished_rules": overview.finished_rules,
        "pending": overview.pending_ids,
        "pending_ids": overview.pending_ids,
        "period": overview.period,
        "progress": overview.progress,
        "account_codes": {a.id: a.code for a in api.accounts(active_only=False)},
        "account_groups": overview.account_groups,
        "fixed_expense_tag": api.settings().fixed_expense_tag,
    }


def _render_list(request: Request, api: ApiClient) -> HTMLResponse:
    context = _list_context(api.recurring_overview(), api)
    return templates.TemplateResponse(request, "partials/_recurring_list.html", context)


@router.get("", response_class=HTMLResponse)
def list_rules(request: Request, api: ApiDep, to_account: int | None = None) -> HTMLResponse:
    overview = api.recurring_overview()
    rules = overview.active_rules + overview.finished_rules
    return templates.TemplateResponse(
        request,
        "pages/recurring.html",
        {
            **_list_context(overview, api),
            "account_list": api.accounts(),
            "preselect_to_account": to_account,
            "categories": sorted({r.category for r in rules if r.category}),
        },
    )


@router.post("", response_class=HTMLResponse)
def create_rule(
    request: Request,
    kind: Annotated[str, Form()],
    description: Annotated[str, Form()],
    amount_str: Annotated[str, Form()],
    api: ApiDep,
    day_of_month: Annotated[int, Form()] = 1,
    from_account: OptionalForm = None,
    to_account: OptionalForm = None,
    category: OptionalForm = None,
    start_period: OptionalForm = None,
    end_period: OptionalForm = None,
    installments: OptionalForm = None,
    notes: OptionalForm = None,
    tags: OptionalForm = None,
    view: str = "list",
    account_id: int | None = None,
) -> HTMLResponse:
    api.create_recurring_rule(
        RecurringRuleCreate(
            kind=kind,
            description=description,
            from_account=optional_int(from_account),
            to_account=optional_int(to_account),
            amount_cents=cents(amount_str),
            category=category,
            day_of_month=day_of_month,
            start_period=start_period or None,
            end_period=end_period or None,
            installments=optional_int(installments),
            notes=notes,
            tags=tags,
        )
    )
    if view == "statement" and account_id is not None:
        return render_statement(request, api, account_id)
    return _render_list(request, api)


@router.get("/apply/modal", response_class=HTMLResponse)
def apply_modal(request: Request, api: ApiDep) -> HTMLResponse:
    context = {"options": api.apply_options()}
    return templates.TemplateResponse(request, "partials/_apply_modal.html", context)


@router.post("/post-all", response_class=HTMLResponse)
def post_all_rules(request: Request, period: Annotated[str, Form()], api: ApiDep) -> HTMLResponse:
    api.post_pending_rules(PeriodInput(period=period))
    return _render_list(request, api)


@router.delete("/{rule_id}", response_class=HTMLResponse)
def delete_rule(
    rule_id: int, request: Request, api: ApiDep, delete_txns: bool = False
) -> HTMLResponse:
    api.delete_recurring_rule(rule_id, delete_txns)
    return _render_list(request, api)


@router.post("/{rule_id}/post", response_class=HTMLResponse)
def post_rule(
    rule_id: int, request: Request, period: Annotated[str, Form()], api: ApiDep
) -> HTMLResponse:
    api.post_recurring_rule(rule_id, PeriodInput(period=period))
    return _render_list(request, api)


@router.post("/{rule_id}/skip", response_class=HTMLResponse)
def skip_rule(
    rule_id: int, request: Request, period: Annotated[str, Form()], api: ApiDep
) -> HTMLResponse:
    api.skip_recurring_rule(rule_id, PeriodInput(period=period))
    return _render_list(request, api)


# --- In-place edit ---


def _editor(rule: RecurringRule, field: str, accounts: list[Account], locale: str) -> CellEditor:
    options: list[tuple[str, str]] = []
    if field == "amount_cents":
        value, original = cents_to_input(rule.amount_cents), fmt_eur(rule.amount_cents)
    elif field in ("from_account", "to_account"):
        account_id = getattr(rule, field)
        value = str(account_id or "")
        original = {a.id: a.code for a in accounts}.get(account_id, "—")
        options = [("", translate(locale, "common.placeholder.external"))]
        options += [(str(a.id), a.code) for a in accounts]
    else:
        value = str(getattr(rule, field) or "")
        original = value or "—"
    return CellEditor(
        kind=_FIELDS[field].kind,
        value=value,
        original=original,
        patch_url=f"/recurring/{rule.id}/field/{field}",
        target="#recurring-list",
        options=options,
    )


@router.get("/{rule_id}/field/{field}/edit", response_class=HTMLResponse)
def edit_rule_field(
    rule_id: int, field: str, request: Request, api: ApiDep, locale: LocaleDep
) -> HTMLResponse:
    if field not in _FIELDS:
        return HTMLResponse("Not found", status_code=404)
    rule = api.recurring_rule(rule_id)
    return _editor(rule, field, api.accounts(active_only=False), locale).render(request)


@router.patch("/{rule_id}/field/{field}", response_class=HTMLResponse)
def patch_rule_field(
    rule_id: int,
    field: str,
    request: Request,
    api: ApiDep,
    locale: LocaleDep,
    value: Annotated[str, Form()] = "",
) -> HTMLResponse:
    if field not in _FIELDS:
        return HTMLResponse("Not found", status_code=404)
    try:
        changes = RecurringRuleUpdate.model_validate(parse_change(_FIELDS, field, value))
        api.update_recurring_rule(rule_id, changes)
    except (ValueError, ApiRefusedError):
        accounts = api.accounts(active_only=False)
        editor = _editor(api.recurring_rule(rule_id), field, accounts, locale)
        return editor.render_rejected(request, value, locale)
    return _render_list(request, api)


# --- Notes and tags ---


@router.get("/{rule_id}/config/edit", response_class=HTMLResponse)
def edit_rule_config(rule_id: int, request: Request, api: ApiDep) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "partials/_rule_config_modal.html",
        {"rule": api.recurring_rule(rule_id), "config_url": f"/recurring/{rule_id}/config"},
    )


@router.post("/{rule_id}/config", response_class=HTMLResponse)
def save_rule_config(
    rule_id: int,
    request: Request,
    api: ApiDep,
    notes: Annotated[str, Form()] = "",
    tags: Annotated[str, Form()] = "",
) -> HTMLResponse:
    api.update_recurring_rule(rule_id, RecurringRuleUpdate(notes=notes, tags=tags))
    return _render_list(request, api)
