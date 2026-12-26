from typing import Annotated

from fastapi import APIRouter, Query, Request
from fastapi.responses import HTMLResponse

from patrimonio_core.models import HistoryEntry
from patrimonio_web_client.api import ApiClient, ApiDep, ApiRefusedError
from patrimonio_web_client.forms import LocaleDep
from patrimonio_web_client.history import details, refusal
from patrimonio_web_client.household import household_context
from patrimonio_web_client.templates_env import local_time, templates

router = APIRouter(prefix="/settings/history")

FEW_CHANGES = 10
_MORE_CHANGES = 50


def history_context(
    api: ApiClient, made_by: str = "", shown: int = FEW_CHANGES
) -> dict[str, object]:
    page = api.history(made_by or None, shown)
    left = page.total - len(page.entries)
    more = _MORE_CHANGES if shown < _MORE_CHANGES else shown + _MORE_CHANGES
    return {
        "history": page,
        "made_by": made_by,
        "shown": shown,
        "few_changes": FEW_CHANGES,
        "left": left,
        "next_shown": more if left else FEW_CHANGES,
    }


Shown = Annotated[int, Query(ge=1)]


@router.get("", response_class=HTMLResponse)
def show_history(
    request: Request, api: ApiDep, made_by: str = "", shown: Shown = FEW_CHANGES
) -> HTMLResponse:
    context = history_context(api, made_by, shown)
    return templates.TemplateResponse(request, "partials/_history.html", context)


@router.get("/{change_id}", response_class=HTMLResponse)
def show_change(change_id: int, request: Request, api: ApiDep, locale: LocaleDep) -> HTMLResponse:
    context = {"details": details(api.change(change_id), locale)}
    return templates.TemplateResponse(request, "partials/_history_details.html", context)


def _changed_settings(undone: HistoryEntry, api: ApiClient) -> dict[str, object]:
    """What the other tabs show, if it is no longer the same."""
    changed = {row.entity for row in undone.rows}
    context: dict[str, object] = {}
    if changed & {"people", "payslips"}:
        context |= household_context(api)
    if "tax_brackets" in changed:
        context["brackets"] = api.income_tax().brackets
    if "settings" in changed:
        household = api.settings()
        context["pfu"] = household.pfu
        context["fixed_expense_tag"] = household.fixed_expense_tag or ""
    return context


@router.post("/{change_id}/undo", response_class=HTMLResponse)
def undo_change(
    change_id: int,
    request: Request,
    api: ApiDep,
    locale: LocaleDep,
    made_by: str = "",
    shown: Shown = FEW_CHANGES,
) -> HTMLResponse:
    undone = api.change(change_id)
    try:
        api.undo(change_id)
    except ApiRefusedError:
        blocker = api.undo_blocker(change_id)
        if blocker is None:
            raise
        at = local_time(blocker.change.change.at) if blocker.change else ""
        return HTMLResponse(refusal(blocker, locale, at), status_code=422)
    context = {**history_context(api, made_by, shown), **_changed_settings(undone, api)}
    return templates.TemplateResponse(request, "partials/_undone.html", context)
