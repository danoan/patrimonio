from collections.abc import Generator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from patrimonio_core.memory import InMemoryStorage
from patrimonio_web_api.main import create_app as create_api
from patrimonio_web_client.main import create_app


@pytest.fixture(name="storage")
def storage_fixture() -> InMemoryStorage:
    return InMemoryStorage()


@pytest.fixture(name="api_app", scope="session")
def api_app_fixture() -> FastAPI:
    return create_api(InMemoryStorage())


@pytest.fixture(name="full_stack", scope="session")
def full_stack_fixture(api_app: FastAPI) -> Generator[TestClient]:
    with TestClient(api_app) as http, TestClient(create_app(http)) as client:
        yield client


@pytest.fixture(name="client")
def client_fixture(
    full_stack: TestClient, api_app: FastAPI, storage: InMemoryStorage
) -> Generator[TestClient]:
    """The web client talking to the real API, over an in-memory storage."""
    api_app.state.connector = storage
    yield full_stack
    full_stack.cookies.clear()
