from typing import Annotated

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from patrimonio_core.models import Account, RecurringRule
from patrimonio_core.money import cents_to_input, fmt_eur
from patrimonio_core.periods import current_period
from patrimonio_core.schemas import (
    PeriodInput,
    PostPendingInput,
    RecurringRuleCreate,
    RecurringRuleUpdate,
)
from patrimonio_web_client.api import ApiClient, ApiDep, ApiRefusedError
from patrimonio_web_client.forms import (
    MONEY,
    SELECT,
    SUGGESTIONS,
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
from patrimonio_web_client.rules import rules_context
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


def _render_list(
    request: Request, api: ApiClient, *, entries_changed: bool = False
) -> HTMLResponse:
    """`entries_changed` makes the table of entries, in the other tab, load again."""
    return templates.TemplateResponse(
        request,
        "partials/_recurring_list.html",
        {**rules_context(api), "oob_banner": True},
        headers={"HX-Trigger": "entries-changed"} if entries_changed else None,
    )


@router.get("")
def show_recurring_tab() -> RedirectResponse:
    """The address of this page before it became a tab."""
    return RedirectResponse("/transactions#recurring")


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
    rule = api.create_recurring_rule(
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
    # The months before the current one are posted when the rule is created.
    started = bool(rule.start_period and rule.start_period < current_period())
    return _render_list(request, api, entries_changed=started)


@router.get("/apply/modal", response_class=HTMLResponse)
def apply_modal(request: Request, api: ApiDep, period: str | None = None) -> HTMLResponse:
    """The rules to post for a month: at first, the earliest one that has any."""
    options = api.apply_options()
    period = period or next((o.period for o in options if o.pending_count), options[0].period)
    overview = api.recurring_overview(period)
    pending = [rule for rule in overview.active_rules if rule.id in overview.pending_ids]
    context = {
        "options": options,
        "period": period,
        "rules": sorted(pending, key=lambda rule: rule.day_of_month),
        "account_names": {a.id: a.name for a in api.accounts(active_only=False)},
    }
    return templates.TemplateResponse(request, "partials/_apply_modal.html", context)


@router.post("/post-pending", response_class=HTMLResponse)
def post_pending_rules(
    request: Request,
    api: ApiDep,
    period: Annotated[str, Form()],
    listed: Annotated[list[int], Form()],
    amount_str: Annotated[list[str], Form()],
    rule: Annotated[list[int], Form()],
) -> HTMLResponse:
    """Post the ticked rules (`rule`). `listed` has all those shown, in the order of the amounts."""
    typed = dict(zip(listed, amount_str, strict=True))
    amounts = {rule_id: cents(typed[rule_id]) for rule_id in rule}
    api.post_pending_rules(PostPendingInput(period=period, amounts=amounts))
    return _render_list(request, api, entries_changed=True)


@router.get("/{rule_id}/delete", response_class=HTMLResponse)
def delete_rule_modal(rule_id: int, request: Request, api: ApiDep) -> HTMLResponse:
    context = {"rule": api.recurring_rule(rule_id)}
    return templates.TemplateResponse(request, "partials/_delete_rule_modal.html", context)


@router.delete("/{rule_id}", response_class=HTMLResponse)
def delete_rule(
    rule_id: int, request: Request, api: ApiDep, delete_txns: bool = False
) -> HTMLResponse:
    api.delete_recurring_rule(rule_id, delete_txns)
    return _render_list(request, api, entries_changed=True)


@router.post("/{rule_id}/post", response_class=HTMLResponse)
def post_rule(
    rule_id: int, request: Request, period: Annotated[str, Form()], api: ApiDep
) -> HTMLResponse:
    api.post_recurring_rule(rule_id, PeriodInput(period=period))
    return _render_list(request, api, entries_changed=True)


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
        suggestions=SUGGESTIONS.get(field),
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


@router.post("/{rule_id}/finish", response_class=HTMLResponse)
def finish_rule(rule_id: int, request: Request, api: ApiDep) -> HTMLResponse:
    api.finish_recurring_rule(rule_id)
    return _render_list(request, api)


# --- Day, notes and tags ---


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
    day_of_month: Annotated[int, Form()],
    notes: Annotated[str, Form()] = "",
    tags: Annotated[str, Form()] = "",
) -> HTMLResponse:
    api.update_recurring_rule(
        rule_id, RecurringRuleUpdate(day_of_month=day_of_month, notes=notes, tags=tags)
    )
    return _render_list(request, api)
