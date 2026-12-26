import logging
from urllib.parse import urlsplit

import httpx2
from mcp.server import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from starlette.types import ASGIApp

from patrimonio_mcp_server import tools
from patrimonio_mcp_server.authentication import AgentAuthentication
from patrimonio_mcp_server.config import Settings

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
logging.getLogger("httpx2").setLevel(logging.WARNING)  # one line per API call otherwise


def create_app(http: httpx2.AsyncClient | None = None) -> ASGIApp:
    """`http` is a client for the web API; by default, one for the address in API_URL."""
    settings = Settings()
    if http is None:
        http = httpx2.AsyncClient(base_url=settings.api_url, timeout=10)

    server = MCPServer("patrimonio", title="Patrimônio", instructions=tools.INSTRUCTIONS)
    tools.register(server)
    app = server.streamable_http_app(
        stateless_http=True,  # nothing to lose if the server restarts
        transport_security=TransportSecuritySettings(
            allowed_hosts=[urlsplit(settings.mcp_url).netloc, "127.0.0.1:*", "localhost:*"],
            allowed_origins=[],  # web pages send their origin, agents do not
        ),
    )
    return AgentAuthentication(app, http)
