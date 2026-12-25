import threading
import time
from collections.abc import Generator

import httpx2
import pytest
import uvicorn
from fastapi import FastAPI

from patrimonio_core.memory import InMemoryStorage
from patrimonio_mcp_server.main import create_app
from patrimonio_web_api.main import create_app as create_api


@pytest.fixture(name="storage")
def storage_fixture() -> InMemoryStorage:
    return InMemoryStorage()


@pytest.fixture(name="api_app", scope="session")
def api_app_fixture() -> FastAPI:
    return create_api(InMemoryStorage())


@pytest.fixture(name="server", scope="session")
def server_fixture(api_app: FastAPI) -> Generator[str]:
    """The address of a running MCP server, that talks to the real API."""
    http = httpx2.AsyncClient(transport=httpx2.ASGITransport(app=api_app), base_url="http://api")
    config = uvicorn.Config(create_app(http), host="127.0.0.1", port=0, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 10
    while not server.started:
        assert thread.is_alive(), "the MCP server did not start"
        assert time.monotonic() < deadline, "the MCP server took too long to start"
        time.sleep(0.01)
    port: int = server.servers[0].sockets[0].getsockname()[1]
    yield f"http://127.0.0.1:{port}/mcp"
    server.should_exit = True
    thread.join(timeout=10)


@pytest.fixture(name="url")
def url_fixture(server: str, api_app: FastAPI, storage: InMemoryStorage) -> str:
    """The MCP server, over an in-memory storage without data."""
    api_app.state.connector = storage
    return server
