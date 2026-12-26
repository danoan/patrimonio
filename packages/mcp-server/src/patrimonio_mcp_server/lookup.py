"""From what an agent says to what the API takes."""

from collections.abc import Iterable

from mcp.server.mcpserver import Context
from mcp.server.mcpserver.exceptions import ToolError
from starlette.requests import Request

from patrimonio_core.models import Account, Person, PersonNetIncome, WordsInUse, WordUse
from patrimonio_mcp_server.api import ApiClient


def api_for(context: Context) -> ApiClient:
    """On behalf of the agent that calls."""
    request = context.request_context.request
    assert isinstance(request, Request)
    api = request.scope["state"]["api"]  # see authentication.py
    assert isinstance(api, ApiClient)
    return api


async def all_accounts(api: ApiClient) -> list[Account]:
    return await api.get(list[Account], "/accounts", active_only=False)


async def words_in_use(api: ApiClient) -> WordsInUse:
    return await api.get(WordsInUse, "/transactions/words")


def find_account(typed: str, accounts: Iterable[Account]) -> Account:
    """By its code or its name, in any case."""
    accounts = list(accounts)
    wanted = typed.strip().casefold()
    for found in (
        [a for a in accounts if a.code.casefold() == wanted],
        [a for a in accounts if a.name.strip().casefold() == wanted],
    ):
        if len(found) == 1:
            return found[0]
    known = ", ".join(f"{a.name} ({a.code})" for a in accounts) or "none"
    raise ToolError(f"There is no single account called '{typed}'. The accounts are: {known}")


async def all_people(api: ApiClient) -> list[Person]:
    return [found.person for found in await api.get(list[PersonNetIncome], "/people")]


def find_person(typed: str, people: list[Person]) -> Person:
    """By their name, in any case."""
    matching = [p for p in people if p.name.strip().casefold() == typed.strip().casefold()]
    if len(matching) == 1:
        return matching[0]
    known = ", ".join(p.name for p in people) or "none"
    raise ToolError(f"There is no single person called '{typed}'. The people are: {known}")


def known_word(typed: str, words: Iterable[WordUse]) -> str | None:
    """As it is written where it is already used."""
    names = [word.word for word in words]
    typed = typed.strip()
    if typed in names:
        return typed
    alike = [name for name in names if name.casefold() == typed.casefold()]
    return alike[0] if len(alike) == 1 else None


def as_in_use(what: str, typed: str, words: list[WordUse], remarks: list[str]) -> str:
    """The one in use that was meant or, with a remark, a new one."""
    known = known_word(typed, words)
    if known is None:
        remarks.append(f"The {what} '{typed.strip()}' is new.")
    return known or typed.strip()


def find_word(what: str, typed: str, words: list[WordUse]) -> str:
    found = known_word(typed, words)
    if found is None:
        known = ", ".join(word.word for word in words) or "none"
        raise ToolError(f"There is no {what} '{typed}'. Those in use are: {known}")
    return found
