import logging
from collections.abc import Iterable, Mapping
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from patrimonio_core.errors import DomainError, NotFoundError
from patrimonio_core.storage import Connector
from patrimonio_web_api.routers import (
    accounts,
    agents,
    history,
    household,
    networth,
    payslips,
    recurring,
    stocks,
    transactions,
    usd_events,
)

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")


def _summary(errors: Iterable[Mapping[str, Any]]) -> str:
    parts: list[str] = []
    for error in errors:
        field = ".".join(str(p) for p in error["loc"][1:])
        message = str(error["msg"]).removeprefix("Value error, ")
        parts.append(
            message if error["type"] == "value_error" or not field else f"{field}: {message}"
        )
    return "; ".join(parts)


def _invalid_request(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)
    return JSONResponse({"detail": _summary(exc.errors())}, status_code=422)


def _not_found(_: Request, exc: Exception) -> JSONResponse:
    return JSONResponse({"detail": str(exc)}, status_code=404)


def _rejected(_: Request, exc: Exception) -> JSONResponse:
    return JSONResponse({"detail": str(exc)}, status_code=422)


def create_app(connector: Connector | None = None) -> FastAPI:
    """Without a connector, connect to the one DATABASE_URL names (SQLite by default).

    Errors are always `{"detail": "<message>"}`: 404 if something does not exist, 422 if
    the input is invalid or breaks a domain rule.
    """
    if connector is None:
        from patrimonio_connectors.config import connector_from_env

        connector = connector_from_env()

    app = FastAPI(title="Patrimônio API")
    app.state.connector = connector
    app.add_exception_handler(RequestValidationError, _invalid_request)
    app.add_exception_handler(NotFoundError, _not_found)
    app.add_exception_handler(DomainError, _rejected)
    for module in (
        accounts,
        transactions,
        recurring,
        networth,
        stocks,
        usd_events,
        household,
        payslips,
        agents,
        history,
    ):
        app.include_router(module.router)
    return app
