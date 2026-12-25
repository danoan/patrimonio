from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import HTMLResponse
from sqlmodel import Session

from app.db import get_session
from app.services import division
from app.templates_env import templates

router = APIRouter(prefix="/division")


def _parse_date(raw: str | None) -> date | None:
    try:
        return date.fromisoformat(raw) if raw else None
    except ValueError:
        return None


@router.get("", response_class=HTMLResponse)
def show_division(
    request: Request,
    start: Annotated[str | None, Query()] = None,
    end: Annotated[str | None, Query()] = None,
    session: Session = Depends(get_session),
) -> HTMLResponse:
    split = division.compute_split(session, _parse_date(start), _parse_date(end))
    return templates.TemplateResponse(
        request,
        "pages/division.html",
        {"split": split},
    )
