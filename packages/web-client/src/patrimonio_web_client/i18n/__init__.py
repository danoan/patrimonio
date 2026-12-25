"""Translation catalogs, one JSON file per locale in this directory.

The file name is the locale code (a BCP 47 tag such as `pt-BR`). Dropping in a new
`<locale>.json` is all it takes to add a language: it is discovered at startup and
listed in the sidebar under its own `locale.name` / `locale.short_name`.
"""

import json
from pathlib import Path
from typing import Any

DEFAULT_LOCALE = "pt-BR"

_CATALOGS: dict[str, dict[str, Any]] = {
    path.stem: json.loads(path.read_text(encoding="utf-8"))
    for path in Path(__file__).parent.glob("*.json")
}
# Default locale first, then alphabetical.
SUPPORTED_LOCALES = tuple(sorted(_CATALOGS, key=lambda code: (code != DEFAULT_LOCALE, code)))


def resolve_locale(requested: str | None) -> str:
    """Return `requested` if there is a catalog for it, else the default locale."""
    return requested if requested in _CATALOGS else DEFAULT_LOCALE


def _lookup(catalog: dict[str, Any], key: str) -> str | None:
    node: dict[str, Any] | str = catalog
    for part in key.split("."):
        if not isinstance(node, dict) or part not in node:
            return None
        node = node[part]
    return node if isinstance(node, str) else None


def translate(locale: str, key: str, **kwargs: object) -> str:
    text = _lookup(_CATALOGS[resolve_locale(locale)], key)
    if text is None:
        text = _lookup(_CATALOGS[DEFAULT_LOCALE], key)
    if text is None:
        return key
    return text.format(**kwargs) if kwargs else text
