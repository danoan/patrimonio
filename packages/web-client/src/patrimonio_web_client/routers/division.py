from datetime import date

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from patrimonio_web_client.api import ApiDep
from patrimonio_web_client.dates import date_choice
from patrimonio_web_client.personal_money import personal_charts
from patrimonio_web_client.templates_env import templates

router = APIRouter(prefix="/division")


def _valid_date(raw: str | None) -> str | None:
    """Ignore a half-typed date instead of failing: the page then shows its default."""
    try:
        return date.fromisoformat(raw).isoformat() if raw else None
    except ValueError:
        return None


@router.get("", response_class=HTMLResponse)
def show_division(
    request: Request, api: ApiDep, start: str | None = None, end: str | None = None
) -> HTMLResponse:
    split = api.split(_valid_date(start), _valid_date(end))
    dates = date_choice(split.start_date.isoformat(), split.end_date.isoformat())
    context = {
        "split": split,
        "estimated": [s.person.name for s in split.people if s.estimated_months],
        "personal_charts": personal_charts(api.monthly_splits()),
        **dates,
    }
    return templates.TemplateResponse(request, "pages/division.html", context)
