from typing import Annotated

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse

from patrimonio_core.models import UsdEvent
from patrimonio_core.money import cents_to_input, fmt_usd
from patrimonio_core.schemas import UsdEventCreate, UsdEventUpdate
from patrimonio_web_client.api import ApiClient, ApiDep, ApiRefusedError
from patrimonio_web_client.forms import (
    DATE,
    MONEY,
    NUMBER,
    SELECT,
    CellEditor,
    LocaleDep,
    OptionalForm,
    cents,
    number,
    optional_int,
    parse_change,
)
from patrimonio_web_client.i18n import translate
from patrimonio_web_client.templates_env import templates

router = APIRouter(prefix="/stocks-usd")

_FIELDS = {
    "date": DATE,
    "kind": SELECT,
    "gross_usd_cents": MONEY,
    "net_usd_cents": MONEY,
    "fx_eur_per_usd": NUMBER,
}


def _render(request: Request, template: str, api: ApiClient, **extra: object) -> HTMLResponse:
    report = api.usd_report()
    context = {"events": report.events, "totals": report.totals, **extra}
    return templates.TemplateResponse(request, template, context)


@router.get("", response_class=HTMLResponse)
def list_stocks_usd(request: Request, api: ApiDep) -> HTMLResponse:
    return _render(request, "pages/stocks_usd.html", api, instruments=api.instruments("USD"))


@router.post("/events", response_class=HTMLResponse)
def record_event(
    request: Request,
    date: Annotated[str, Form()],
    kind: Annotated[str, Form()],
    gross_str: Annotated[str, Form()],
    net_str: Annotated[str, Form()],
    fx_str: Annotated[str, Form()],
    api: ApiDep,
    instrument_id: OptionalForm = None,
) -> HTMLResponse:
    api.record_usd_event(
        UsdEventCreate(
            instrument_id=optional_int(instrument_id),
            date=date,
            kind=kind,
            gross_usd_cents=cents(gross_str),
            net_usd_cents=cents(net_str),
            fx_eur_per_usd=number(fx_str),
        )
    )
    return _render(request, "partials/_usd_section.html", api)


def _editor(event: UsdEvent, field: str, locale: str) -> CellEditor:
    value = original = str(getattr(event, field))
    options: list[tuple[str, str]] = []
    if field in ("gross_usd_cents", "net_usd_cents"):
        amount: int = getattr(event, field)
        value, original = cents_to_input(amount), fmt_usd(amount)
    elif field == "kind":
        original = translate(locale, f"usd_kind.{event.kind}")
        options = [(k, translate(locale, f"usd_kind.{k}")) for k in ("vesting", "sale")]
    return CellEditor(
        kind=_FIELDS[field].kind,
        value=value,
        original=original,
        patch_url=f"/stocks-usd/events/{event.id}/field/{field}",
        target="#usd-section",
        options=options,
    )


@router.get("/events/{event_id}/field/{field}/edit", response_class=HTMLResponse)
def edit_event_field(
    event_id: int, field: str, request: Request, api: ApiDep, locale: LocaleDep
) -> HTMLResponse:
    if field not in _FIELDS:
        return HTMLResponse("Not found", status_code=404)
    return _editor(api.usd_event(event_id), field, locale).render(request)


@router.patch("/events/{event_id}/field/{field}", response_class=HTMLResponse)
def patch_event_field(
    event_id: int,
    field: str,
    request: Request,
    api: ApiDep,
    locale: LocaleDep,
    value: Annotated[str, Form()] = "",
) -> HTMLResponse:
    if field not in _FIELDS:
        return HTMLResponse("Not found", status_code=404)
    try:
        changes = UsdEventUpdate.model_validate(parse_change(_FIELDS, field, value))
        api.update_usd_event(event_id, changes)
    except (ValueError, ApiRefusedError):
        editor = _editor(api.usd_event(event_id), field, locale)
        return editor.render_rejected(request, value, locale)
    return _render(request, "partials/_usd_section.html", api)
