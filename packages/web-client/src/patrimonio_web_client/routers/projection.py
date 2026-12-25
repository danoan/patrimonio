from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from patrimonio_web_client.api import ApiDep
from patrimonio_web_client.charts import to_chart_points
from patrimonio_web_client.templates_env import templates

router = APIRouter(prefix="/projection")


@router.get("", response_class=HTMLResponse)
def show_projection(request: Request, api: ApiDep, months: int = 24) -> HTMLResponse:
    projections = api.projection(months)
    return templates.TemplateResponse(
        request,
        "pages/projection.html",
        {
            "projections": projections,
            "chart_points": to_chart_points([(p.period, p.grand_total) for p in projections]),
            "months": months,
        },
    )
