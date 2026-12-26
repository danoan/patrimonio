from typing import Annotated

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from patrimonio_core.money import cents_to_input, fmt_usd
from patrimonio_core.schemas import UsdEventCreate, UsdEventUpdate
from patrimonio_web_client.api import ApiClient, ApiDep, ApiRefusedError
from patrimonio_web_client.forms import (
    DATE,
    MONEY,
    NUMBER,
    SELECT,
    TEXT,
    WHOLE_NUMBER,
    CellEditor,
    InvalidInputError,
    LocaleDep,
    cents,
    number,
    parse_change,
)
from patrimonio_web_client.i18n import translate
from patrimonio_web_client.operations import event_row, instrument_id_for
from patrimonio_web_client.templates_env import templates

router = APIRouter(prefix="/stocks-usd")

_FIELDS = {
    "date": DATE,
    "kind": SELECT,
    "ticker": TEXT,
    "qty": WHOLE_NUMBER,
    "gross_usd_cents": MONEY,
    "net_usd_cents": MONEY,
    "fx_eur_per_usd": NUMBER,
}


def usd_context(api: ApiClient) -> dict[str, object]:
    report = api.usd_report()
    instruments = api.instruments()
    tickers = {i.id: i.ticker for i in instruments}
    return {
        "events": [event_row(event, tickers) for event in report.events],
        "totals": report.totals,
        "usd_tickers": [i.ticker for i in instruments if i.currency == "USD"],
    }


def _render_section(request: Request, api: ApiClient) -> HTMLResponse:
    return templates.TemplateResponse(request, "partials/_usd_section.html", usd_context(api))


@router.get("")
def show_usd_tab() -> RedirectResponse:
    """The address of this page before it became a tab."""
    return RedirectResponse("/stocks#usd")


@router.post("/events", response_class=HTMLResponse)
def record_event(
    request: Request,
    date: Annotated[str, Form()],
    kind: Annotated[str, Form()],
    ticker: Annotated[str, Form()],
    qty: Annotated[int, Form(ge=1)],
    gross_str: Annotated[str, Form()],
    net_str: Annotated[str, Form()],
    fx_str: Annotated[str, Form()],
    api: ApiDep,
) -> HTMLResponse:
    event = UsdEventCreate(
        date=date,
        kind=kind,
        qty=qty,
        gross_usd_cents=cents(gross_str),
        net_usd_cents=cents(net_str),
        fx_eur_per_usd=number(fx_str),
    )
    # Last, so that a new ticker is only created for an event that can be recorded.
    instrument_id = instrument_id_for(ticker, "USD", api)
    api.record_usd_event(event.model_copy(update={"instrument_id": instrument_id}))
    return _render_section(request, api)


def _editor(event_id: int, field: str, api: ApiClient, locale: str) -> CellEditor:
    event = api.usd_event(event_id)
    if field == "ticker":
        stored = next((i.ticker for i in api.instruments() if i.id == event.instrument_id), None)
    else:
        stored = getattr(event, field)
    value, original = ("", "—") if stored is None else (str(stored), str(stored))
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
    return _editor(event_id, field, api, locale).render(request)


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
        if field == "ticker":
            changes = UsdEventUpdate(instrument_id=instrument_id_for(value, "USD", api))
        else:
            changes = UsdEventUpdate.model_validate(parse_change(_FIELDS, field, value))
        api.update_usd_event(event_id, changes)
    except InvalidInputError as exc:
        editor = _editor(event_id, field, api, locale)
        return editor.render_rejected(request, value, locale, exc.key)
    except (ValueError, ApiRefusedError):
        return _editor(event_id, field, api, locale).render_rejected(request, value, locale)
    return _render_section(request, api)
