"""What agents can do. Every agent can use every tool."""

from mcp.server import MCPServer
from mcp.server.mcpserver import Context
from mcp.types import ToolAnnotations
from pydantic import BaseModel
from starlette.requests import Request

from patrimonio_core.models import AgentInfo


class Connection(BaseModel):
    name: str
    client_id: str


def _agent(context: Context) -> AgentInfo:
    request = context.request_context.request
    assert isinstance(request, Request)
    agent = request.scope["state"]["agent"]  # see authentication.py
    assert isinstance(agent, AgentInfo)
    return agent


def check_connection(context: Context) -> Connection:
    """Confirm that you are connected to Patrimônio, the wealth tracker of this household, and
    tell under which name and client id."""
    agent = _agent(context)
    return Connection(name=agent.name, client_id=agent.client_id)


def register(server: MCPServer) -> None:
    server.tool(annotations=ToolAnnotations(read_only_hint=True))(check_connection)
