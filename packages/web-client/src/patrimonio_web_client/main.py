import logging
from pathlib import Path
from typing import Any

import httpx2
from fastapi import FastAPI, Request
from fastapi.responses import PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError

from patrimonio_web_client.api import ApiClient, ApiError, ApiRefusedError
from patrimonio_web_client.config import Settings
from patrimonio_web_client.forms import InvalidInputError
from patrimonio_web_client.i18n import resolve_locale, translate
from patrimonio_web_client.routers import (
    accounts,
    agents,
    division,
    history,
    income_tax,
    locale,
    overview,
    payslips,
    recurring,
    settings,
    stocks,
    stocks_usd,
    transactions,
)

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
logging.getLogger("httpx2").setLevel(logging.WARNING)  # one line per API call otherwise
logger = logging.getLogger(__name__)


class _StaticFiles(StaticFiles):
    """Browsers ask each time if a file has changed. On their own, they would mix old styles with
    new pages for some time after an update."""

    def file_response(self, *args: Any, **kwargs: Any) -> Response:
        response = super().file_response(*args, **kwargs)
        response.headers["Cache-Control"] = "no-cache"
        return response


def _message(request: Request, key: str) -> str:
    return translate(resolve_locale(request.cookies.get("locale")), key)


# A 422 body is shown to the user as is (see app.js).


def _invalid_input(request: Request, exc: Exception) -> PlainTextResponse:
    assert isinstance(exc, InvalidInputError)
    return PlainTextResponse(_message(request, exc.key), status_code=422)


def _invalid_form(_: Request, exc: Exception) -> PlainTextResponse:
    assert isinstance(exc, ValidationError)
    message = "; ".join(str(err["msg"]).removeprefix("Value error, ") for err in exc.errors())
    return PlainTextResponse(message, status_code=422)


def _api_error(request: Request, exc: Exception) -> PlainTextResponse:
    assert isinstance(exc, ApiError)
    if isinstance(exc, ApiRefusedError):
        return PlainTextResponse(exc.detail, status_code=exc.status)
    logger.error("The API failed: %s", exc)
    return PlainTextResponse(_message(request, "common.error_generic"), status_code=502)


def _api_unreachable(request: Request, exc: Exception) -> PlainTextResponse:
    logger.error("The API did not answer: %r", exc)
    return PlainTextResponse(_message(request, "common.service_unavailable"), status_code=503)


def create_app(http: httpx2.Client | None = None) -> FastAPI:
    """`http` is a client for the web API; by default, one for the address in API_URL."""
    config = Settings()
    if http is None:
        http = httpx2.Client(base_url=config.api_url, timeout=30)

    app = FastAPI(title="Patrimônio", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.api = ApiClient(http)
    app.state.mcp_url = config.mcp_url
    app.add_exception_handler(InvalidInputError, _invalid_input)
    app.add_exception_handler(ValidationError, _invalid_form)
    app.add_exception_handler(ApiError, _api_error)
    app.add_exception_handler(httpx2.TransportError, _api_unreachable)

    static_path = Path(__file__).parent / "static"
    app.mount("/static", _StaticFiles(directory=static_path), name="static")
    for module in (
        overview,
        transactions,
        recurring,
        accounts,
        stocks,
        stocks_usd,
        division,
        income_tax,
        settings,
        payslips,
        agents,
        history,
        locale,
    ):
        app.include_router(module.router)
    return app
