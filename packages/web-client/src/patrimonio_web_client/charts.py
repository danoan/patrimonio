import math
from collections.abc import Collection, Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class ChartPoint:
    period: str
    value: int
    x_pct: float  # 0–100, for SVG positioning
    y_pct: float  # 0–100, inverted (0 = top in SVG)
    is_estimate: bool = False


def to_chart_points(
    series: Sequence[tuple[str, int]],
    scale: Sequence[int] = (),
    estimates: Collection[str] = (),
) -> list[ChartPoint]:
    """Convert (period, value) pairs to normalised SVG coordinates.

    `scale` has the values of all the charts to be compared with this one, and `estimates` the
    periods whose value is one.
    """
    if not series:
        return []
    values = [*scale, *(value for _, value in series)]
    lowest = min(values)
    span = max(values) - lowest or 1
    last = len(series) - 1
    return [
        ChartPoint(
            period=period,
            value=value,
            x_pct=i / last * 100 if last else 50.0,
            y_pct=(1 - (value - lowest) / span) * 100,
            is_estimate=period in estimates,
        )
        for i, (period, value) in enumerate(series)
    ]


def pie_slices(values: Sequence[int]) -> list[str]:
    """The path of each value in a circle of radius 1 around 0,0, clockwise from the top.

    It is empty for a value of 0. There must be one above it.
    """
    total = sum(values)
    paths: list[str] = []
    before = 0
    for value in values:
        start, end = (math.tau * part / total for part in (before, before + value))
        before += value
        if value == 0:
            paths.append("")
        elif value == total:  # an arc cannot end where it starts
            paths.append("M0,-1 A1,1 0 1 1 0,1 A1,1 0 1 1 0,-1 Z")
        else:
            x1, y1, x2, y2 = math.sin(start), -math.cos(start), math.sin(end), -math.cos(end)
            is_large = int(end - start > math.pi)
            paths.append(f"M0,0 L{x1:.4f},{y1:.4f} A1,1 0 {is_large} 1 {x2:.4f},{y2:.4f} Z")
    return paths
