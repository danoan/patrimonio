import pytest
from fastapi.testclient import TestClient

from patrimonio_core.memory import InMemoryStorage
from patrimonio_web_api.main import create_app


@pytest.fixture(name="storage")
def storage_fixture() -> InMemoryStorage:
    return InMemoryStorage()


@pytest.fixture(name="api")
def api_fixture(storage: InMemoryStorage) -> TestClient:
    return TestClient(create_app(storage))
