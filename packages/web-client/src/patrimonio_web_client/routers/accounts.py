from datetime import date
from typing import Annotated

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse

from patrimonio_core.models import ACCOUNT_TYPES, CURRENCIES, TIERS, Account
from patrimonio_core.money import cents_to_input, fmt_eur
from patrimonio_core.periods import current_period
from patrimonio_core.schemas import (
    AccountCreate,
    AccountUpdate,
    AccountValuationCreate,
    ExpectedYieldInput,
)
from patrimonio_web_client.api import ApiClient, ApiDep, ApiNotFoundError, ApiRefusedError
from patrimonio_web_client.charts import to_chart_points
from patrimonio_web_client.forms import (
    DATE,
    MONEY,
    SELECT,
    TEXT,
    CellEditor,
    LocaleDep,
    cents,
    parse_change,
    percent,
    rejected,
)
from patrimonio_web_client.i18n import translate
from patrimonio_web_client.routers.transactions import TxnForm, render_statement
from patrimonio_web_client.suggestions import suggestions
from patrimonio_web_client.templates_env import templates

router = APIRouter(prefix="/accounts")

_FIELDS = {
    "name": TEXT,
    "tier": SELECT,
    "account_type": SELECT,
    "currency": SELECT,
    "opening_cents": MONEY,
    "opening_date": DATE,
}


def _tier_badge(tier: str, locale: str) -> str:
    return f'<span class="tier tier--{tier}">{translate(locale, f"tier.{tier}")}</span>'


def _editor(account: Account, field: str, locale: str) -> CellEditor:
    value = str(getattr(account, field))
    original = value
    options: list[tuple[str, str]] = []
    if field == "opening_cents":
        value, original = cents_to_input(account.opening_cents), fmt_eur(account.opening_cents)
    elif field == "tier":
        original = _tier_badge(account.tier, locale)
        options = [(tier, translate(locale, f"tier.{tier}")) for tier in TIERS]
    elif field == "account_type":
        original = translate(locale, f"account_type.{account.account_type}")
        options = [(t, translate(locale, f"account_type.{t}")) for t in ACCOUNT_TYPES]
    elif field == "currency":
        options = [(currency, currency) for currency in CURRENCIES]
    return CellEditor(
        kind=_FIELDS[field].kind,
        value=value,
        original=original,
        patch_url=f"/accounts/{account.id}/field/{field}",
        target="#account-list",
        options=options,
    )


def _render_list(request: Request, api: ApiClient, template: str) -> HTMLResponse:
    context = {
        "account_list": api.accounts(),
        "balances": api.balances(),
        "account_types": ACCOUNT_TYPES,
        "tiers": TIERS,
        "currencies": CURRENCIES,
    }
    return templates.TemplateResponse(request, template, context)


@router.get("", response_class=HTMLResponse)
def list_accounts(request: Request, api: ApiDep) -> HTMLResponse:
    return _render_list(request, api, "pages/accounts.html")


@router.post("", response_class=HTMLResponse)
def create_account(
    request: Request,
    code: Annotated[str, Form()],
    name: Annotated[str, Form()],
    tier: Annotated[str, Form()],
    opening_date: Annotated[str, Form()],
    api: ApiDep,
    account_type: Annotated[str, Form()] = "checking",
    currency: Annotated[str, Form()] = "EUR",
    opening_str: Annotated[str, Form()] = "0",
) -> HTMLResponse:
    api.create_account(
        AccountCreate(
            code=code,
            name=name,
            tier=tier,
            account_type=account_type,
            currency=currency,
            opening_cents=cents(opening_str),
            opening_date=opening_date,
        )
    )
    return _render_list(request, api, "partials/_account_list.html")


def _valuations_context(account_id: int, api: ApiClient) -> dict[str, object]:
    report = api.valuations(account_id)
    return {
        "account_id": account_id,
        "valuation_history": report.history,
        "performance": report.performance,
        "chart_points": to_chart_points([(v.period, v.balance_cents) for v in report.history]),
        "default_period": current_period(),
    }


def _return_context(account_id: int, api: ApiClient) -> dict[str, object]:
    rate = api.expected_yield(account_id).annual_rate
    return {"account_id": account_id, "expected_return": f"{rate * 100:.2f}".replace(".", ",")}


