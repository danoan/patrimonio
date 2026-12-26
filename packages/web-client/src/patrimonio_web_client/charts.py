from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class ChartPoint:
    period: str
    value: int
    x_pct: float  # 0–100, for SVG positioning
    y_pct: float  # 0–100, inverted (0 = top in SVG)


def to_chart_points(series: Sequence[tuple[str, int]]) -> list[ChartPoint]:
    """Convert (period, value) pairs to normalised SVG coordinates."""
    if not series:
        return []
    values = [value for _, value in series]
    lowest = min(values)
    span = max(values) - lowest or 1
    last = len(series) - 1
    return [
        ChartPoint(
            period=period,
            value=value,
            x_pct=i / last * 100 if last else 50.0,
            y_pct=(1 - (value - lowest) / span) * 100,
        )
        for i, (period, value) in enumerate(series)
    ]
