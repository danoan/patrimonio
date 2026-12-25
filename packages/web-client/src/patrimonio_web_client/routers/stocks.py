from typing import Annotated

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse

from patrimonio_core.models import InstrumentDetail
from patrimonio_core.money import cents_to_input, fmt_eur
from patrimonio_core.schemas import PriceInput, TradeCreate
from patrimonio_web_client.api import ApiClient, ApiDep, ApiNotFoundError
from patrimonio_web_client.forms import MONEY, CellEditor, InvalidInputError, LocaleDep, cents
from patrimonio_web_client.i18n import translate
from patrimonio_web_client.operations import instrument_id_for, trade_row
from patrimonio_web_client.routers.stocks_usd import usd_context
from patrimonio_web_client.templates_env import templates

router = APIRouter(prefix="/stocks")


def _eur_context(api: ApiClient) -> dict[str, object]:
    instruments = api.instruments()
    tickers = {i.id: i.ticker for i in instruments}
    return {
        "positions": api.positions(),
        "trades": [trade_row(t, tickers[t.instrument_id]) for t in api.trades()],
        "eur_tickers": [i.ticker for i in instruments if i.currency == "EUR"],
    }


@router.get("", response_class=HTMLResponse)
def list_stocks(request: Request, api: ApiDep) -> HTMLResponse:
    context = {**_eur_context(api), **usd_context(api)}
    return templates.TemplateResponse(request, "pages/stocks.html", context)


def _render_positions(request: Request, api: ApiClient) -> HTMLResponse:
    context = {"positions": api.positions()}
    return templates.TemplateResponse(request, "partials/_positions.html", context)


@router.post("/trades", response_class=HTMLResponse)
def record_trade(
    request: Request,
    ticker: Annotated[str, Form()],
    kind: Annotated[str, Form()],
    date: Annotated[str, Form()],
    qty: Annotated[int, Form()],
    price_str: Annotated[str, Form()],
    api: ApiDep,
    order_cost_str: Annotated[str, Form()] = "0",
) -> HTMLResponse:
    price_cents, order_cost_cents = cents(price_str), cents(order_cost_str)
    api.record_trade(
        TradeCreate(
            # Last, so that a new ticker is only created for a trade that can be recorded.
            instrument_id=instrument_id_for(ticker, "EUR", api, may_create=kind == "buy"),
            kind=kind,
            date=date,
            qty=qty,
            price_cents=price_cents,
            order_cost_cents=order_cost_cents,
        )
    )
    return templates.TemplateResponse(request, "partials/_eur_section.html", _eur_context(api))


def _price_editor(instrument_id: int, api: ApiClient) -> CellEditor:
    price_cents = api.instrument_price(instrument_id)
    return CellEditor(
        kind=MONEY.kind,
        value="" if price_cents is None else cents_to_input(price_cents),
        original="—" if price_cents is None else fmt_eur(price_cents),
        patch_url=f"/stocks/instruments/{instrument_id}/price",
        target="#positions",
    )


@router.get("/instruments/{instrument_id}/price/edit", response_class=HTMLResponse)
def edit_instrument_price(instrument_id: int, request: Request, api: ApiDep) -> HTMLResponse:
    return _price_editor(instrument_id, api).render(request)


@router.patch("/instruments/{instrument_id}/price", response_class=HTMLResponse)
def patch_instrument_price(
    instrument_id: int,
    request: Request,
    api: ApiDep,
    locale: LocaleDep,
    value: Annotated[str, Form()] = "",
) -> HTMLResponse:
    try:
        price_cents = cents(value)
    except InvalidInputError:
        return _price_editor(instrument_id, api).render_rejected(request, value, locale)
    api.set_instrument_price(instrument_id, PriceInput(price_cents=price_cents))
    return _render_positions(request, api)


def _render_detail(request: Request, template: str, detail: InstrumentDetail) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        template,
        {
            "instrument": detail.instrument,
            "position": detail.position,
            "trades": [trade_row(t, detail.instrument.ticker) for t in detail.trades],
        },
    )


@router.get("/{ticker}", response_class=HTMLResponse)
def stock_detail(ticker: str, request: Request, api: ApiDep, locale: LocaleDep) -> HTMLResponse:
    try:
        detail = api.instrument_detail(ticker)
    except ApiNotFoundError:
        return HTMLResponse(translate(locale, "common.instrument_not_found"), status_code=404)
    return _render_detail(request, "pages/stock_detail.html", detail)


@router.delete("/{ticker}/trades/{trade_id}", response_class=HTMLResponse)
def delete_trade(ticker: str, trade_id: int, request: Request, api: ApiDep) -> HTMLResponse:
    api.delete_trade(trade_id)
    detail = api.instrument_detail(ticker)
    return _render_detail(request, "partials/_instrument_detail.html", detail)
