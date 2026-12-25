import json
import re
from pathlib import Path
from typing import Any, cast

import pytest

import patrimonio_web_client
from patrimonio_web_client.i18n import DEFAULT_LOCALE, SUPPORTED_LOCALES, resolve_locale, translate

_APP_DIR = Path(patrimonio_web_client.__file__).parent


@pytest.mark.unit
def test_translate_returns_pt_br() -> None:
    assert translate("pt-BR", "nav.overview") == "Visão geral"


@pytest.mark.unit
def test_translate_returns_en() -> None:
    assert translate("en", "nav.overview") == "Overview"


@pytest.mark.unit
def test_translate_interpolates_placeholders() -> None:
    text = translate("en", "recurring.pending_banner", count=3, period="2026-07")
    assert text == "⏳ 3 pending rule(s) for 2026-07."


@pytest.mark.unit
def test_translate_falls_back_to_default_locale_for_unknown_locale() -> None:
    assert translate("xx", "nav.overview") == translate(DEFAULT_LOCALE, "nav.overview")


@pytest.mark.unit
def test_translate_falls_back_to_raw_key_when_missing() -> None:
    assert translate("en", "does.not.exist") == "does.not.exist"


@pytest.mark.unit
def test_supported_locales_include_default() -> None:
    assert DEFAULT_LOCALE in SUPPORTED_LOCALES


@pytest.mark.unit
@pytest.mark.parametrize("requested", [None, "pt", "fr"])
def test_resolve_locale_falls_back_to_default(requested: str | None) -> None:
    assert resolve_locale(requested) == DEFAULT_LOCALE


def _messages(locale: str) -> dict[str, str]:
    """Flatten a catalog file into {dotted key: text}."""
    flat: dict[str, str] = {}

    def walk(node: dict[str, Any], prefix: str) -> None:
        for key, value in node.items():
            if isinstance(value, dict):
                walk(cast(dict[str, Any], value), f"{prefix}{key}.")
            else:
                flat[prefix + key] = value

    walk(json.loads((_APP_DIR / "i18n" / f"{locale}.json").read_text(encoding="utf-8")), "")
    return flat


@pytest.mark.unit
@pytest.mark.parametrize("locale", SUPPORTED_LOCALES)
def test_catalogs_have_same_keys_and_placeholders(locale: str) -> None:
    def shape(messages: dict[str, str]) -> dict[str, set[str]]:
        return {key: set(re.findall(r"{\w+}", text)) for key, text in messages.items()}

    assert shape(_messages(locale)) == shape(_messages(DEFAULT_LOCALE))


@pytest.mark.unit
def test_every_key_used_in_the_app_exists() -> None:
    literal_key = re.compile(r"""\b(?:t\(|translate\(\w+, )['"]([a-z0-9_.]+[a-z0-9])['"]""")
    used = {
        key
        for path in [*_APP_DIR.rglob("*.html"), *_APP_DIR.rglob("*.py")]
        for key in literal_key.findall(path.read_text(encoding="utf-8"))
    }
    assert used
    assert used - _messages(DEFAULT_LOCALE).keys() == set()
