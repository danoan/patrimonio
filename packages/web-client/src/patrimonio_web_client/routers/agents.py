from typing import Annotated

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse

from patrimonio_core.schemas import AgentCreate
from patrimonio_web_client.api import ApiDep
from patrimonio_web_client.templates_env import templates

router = APIRouter(prefix="/settings/agents")


@router.post("", response_class=HTMLResponse)
def create_agent(request: Request, name: Annotated[str, Form()], api: ApiDep) -> HTMLResponse:
    """A dialog with the token, which is not shown again, along with the updated table."""
    new = api.create_agent(AgentCreate(name=name))
    context = {"new": new, "mcp_url": request.app.state.mcp_url, "agents": api.agents()}
    response = templates.TemplateResponse(request, "partials/_new_agent_modal.html", context)
    response.headers["Cache-Control"] = "no-store"
    return response


@router.delete("/{agent_id}", response_class=HTMLResponse)
def revoke_agent(agent_id: int, request: Request, api: ApiDep) -> HTMLResponse:
    api.revoke_agent(agent_id)
    return templates.TemplateResponse(request, "partials/_agents.html", {"agents": api.agents()})