@router.get("/{code}", response_class=HTMLResponse)
def account_detail(code: str, request: Request, api: ApiDep, locale: LocaleDep) -> HTMLResponse:
    try:
        account = api.account_by_code(code)
    except ApiNotFoundError:
        return HTMLResponse(translate(locale, "common.account_not_found"), status_code=404)
    statement = api.statement(account.id)
    return templates.TemplateResponse(
        request,
        "pages/account_detail.html",
        {
            "period": current_period(),
            "fixed_expense_tag": api.settings().fixed_expense_tag,
            "account": account,
            "statement": statement.rows,
            "current": statement,
            "today": date.today().isoformat(),
            "account_list": api.accounts(),
            "note_counts": api.note_counts(),
            "created_by_agents": api.created_by_agents(),
            **suggestions(api),
            **_valuations_context(account.id, api),
            **_return_context(account.id, api),
        },
    )


def _render_valuations(
    request: Request, api: ApiClient, account_id: int, error: str | None = None
) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "partials/_account_valuations.html",
        {
            **_valuations_context(account_id, api),
            "current": api.balance(account_id),
            "oob_balance": True,
            "error": error,
        },
    )


@router.post("/{account_id}/valuations", response_class=HTMLResponse)
def record_account_valuation(
    account_id: int,
    request: Request,
    period: Annotated[str, Form()],
    balance_str: Annotated[str, Form()],
    api: ApiDep,
    locale: LocaleDep,
) -> HTMLResponse:
    try:
        data = AccountValuationCreate(period=period, balance_cents=cents(balance_str))
        api.record_valuation(account_id, data)
    except (ValueError, ApiRefusedError):
        error = translate(locale, "common.invalid_value")
        return rejected(_render_valuations(request, api, account_id, error))
    return _render_valuations(request, api, account_id)


@router.delete("/{account_id}/valuations/{period}", response_class=HTMLResponse)
def delete_account_valuation(
    account_id: int, period: str, request: Request, api: ApiDep
) -> HTMLResponse:
    api.delete_valuation(account_id, period)
    return _render_valuations(request, api, account_id)


@router.post("/{account_id}/expected-return", response_class=HTMLResponse)
def set_expected_return(
    account_id: int,
    request: Request,
    api: ApiDep,
    locale: LocaleDep,
    rate_str: Annotated[str, Form()] = "",
) -> HTMLResponse:
    """An empty field is no return."""
    template = "partials/_expected_return.html"
    try:
        rate = percent(rate_str) if rate_str.strip() else 0.0
        api.set_expected_yield(account_id, ExpectedYieldInput(annual_rate=rate))
    except ValueError:
        error = translate(locale, "account_detail.invalid_return")
        context = {"account_id": account_id, "expected_return": rate_str, "error": error}
        return rejected(templates.TemplateResponse(request, template, context))
    return templates.TemplateResponse(request, template, _return_context(account_id, api))


@router.post("/{account_id}/transactions", response_class=HTMLResponse)
def create_account_transaction(
    account_id: int, request: Request, form: TxnForm, api: ApiDep
) -> HTMLResponse:
    api.create_transaction(form)
    return render_statement(request, api, account_id)


@router.delete("/{account_id}/transactions/{txn_id}", response_class=HTMLResponse)
def delete_account_transaction(
    account_id: int, txn_id: int, request: Request, api: ApiDep
) -> HTMLResponse:
    api.delete_transaction(txn_id)
    return render_statement(request, api, account_id)


@router.get("/{account_id}/field/{field}/edit", response_class=HTMLResponse)
def edit_account_field(
    account_id: int, field: str, request: Request, api: ApiDep, locale: LocaleDep
) -> HTMLResponse:
    if field not in _FIELDS:
        return HTMLResponse("Not found", status_code=404)
    return _editor(api.account(account_id), field, locale).render(request)


@router.patch("/{account_id}/field/{field}", response_class=HTMLResponse)
def patch_account_field(
    account_id: int,
    field: str,
    request: Request,
    api: ApiDep,
    locale: LocaleDep,
    value: Annotated[str, Form()] = "",
) -> HTMLResponse:
    if field not in _FIELDS:
        return HTMLResponse("Not found", status_code=404)
    try:
        changes = AccountUpdate.model_validate(parse_change(_FIELDS, field, value))
        api.update_account(account_id, changes)
    except (ValueError, ApiRefusedError):
        editor = _editor(api.account(account_id), field, locale)
        return editor.render_rejected(request, value, locale)
    return _render_list(request, api, "partials/_account_list.html")
