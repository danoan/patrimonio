"""The agents that may connect through the MCP server, each with a token of its own."""

import hashlib
import re
import secrets
import unicodedata
from datetime import UTC, datetime, timedelta

from patrimonio_core.errors import NotFoundError
from patrimonio_core.models import Agent, AgentInfo, NewAgent
from patrimonio_core.schemas import AgentCreate
from patrimonio_core.storage import Storage

_TOKEN_PREFIX = "patrimonio_"  # says what a token found somewhere is for
_USE_PRECISION = timedelta(minutes=1)  # to not write at every request


def _hash(token: str) -> str:
    # Enough for 32 random bytes; the slow hashes for passwords protect values that can be guessed.
    return hashlib.sha256(token.encode()).hexdigest()


def _info(agent: Agent) -> AgentInfo:
    return AgentInfo(**agent.model_dump(exclude={"token_hash"}))


def _new_client_id(name: str, storage: Storage) -> str:
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    slug = re.sub(r"[^a-z0-9]+", "-", plain)[:40].strip("-") or "agent"
    taken = {agent.client_id for agent in storage.agents.all()}
    while (client_id := f"{slug}-{secrets.token_hex(2)}") in taken:
        pass
    return client_id


def create_agent(data: AgentCreate, storage: Storage) -> NewAgent:
    """The answer is the only place where the token can ever be read."""
    token = _TOKEN_PREFIX + secrets.token_urlsafe(32)
    name = data.name.strip()
    agent = Agent(client_id=_new_client_id(name, storage), name=name, token_hash=_hash(token))
    return NewAgent(agent=_info(storage.agents.save(agent)), token=token)


def list_agents(storage: Storage) -> list[AgentInfo]:
    """In the order they were added."""
    return [_info(agent) for agent in sorted(storage.agents.all(), key=lambda a: a.id)]


def require_client(client_id: str, storage: Storage) -> AgentInfo:
    agent = next((a for a in storage.agents.all() if a.client_id == client_id), None)
    if agent is None:
        raise NotFoundError(f"Agent {client_id} not found")
    return _info(agent)


def revoke_agent(agent_id: int, storage: Storage) -> None:
    if storage.agents.get(agent_id) is None:
        raise NotFoundError(f"Agent {agent_id} not found")
    storage.agents.delete(agent_id)


def recognize_agent(token: str, storage: Storage) -> AgentInfo:
    """The agent with this token, which counts as a use of it."""
    agent = storage.agents.for_token_hash(_hash(token))
    if agent is None:
        raise NotFoundError("No agent has this token")
    now = datetime.now(UTC)
    last_use = agent.last_used_at and datetime.fromisoformat(agent.last_used_at)
    if not last_use or now - last_use >= _USE_PRECISION:
        agent.last_used_at = now.isoformat()
        storage.agents.mark_used(agent.id, agent.last_used_at)
    return _info(agent)
