import asyncio
from collections.abc import Callable
from typing import Any

import httpx2
import pytest
from mcp import Client
from mcp.client.streamable_http import streamable_http_client
from starlette.testclient import TestClient

from patrimonio_core.memory import InMemoryStorage
from patrimonio_core.models import NewAgent
from patrimonio_core.schemas import AgentCreate
from patrimonio_core.services.agents import create_agent, list_agents, revoke_agent
from patrimonio_mcp_server.main import create_app

pytestmark = pytest.mark.integration

_PING: dict[str, Any] = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
_HEADERS = {"Accept": "application/json, text/event-stream"}


def _agent(storage: InMemoryStorage, name: str) -> NewAgent:
    return create_agent(AgentCreate(name=name), storage)


def _status(url: str, **headers: str) -> int:
    return httpx2.post(url, json=_PING, headers=_HEADERS | headers).status_code


async def _use(url: str, token: str) -> tuple[list[str], Any]:
    """What a real client sees: the tools, and the answer of the one that confirms."""
    headers = {"Authorization": f"Bearer {token}"}
    async with (
        httpx2.AsyncClient(headers=headers) as http,
        Client(streamable_http_client(url, http_client=http)) as client,
    ):
        tools = await client.list_tools()
        result = await client.call_tool("check_connection", {})
        return [tool.name for tool in tools.tools], result.structured_content


def test_every_agent_gets_the_same_tools(url: str, storage: InMemoryStorage) -> None:
    seen: list[list[str]] = []
    for name in ("Claude Code", "Other"):
        new = _agent(storage, name)
        tools, answer = asyncio.run(_use(url, new.token))
        assert answer == {"name": name, "client_id": new.agent.client_id}
        seen.append(tools)
    assert seen[0] == seen[1] == ["check_connection"]
    assert all(agent.last_used_at for agent in list_agents(storage))


@pytest.mark.parametrize("header", [None, "Bearer", "Bearer wrong", "Basic YTpi"])
def test_a_request_without_a_valid_token(header: str | None, url: str) -> None:
    headers = _HEADERS | ({"Authorization": header} if header else {})
    response = httpx2.post(url, json=_PING, headers=headers)
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"
    assert "check_connection" not in response.text


def test_a_revoked_token_stops_at_once(url: str, storage: InMemoryStorage) -> None:
    revoked, kept = _agent(storage, "A"), _agent(storage, "B")
    asyncio.run(_use(url, revoked.token))
    revoke_agent(revoked.agent.id, storage)
    assert _status(url, Authorization=f"Bearer {revoked.token}") == 401
    asyncio.run(_use(url, kept.token))


def test_requests_from_web_pages_or_other_hosts(url: str, storage: InMemoryStorage) -> None:
    token = f"Bearer {_agent(storage, 'A').token}"
    assert _status(url, Authorization=token, Origin="https://example.com") == 403
    assert _status(url, Authorization=token, Host="example.com") == 421


def _unreachable(request: httpx2.Request) -> httpx2.Response:
    raise httpx2.ConnectError("not running", request=request)


def _broken(_: httpx2.Request) -> httpx2.Response:
    return httpx2.Response(500)


@pytest.mark.parametrize("answer", [_unreachable, _broken])
def test_nobody_gets_in_while_the_api_fails(
    answer: Callable[[httpx2.Request], httpx2.Response],
) -> None:
    http = httpx2.AsyncClient(transport=httpx2.MockTransport(answer), base_url="http://api")
    client = TestClient(create_app(http))
    response = client.post("/mcp", json=_PING, headers={"Authorization": "Bearer any"})
    assert response.status_code == 503
