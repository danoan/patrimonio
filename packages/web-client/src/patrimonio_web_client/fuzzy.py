"""Search that forgives accents, missing letters and small typos."""

import unicodedata
from collections.abc import Iterable
from difflib import SequenceMatcher

_SIMILAR_ENOUGH = 0.7


def _simplify(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", text.casefold().strip())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def _has_letters_in_order(query: str, text: str) -> bool:
    remaining = iter(text)
    return all(letter in remaining for letter in query)


def _distance(query: str, text: str) -> tuple[int, float] | None:
    """Smaller is closer; None if it is not a match."""
    similarity = SequenceMatcher(None, query, text).ratio()
    if text.startswith(query):
        kind = 0
    elif query in text:
        kind = 1
    elif _has_letters_in_order(query, text):
        kind = 2
    elif similarity >= _SIMILAR_ENOUGH:
        kind = 3
    else:
        return None
    return kind, -similarity


def search(query: str, options: Iterable[str]) -> list[str]:
    """The options that match, closest first. All of them for a blank query."""
    simplified = _simplify(query)
    if not simplified:
        return sorted(options)
    found = [
        (distance, option)
        for option in options
        if (distance := _distance(simplified, _simplify(option))) is not None
    ]
    return [option for _, option in sorted(found)]
