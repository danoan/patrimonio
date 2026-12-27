from dataclasses import dataclass, replace
from datetime import date, timedelta
from typing import Annotated
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Form, Query, Request
from fastapi.responses import HTMLResponse

from patrimonio_core.models import Txn, TxnFilter
from patrimonio_core.money import cents_to_input, fmt_eur
from patrimonio_core.periods import current_period, period_bounds
from patrimonio_core.schemas import TxnCreate, TxnNoteCreate, TxnResolution, TxnUpdate
from patrimonio_web_client.api import ApiClient, ApiDep, ApiNotFoundError, ApiRefusedError
from patrimonio_web_client.dates import date_choice
from patrimonio_web_client.flows import signed_eur
from patrimonio_web_client.forms import (
    DATE,
    MONEY,
    SELECT,
    SUGGESTIONS,
    TEXT,
    CellEditor,
    EditableField,
    InvalidInputError,
    LocaleDep,
    OptionalForm,
    cents,
    optional_int,
    parse_change,
    rejected,
)
from patrimonio_web_client.i18n import translate
from patrimonio_web_client.rules import rules_context
from patrimonio_web_client.suggestions import suggestions
from patrimonio_web_client.templates_env import templates

router = APIRouter(prefix="/transactions")

# Rows of the ledger: at first, and then with each click on its last row (as in app.js).
FEW_ROWS = 5
MORE_ROWS = 20

_MANY = 500  # entries in a single day

_ACCOUNT = EditableField(SELECT.kind, optional_int)
_FIELDS = {
    "date": DATE,
    "category": TEXT,
    "comment": TEXT,
    "tags": TEXT,
    "amount_cents": MONEY,
    "from_account": _ACCOUNT,
    "to_account": _ACCOUNT,
}


def _read_txn_form(
    date: Annotated[str, Form()],
    amount_str: Annotated[str, Form()],
    from_account: OptionalForm = None,
    to_account: OptionalForm = None,
    category: OptionalForm = None,
    comment: OptionalForm = None,
    tags: OptionalForm = None,
    needs_resolution: Annotated[bool, Form()] = False,
) -> TxnCreate:
    return TxnCreate(
        date=date,
        from_account=optional_int(from_account),
        to_account=optional_int(to_account),
        amount_cents=cents(amount_str),
        category=category,
        comment=comment,
        tags=tags,
        needs_resolution=needs_resolution,
    )


TxnForm = Annotated[TxnCreate, Depends(_read_txn_form)]


@dataclass(frozen=True)
class TxnView:
    """The table a transaction was acted on from, which is rendered again afterwards:
    the ledger (with its dates, filters and number of rows) or one account's statement."""

    view: str = "ledger"
    shown: Annotated[int, Query(ge=1)] = FEW_ROWS
    date_from: str | None = None
    date_to: str | None = None
    q: str | None = None
    category: str | None = None
    account: str | None = None  # blank for all of them
    group: str | None = None  # "account", or a list if it is anything else
    account_id: int | None = None  # of the statement

    @property
    def target(self) -> str:
        return "#ledger" if self.view == "ledger" else "#account-statement"

    @property
    def chosen(self) -> TxnFilter:
        return TxnFilter(
            date_from=self.date_from,
            date_to=self.date_to,
            text=self.q,
            category=self.category,
            account_id=optional_int(self.account),
        )

    @property
    def query_string(self) -> str:
        if self.view == "statement":
            return "?" + urlencode({"view": self.view, "account_id": self.account_id})
        # Blank dates mean all of them, while no dates mean the current month.
        dates = {"date_from": self.date_from or "", "date_to": self.date_to or ""}
        filters = {
            "q": self.q,
            "category": self.category,
            "account": self.account,
            "group": self.group,
        }
        filters = {name: value for name, value in filters.items() if value}
        return "?" + urlencode({"view": self.view, **dates, **filters, "shown": self.shown})

    def with_more(self) -> "TxnView":
        return replace(self, shown=MORE_ROWS if self.shown < MORE_ROWS else self.shown + MORE_ROWS)

    def including(self, txn: Txn, api: ApiClient) -> "TxnView | None":
        """With enough rows to see this transaction, or None if the dates or filters exclude it."""
        chosen = self.chosen
        if not (chosen.date_from or "") <= txn.date <= (chosen.date_to or txn.date):
            return None
        same_day = chosen.model_copy(update={"date_from": txn.date, "date_to": txn.date})
        if txn.id not in {t.id for t in api.transactions(same_day, _MANY)[0]}:
            return None
        next_day = (date.fromisoformat(txn.date) + timedelta(days=1)).isoformat()
        _, newer = api.transactions(chosen.model_copy(update={"date_from": next_day}), 1)
        view = self
        while view.shown <= newer:
            view = view.with_more()
        return view

    def render(self, request: Request, api: ApiClient) -> HTMLResponse:
        if self.view != "statement":
            context = _ledger_context(api, self)
            return templates.TemplateResponse(request, "partials/_ledger.html", context)
        if self.account_id is None:
            return HTMLResponse("account_id required", status_code=400)
        return render_statement(request, api, self.account_id)


