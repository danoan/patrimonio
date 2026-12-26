"""The personal money of each person, month by month."""

from collections.abc import Sequence
from dataclasses import dataclass

from patrimonio_core.models import Split
from patrimonio_web_client.charts import ChartPoint, to_chart_points


@dataclass(frozen=True)
class PersonalChart:
    name: str
    points: list[ChartPoint]


def personal_charts(splits: Sequence[Split]) -> list[PersonalChart]:
    """One for each person, all on the same scale, from zero. A single month makes no chart."""
    if len(splits) < 2:
        return []
    scale = [0, *(share.personal_cents for split in splits for share in split.people)]
    charts: list[PersonalChart] = []
    for shares in zip(*(split.people for split in splits), strict=True):
        months = [split.start_date.isoformat()[:7] for split in splits]
        series = [(m, s.personal_cents) for m, s in zip(months, shares, strict=True)]
        estimates = {m for m, s in zip(months, shares, strict=True) if s.estimated_months}
        charts.append(
            PersonalChart(shares[0].person.name, to_chart_points(series, scale, estimates))
        )
    return charts
