from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from patrimonio_web_client.api import ApiClient, ApiDep
from patrimonio_web_client.charts import to_chart_points
from patrimonio_web_client.templates_env import templates

router = APIRouter()


DEFAULT_MONTHS = 24


def _projection_context(api: ApiClient, months: int) -> dict[str, object]:
    projections = api.projection(months)
    return {
        "projections": projections,
        "projection_points": to_chart_points([(p.period, p.grand_total) for p in projections]),
        "months": months,
    }


@router.get("/", response_class=HTMLResponse)
def overview(request: Request, api: ApiDep, months: int = DEFAULT_MONTHS) -> HTMLResponse:
    networth = api.networth()
    return templates.TemplateResponse(
        request,
        "pages/overview.html",
        {
            "tier_totals": networth.tier_totals,
            "grand_total": networth.grand_total,
            "recent_txns": api.recent_transactions(limit=10),
            "chart_points": to_chart_points(
                [(month.period, month.grand_total) for month in api.networth_history()]
            ),
            **_projection_context(api, months),
        },
    )


@router.get("/partials/kpis", response_class=HTMLResponse)
def kpis_partial(request: Request, api: ApiDep) -> HTMLResponse:
    networth = api.networth()
    return templates.TemplateResponse(
        request,
        "partials/_kpis.html",
        {"tier_totals": networth.tier_totals, "grand_total": networth.grand_total},
    )


@router.get("/partials/projection", response_class=HTMLResponse)
def projection_partial(request: Request, api: ApiDep, months: int = DEFAULT_MONTHS) -> HTMLResponse:
    context = _projection_context(api, months)
    return templates.TemplateResponse(request, "partials/_projection.html", context)


@router.get("/projection")
def show_projection(months: int = DEFAULT_MONTHS) -> RedirectResponse:
    """The address of the projection when it had its own page."""
    return RedirectResponse(f"/?months={months}#projection")