ViewDep = Annotated[TxnView, Depends()]


def render_statement(request: Request, api: ApiClient, account_id: int) -> HTMLResponse:
    statement = api.statement(account_id)
    return templates.TemplateResponse(
        request,
        "partials/_account_statement.html",
        {
            "account_id": account_id,
            "statement": statement.rows,
            "current": statement,
            "today": date.today().isoformat(),
            "oob_balance": True,
            "note_counts": api.note_counts(),
            "created_by_agents": api.created_by_agents(),
        },
    )


def _ledger_context(api: ApiClient, view: TxnView) -> dict[str, object]:
    accounts = api.accounts(active_only=False)
    by_account = view.group == "account"
    txns, total = ([], 0) if by_account else api.transactions(view.chosen, view.shown)
    next_view = view.with_more() if len(txns) < total else replace(view, shown=FEW_ROWS)
    return {
        "by_account": by_account,
        "account_flows": api.flows_by_account(view.chosen) if by_account else [],
        "txns": txns,
        "total": total,
        "few_rows": FEW_ROWS,
        "today": date.today().isoformat(),
        "view_query": view.query_string,
        "filters": {"q": view.q or "", "category": view.category, "account": view.account},
        **suggestions(api),
        "more_url": f"/transactions{next_view.query_string}",
        "pending_txns": api.pending_transactions(),
        **date_choice(view.date_from, view.date_to, next_month=True),
        "account_list": [a for a in accounts if a.active],
        "account_names": {a.id: a.name for a in accounts},
        "note_counts": api.note_counts(),
        "created_by_agents": api.created_by_agents(),
    }


@router.get("", response_class=HTMLResponse)
def list_transactions(request: Request, view: ViewDep, api: ApiDep) -> HTMLResponse:
    if view.date_from is None and view.date_to is None:
        first, last = period_bounds(current_period())
        view = replace(view, date_from=first.isoformat(), date_to=last.isoformat())
    context = _ledger_context(api, view)
    if request.headers.get("HX-Request") == "true":
        return templates.TemplateResponse(request, "partials/_ledger.html", context)
    context |= rules_context(api)
    return templates.TemplateResponse(request, "pages/transactions.html", context)


@router.post("", response_class=HTMLResponse)
def create_transaction(request: Request, form: TxnForm, view: ViewDep, api: ApiDep) -> HTMLResponse:
    txn = api.create_transaction(form)
    if view.view != "ledger" or txn.needs_resolution:
        return view.render(request, api)
    including = view.including(txn, api)
    response = (including or view).render(request, api)
    if including is None:
        response.headers["X-Message"] = "savedElsewhere"
    return response


@router.delete("/{txn_id}", response_class=HTMLResponse)
def delete_transaction(txn_id: int, request: Request, view: ViewDep, api: ApiDep) -> HTMLResponse:
    api.delete_transaction(txn_id)
    return view.render(request, api)


# --- In-place edit ---


def _editor(txn: Txn, field: str, view: TxnView, api: ApiClient, locale: str) -> CellEditor:
    options: list[tuple[str, str]] = []
    if field == "amount_cents":
        value = cents_to_input(txn.amount_cents)
        original = signed_eur(txn) if view.view == "ledger" else fmt_eur(txn.amount_cents)
    elif field in ("from_account", "to_account"):
        account_id = getattr(txn, field)
        accounts = [a for a in api.accounts(active_only=False) if a.active or a.id == account_id]
        value = str(account_id or "")
        original = {a.id: a.name for a in accounts}.get(account_id, "—")
        options = [("", translate(locale, "common.placeholder.external"))]
        options += [(str(a.id), a.name) for a in accounts]
    else:
        value = getattr(txn, field) or ""
        original = value or "—"
    return CellEditor(
        kind=_FIELDS[field].kind,
        value=value,
        original=original,
        patch_url=f"/transactions/{txn.id}/field/{field}{view.query_string}",
        target=view.target,
        options=options,
        suggestions=SUGGESTIONS.get(field),
    )


@router.get("/{txn_id}/field/{field}/edit", response_class=HTMLResponse)
def edit_transaction_field(
    txn_id: int, field: str, request: Request, view: ViewDep, api: ApiDep, locale: LocaleDep
) -> HTMLResponse:
    if field not in _FIELDS:
        return HTMLResponse("Not found", status_code=404)
    return _editor(api.transaction(txn_id), field, view, api, locale).render(request)


