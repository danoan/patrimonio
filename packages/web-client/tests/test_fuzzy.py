import pytest

from patrimonio_web_client.fuzzy import search

pytestmark = pytest.mark.unit

_TAGS = ["casa", "alimentação", "transporte", "férias", "casamento", "fixo"]


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("cas", ["casa", "casamento"]),
        ("ALIMENTACAO", ["alimentação"]),
        ("ferias", ["férias"]),
        ("porte", ["transporte"]),
        ("trnsp", ["transporte"]),  # letters missing
        ("fxio", ["fixo"]),  # letters swapped
        ("xyz", []),
    ],
)
def test_closest_options_first(query: str, expected: list[str]) -> None:
    assert search(query, _TAGS) == expected


def test_a_blank_query_lists_everything() -> None:
    assert search(" ", _TAGS) == sorted(_TAGS)
