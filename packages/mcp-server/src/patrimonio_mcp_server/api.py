"""Client for the web API, on behalf of one agent."""

import logging
from functools import cache
from typing import Any

import httpx2
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import BaseModel, TypeAdapter

from patrimonio_core.models import AgentInfo

logger = logging.getLogger(__name__)

_OCR_SECONDS = 180


@cache
def _adapter(returns: Any) -> TypeAdapter[Any]:
    return TypeAdapter(returns)


class ApiClient:
    """What the API refuses is a `ToolError`: the agent gets the reason, and can correct it."""

    def __init__(self, http: httpx2.AsyncClient, agent: AgentInfo) -> None:
        self._http = http
        self.agent = agent

    async def _call[T](
        self, returns: type[T], method: str, path: str, given: Any, **content: Any
    ) -> T:
        try:
            response = await self._http.request(
                method,
                path,
                params={name: str(value) for name, value in given.items() if value is not None},
                headers={"X-Agent": self.agent.client_id},
                **content,
            )
            if response.status_code in (404, 422):
                raise ToolError(str(response.json()["detail"]))
            response.raise_for_status()
        except httpx2.HTTPError as exc:
            logger.error("The API could not answer: %r", exc)
            message = "Patrimônio could not answer."
            if method != "GET":
                message += " Check whether it was done before trying again."
            raise ToolError(message) from exc
        return _adapter(returns).validate_json(response.content)

    async def get[T](self, returns: type[T], path: str, **params: object) -> T:
        return await self._call(returns, "GET", path, params)

    async def post[T](self, returns: type[T], path: str, body: BaseModel, **params: object) -> T:
        json = body.model_dump(mode="json", exclude_unset=True)
        return await self._call(returns, "POST", path, params, json=json)

    async def patch[T](self, returns: type[T], path: str, body: BaseModel) -> T:
        """Only what was given to `body` changes."""
        json = body.model_dump(mode="json", exclude_unset=True)
        return await self._call(returns, "PATCH", path, {}, json=json)

    async def post_pdf[T](self, returns: type[T], path: str, pdf: bytes, **params: object) -> T:
        """It takes seconds if the PDF is scanned."""
        return await self._call(returns, "POST", path, params, content=pdf, timeout=_OCR_SECONDS)
