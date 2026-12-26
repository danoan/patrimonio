from fastapi import APIRouter

from patrimonio_core.models import AgentInfo, NewAgent
from patrimonio_core.schemas import AgentCreate, TokenInput
from patrimonio_core.services import agents
from patrimonio_web_api.dependencies import StorageDep

router = APIRouter(prefix="/agents", tags=["agents"])


@router.get("")
def list_agents(storage: StorageDep) -> list[AgentInfo]:
    return agents.list_agents(storage)


@router.post("", status_code=201)
def create_agent(data: AgentCreate, storage: StorageDep) -> NewAgent:
    """The only answer with the token, which cannot be read again."""
    return agents.create_agent(data, storage)


@router.post("/recognize")
def recognize_agent(data: TokenInput, storage: StorageDep) -> AgentInfo:
    """The agent with this token, or 404. For the MCP server, at each request it gets."""
    return agents.recognize_agent(data.token, storage)


@router.delete("/{agent_id}", status_code=204)
def revoke_agent(agent_id: int, storage: StorageDep) -> None:
    agents.revoke_agent(agent_id, storage)
