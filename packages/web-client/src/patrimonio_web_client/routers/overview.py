from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from patrimonio_core.periods import period_bounds, shift_period
from patrimonio_web_client.api import ApiClient, ApiDep
from patrimonio_web_client.charts import to_chart_points
from patrimonio_web_client.dates import valid_month
from patrimonio_web_client.expenses import expenses_by_currency, missing_expenses
from patrimonio_web_client.templates_env import templates

router = APIRouter()


DEFAULT_MONTHS = 24


def _projection_context(api: ApiClient, months: int) -> dict[str, object]:
    projection = api.projection(months)
    cautious = [(p.period, p.cautious_total) for p in projection.months]
    expected = [(p.period, p.grand_total) for p in projection.months]
    optimistic = [(p.period, p.optimistic_total) for p in projection.months]
    scale = [value for _, value in cautious + optimistic]
    return {
        "projection": projection,
        "projection_points": to_chart_points(expected, scale),
        "cautious_points": to_chart_points(cautious, scale),
        "optimistic_points": to_chart_points(optimistic, scale),
        "months": months,
    }


def _expenses_context(api: ApiClient, month: str | None) -> dict[str, object]:
    period = valid_month(month)
    start, end = (day.isoformat() for day in period_bounds(period))
    summary = api.expenses_by_category(start, end)
    return {
        "expense_tag": summary.expense_tag,
        "expenses": expenses_by_currency(summary, api.category_groups(), api.split(start, end)),
        "missing_expenses": missing_expenses(summary),
        "expenses_month": period,
        "expenses_start": start,
        "expenses_end": end,
        "previous_month": shift_period(period, -1),
        "next_month": shift_period(period, 1),
    }


@router.get("/", response_class=HTMLResponse)
def overview(
    request: Request, api: ApiDep, months: int = DEFAULT_MONTHS, month: str | None = None
) -> HTMLResponse:
    networth = api.networth()
    return templates.TemplateResponse(
        request,
        "pages/overview.html",
        {
            "tier_totals": networth.tier_totals,
            "grand_total": networth.grand_total,
            "chart_points": to_chart_points(
                [(month.period, month.grand_total) for month in api.networth_history()]
            ),
            **_expenses_context(api, month),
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


@router.get("/partials/expenses", response_class=HTMLResponse)
def expenses_partial(request: Request, api: ApiDep, month: str | None = None) -> HTMLResponse:
    context = _expenses_context(api, month)
    return templates.TemplateResponse(request, "partials/_category_expenses.html", context)


@router.get("/partials/projection", response_class=HTMLResponse)
def projection_partial(request: Request, api: ApiDep, months: int = DEFAULT_MONTHS) -> HTMLResponse:
    context = _projection_context(api, months)
    return templates.TemplateResponse(request, "partials/_projection.html", context)


@router.get("/projection")
def show_projection(months: int = DEFAULT_MONTHS) -> RedirectResponse:
    """The address of the projection when it had its own page."""
    return RedirectResponse(f"/?months={months}#projection")
