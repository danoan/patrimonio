from datetime import UTC, datetime, timedelta

import pytest

from patrimonio_core.errors import NotFoundError
from patrimonio_core.memory import InMemoryStorage
from patrimonio_core.schemas import AgentCreate
from patrimonio_core.services.agents import (
    create_agent,
    list_agents,
    recognize_agent,
    revoke_agent,
)

pytestmark = pytest.mark.unit


def test_agents_of_the_same_name_are_told_apart(storage: InMemoryStorage) -> None:
    first, second = (create_agent(AgentCreate(name=" Claude Code "), storage) for _ in range(2))
    assert first.agent.name == "Claude Code"
    assert first.agent.client_id.startswith("claude-code-")
    assert first.agent.client_id != second.agent.client_id
    assert first.token != second.token
    assert list_agents(storage) == [first.agent, second.agent]
    assert recognize_agent(second.token, storage).id == second.agent.id


@pytest.mark.parametrize(
    ("name", "prefix"), [("Agente da Júlia", "agente-da-julia-"), ("助手", "agent-")]
)
def test_client_id_of_any_name(name: str, prefix: str, storage: InMemoryStorage) -> None:
    assert create_agent(AgentCreate(name=name), storage).agent.client_id.startswith(prefix)


def test_a_blank_name_is_refused() -> None:
    with pytest.raises(ValueError, match="required"):
        AgentCreate(name=" ")


def test_the_token_is_not_stored(storage: InMemoryStorage) -> None:
    new = create_agent(AgentCreate(name="A"), storage)
    (stored,) = storage.agents.all()
    assert new.token not in stored.model_dump_json()
    assert stored.token_hash not in new.model_dump_json()


def test_only_the_revoked_agent_is_refused(storage: InMemoryStorage) -> None:
    revoked, kept = (create_agent(AgentCreate(name=name), storage) for name in "AB")
    revoke_agent(revoked.agent.id, storage)
    for token in (revoked.token, "", "wrong"):
        with pytest.raises(NotFoundError):
            recognize_agent(token, storage)
    assert recognize_agent(kept.token, storage).name == "B"
    with pytest.raises(NotFoundError):
        revoke_agent(revoked.agent.id, storage)


def test_last_use_is_kept_to_the_minute(storage: InMemoryStorage) -> None:
    new = create_agent(AgentCreate(name="A"), storage)
    assert new.agent.last_used_at is None
    first_use = recognize_agent(new.token, storage).last_used_at
    assert first_use
    assert recognize_agent(new.token, storage).last_used_at == first_use  # not written again
    earlier = (datetime.now(UTC) - timedelta(minutes=2)).isoformat()
    storage.agents.mark_used(new.agent.id, earlier)
    recognize_agent(new.token, storage)
    last_use = list_agents(storage)[0].last_used_at
    assert last_use
    assert last_use >= first_use
