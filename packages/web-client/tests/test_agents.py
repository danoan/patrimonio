import html
import re

import pytest
from fastapi.testclient import TestClient

from patrimonio_core.memory import InMemoryStorage
from patrimonio_core.services.agents import recognize_agent

pytestmark = pytest.mark.integration


def test_adding_an_agent_shows_its_token_once(client: TestClient, storage: InMemoryStorage) -> None:
    page = client.get("/settings").text
    assert 'data-tab="agents"' in page
    assert "Nenhum agente ainda." in page

    answer = client.post("/settings/agents", data={"name": "Claude <Code>"})
    assert answer.headers["Cache-Control"] == "no-store"
    fields = re.findall(r'<input id="agent-(\w+)" type="text" value="([^"]*)"', answer.text)
    shown = {name: html.unescape(value) for name, value in fields}
    agent = recognize_agent(shown["token"], storage)
    assert agent.name == "Claude <Code>"
    assert shown["address"].endswith("/mcp")
    assert shown["command"] == (
        f"claude mcp add --transport http --scope user patrimonio {shown['address']} "
        f'--header "Authorization: Bearer {shown["token"]}"'
    )
    assert re.search(r'id="agents"[^>]*hx-swap-oob="true"', answer.text)  # the table, updated

    page = client.get("/settings").text
    assert agent.client_id in page
    assert "Claude &lt;Code&gt;" in page
    assert shown["token"] not in page
    assert "hx-swap-oob" not in page.split('id="agents"')[1].split(">")[0]


def test_last_use_and_revoking(client: TestClient, storage: InMemoryStorage) -> None:
    answer = client.post("/settings/agents", data={"name": "Claude"}).text
    assert ">Nunca</td>" in answer
    (agent,) = storage.agents.all()
    storage.agents.mark_used(agent.id, "2026-01-02T03:04:05+00:00")
    assert re.search(r">2026-01-0[12] \d\d:\d4</td>", client.get("/settings").text)
    table = client.delete(f"/settings/agents/{agent.id}").text
    assert agent.client_id not in table
    assert storage.agents.all() == []


def test_an_agent_needs_a_name(client: TestClient, storage: InMemoryStorage) -> None:
    assert client.post("/settings/agents", data={"name": " "}).status_code == 422
    assert storage.agents.all() == []
