import pytest

from patrimonio_web_client.charts import to_chart_points

pytestmark = pytest.mark.unit


def test_no_points() -> None:
    assert to_chart_points([]) == []


def test_single_point_is_centred_horizontally() -> None:
    [point] = to_chart_points([("2024-01", 100)])
    assert (point.period, point.value, point.x_pct, point.y_pct) == ("2024-01", 100, 50.0, 100.0)


def test_points_span_the_whole_chart() -> None:
    points = to_chart_points([("2024-01", 1000), ("2024-02", 1500), ("2024-03", 2000)])
    assert [p.x_pct for p in points] == [0.0, 50.0, 100.0]
    assert [p.y_pct for p in points] == [100.0, 50.0, 0.0]
