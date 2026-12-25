"""Turn what users type into the values the API takes."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Annotated

from fastapi import Depends, Form, Request
from fastapi.responses import HTMLResponse

from patrimonio_core.money import parse_cents, parse_percent
from patrimonio_web_client.i18n import resolve_locale, translate
from patrimonio_web_client.templates_env import templates


def _get_locale(request: Request) -> str:
    return resolve_locale(request.cookies.get("locale"))


LocaleDep = Annotated[str, Depends(_get_locale)]


class InvalidInputError(ValueError):
    """The text typed is not a number, amount, ..."""


def cents(raw: str) -> int:
    try:
        return parse_cents(raw)
    except ValueError as exc:
        raise InvalidInputError(raw) from exc


def percent(raw: str) -> float:
    try:
        return parse_percent(raw)
    except ValueError as exc:
        raise InvalidInputError(raw) from exc


def number(raw: str) -> float:
    try:
        return float(raw.replace(",", "."))
    except ValueError as exc:
        raise InvalidInputError(raw) from exc


def optional_int(raw: str | None) -> int | None:
    try:
        return int(raw) if raw else None
    except ValueError as exc:
        raise InvalidInputError(raw) from exc


# Selects and optional inputs send "" when left empty.
OptionalForm = Annotated[str | None, Form()]


def rejected(response: HTMLResponse) -> HTMLResponse:
    """Mark a page fragment that shows an error next to the input, since nothing was saved."""
    response.headers["X-Rejected"] = "true"
    return response


def _as_typed(raw: str) -> object:
    return raw


@dataclass(frozen=True)
class EditableField:
    """How one table cell is edited in place: the input to show, and how to read it."""

    kind: str  # 'text' | 'date' | 'money' | 'percent' | 'select'
    parse: Callable[[str], object] = _as_typed


TEXT = EditableField("text")
DATE = EditableField("date")
SELECT = EditableField("select")
MONEY = EditableField("money", cents)
PERCENT = EditableField("percent", percent)
NUMBER = EditableField("text", number)


@dataclass(frozen=True)
class CellEditor:
    """The input that replaces a table cell while it is being edited."""

    kind: str
    value: str
    original: str  # shown again if the edit is cancelled
    patch_url: str
    target: str
    options: list[tuple[str, str]] = field(default_factory=list[tuple[str, str]])

    def render(self, request: Request) -> HTMLResponse:
        return self._render(request, self.value, None)

    def render_rejected(self, request: Request, typed: str, locale: str) -> HTMLResponse:
        """Keep the input open in its cell, with what was typed and an error."""
        error = translate(locale, "common.invalid_value")
        response = self._render(request, typed, error)
        response.headers["HX-Retarget"] = "closest td"
        response.headers["HX-Reswap"] = "innerHTML"
        return rejected(response)

    def _render(self, request: Request, value: str, error: str | None) -> HTMLResponse:
        context = {**vars(self), "value": value, "error": error}
        return templates.TemplateResponse(request, "partials/_editable_input.html", context)


def parse_change(fields: Mapping[str, EditableField], name: str, raw: str) -> dict[str, object]:
    """`{name: value}`, ready to validate as an update schema."""
    return {name: fields[name].parse(raw)}