@router.patch("/{txn_id}/field/{field}", response_class=HTMLResponse)
def patch_transaction_field(
    txn_id: int,
    field: str,
    request: Request,
    view: ViewDep,
    api: ApiDep,
    locale: LocaleDep,
    value: Annotated[str, Form()] = "",
) -> HTMLResponse:
    if field not in _FIELDS:
        return HTMLResponse("Not found", status_code=404)
    try:
        changes = TxnUpdate.model_validate(parse_change(_FIELDS, field, value))
        api.update_transaction(txn_id, changes)
    except (ValueError, ApiRefusedError):
        editor = _editor(api.transaction(txn_id), field, view, api, locale)
        error = "ledger.account_required" if editor.options else "common.invalid_value"
        return editor.render_rejected(request, value, locale, error)
    return view.render(request, api)


# --- Resolution ---


@router.patch("/{txn_id}/needs-resolution", response_class=HTMLResponse)
def patch_needs_resolution(
    txn_id: int, request: Request, view: ViewDep, api: ApiDep, needs_resolution: bool = False
) -> HTMLResponse:
    api.update_transaction(txn_id, TxnUpdate(needs_resolution=needs_resolution))
    return view.render(request, api)


def _pair_label(txn_id: int, api: ApiClient) -> str | None:
    try:
        txn = api.transaction(txn_id)
    except ApiNotFoundError:
        return None
    return f"{txn.date} — {txn.comment or txn.category or '—'} — {fmt_eur(txn.amount_cents)}"


def _render_resolve_modal(
    request: Request,
    api: ApiClient,
    view: TxnView,
    txn: Txn,
    pair_id: int | None,
    error: str | None = None,
) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "partials/_resolve_modal.html",
        {
            "txn": txn,
            "current_pair_label": _pair_label(pair_id, api) if pair_id else None,
            "resolve_url": f"/transactions/{txn.id}/resolve{view.query_string}",
            "target": view.target,
            "error": error,
        },
    )


@router.get("/{txn_id}/resolve/edit", response_class=HTMLResponse)
def edit_resolution(txn_id: int, request: Request, view: ViewDep, api: ApiDep) -> HTMLResponse:
    txn = api.transaction(txn_id)
    return _render_resolve_modal(request, api, view, txn, txn.resolved_txn_id)


@router.get("/{txn_id}/resolve/candidates", response_class=HTMLResponse)
def list_resolution_candidates(
    txn_id: int, request: Request, api: ApiDep, q: str = ""
) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "partials/_pair_candidates.html",
        {"candidates": api.search_transactions(q, exclude_id=txn_id)},
    )


@router.post("/{txn_id}/resolve", response_class=HTMLResponse)
def resolve_transaction(
    txn_id: int,
    request: Request,
    view: ViewDep,
    api: ApiDep,
    locale: LocaleDep,
    resolved_txn_id: OptionalForm = None,
    resolution_note: OptionalForm = None,
) -> HTMLResponse:
    txn = api.transaction(txn_id)
    pair_id: int | None = None
    try:
        pair_id = optional_int(resolved_txn_id)
        api.resolve_transaction(
            txn_id, TxnResolution(resolved_txn_id=pair_id, resolution_note=resolution_note)
        )
    except (InvalidInputError, ApiRefusedError):
        error = translate(locale, "resolution.error_required")
        response = _render_resolve_modal(request, api, view, txn, pair_id, error)
        response.headers["HX-Retarget"] = "#resolve-modal-container"
        response.headers["HX-Reswap"] = "innerHTML"
        return rejected(response)
    return view.render(request, api)


@router.delete("/{txn_id}/resolve", response_class=HTMLResponse)
def unresolve_transaction(
    txn_id: int, request: Request, view: ViewDep, api: ApiDep
) -> HTMLResponse:
    api.unresolve_transaction(txn_id)
    return view.render(request, api)


# --- Notes ---


def _render_notes(
    request: Request, api: ApiClient, view: TxnView, txn_id: int, error: str | None = None
) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "partials/_notes_modal.html",
        {"txn_id": txn_id, "notes": api.notes(txn_id), "qs": view.query_string, "error": error},
    )


@router.get("/{txn_id}/notes", response_class=HTMLResponse)
def list_notes(txn_id: int, request: Request, view: ViewDep, api: ApiDep) -> HTMLResponse:
    return _render_notes(request, api, view, txn_id)


@router.post("/{txn_id}/notes", response_class=HTMLResponse)
def add_note(
    txn_id: int,
    request: Request,
    view: ViewDep,
    api: ApiDep,
    locale: LocaleDep,
    text: Annotated[str, Form()] = "",
) -> HTMLResponse:
    if not text.strip():
        error = translate(locale, "common.invalid_value")
        return rejected(_render_notes(request, api, view, txn_id, error))
    api.add_note(txn_id, TxnNoteCreate(text=text))
    return _render_notes(request, api, view, txn_id)


@router.delete("/{txn_id}/notes/{note_id}", response_class=HTMLResponse)
def delete_note(
    txn_id: int, note_id: int, request: Request, view: ViewDep, api: ApiDep
) -> HTMLResponse:
    api.delete_note(note_id)
    return _render_notes(request, api, view, txn_id)
