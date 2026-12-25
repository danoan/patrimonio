import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError

from app.db import create_db_and_tables
from app.routers import (
    accounts,
    division,
    income_tax,
    locale,
    overview,
    projection,
    recurring,
    settings,
    stocks,
    stocks_usd,
    transactions,
)

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncGenerator[None, None]:
    create_db_and_tables()
    logger.info("Database ready")
    yield


app = FastAPI(title="Patrimônio", docs_url=None, redoc_url=None, lifespan=lifespan)


@app.exception_handler(ValidationError)
def validation_error_handler(request: Request, exc: ValidationError) -> PlainTextResponse:
    """Form-schema failures raised inside routers become a 422 with a readable message."""
    message = "; ".join(str(err["msg"]).removeprefix("Value error, ") for err in exc.errors())
    return PlainTextResponse(message, status_code=422)


# Static files
static_path = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=str(static_path)), name="static")

# Register routers
app.include_router(overview.router)
app.include_router(transactions.router)
app.include_router(recurring.router)
app.include_router(accounts.router)
app.include_router(stocks.router)
app.include_router(stocks_usd.router)
app.include_router(division.router)
app.include_router(projection.router)
app.include_router(income_tax.router)
app.include_router(settings.router)
app.include_router(locale.router)
