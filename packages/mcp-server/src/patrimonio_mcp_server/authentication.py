"""Lets in only requests with the token of an agent."""

import logging

import httpx2
from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from patrimonio_core.models import AgentInfo
from patrimonio_mcp_server.api import ApiClient

logger = logging.getLogger(__name__)


class AgentAuthentication:
    """ASGI middleware. The web API says who the agent is, at every request, so that a revoked
    token stops working at once. `request.state.api` is then the API on behalf of that agent.
    """

    def __init__(self, app: ASGIApp, http: httpx2.AsyncClient) -> None:
        self._app = app
        self._http = http

    async def _recognize(self, headers: Headers) -> AgentInfo | None:
        scheme, _, token = headers.get("authorization", "").partition(" ")
        if scheme.lower() != "bearer" or not token.strip():
            return None
        response = await self._http.post("/agents/recognize", json={"token": token.strip()})
        if response.status_code == 404:
            return None
        response.raise_for_status()
        return AgentInfo.model_validate_json(response.content)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":  # the start and the end of the server
            await self._app(scope, receive, send)
            return
        try:
            agent = await self._recognize(Headers(scope=scope))
        except httpx2.HTTPError as exc:
            logger.error("The API could not say who the agent is: %r", exc)
            refusal = JSONResponse({"detail": "The web API is not available"}, status_code=503)
            await refusal(scope, receive, send)
            return
        if agent is None:
            refusal = JSONResponse(
                {"detail": "The token of an agent is needed"},
                status_code=401,
                headers={"WWW-Authenticate": "Bearer"},
            )
            await refusal(scope, receive, send)
            return
        state = {**scope.get("state", {}), "api": ApiClient(self._http, agent)}
        await self._app({**scope, "state": state}, receive, send)
