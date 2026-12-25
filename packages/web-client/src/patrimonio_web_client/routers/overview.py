from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from patrimonio_web_client.api import ApiDep
from patrimonio_web_client.charts import to_chart_points
from patrimonio_web_client.templates_env import templates

router = APIRouter()


@router.get("/", response_class=HTMLResponse)
def overview(request: Request, api: ApiDep) -> HTMLResponse:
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
