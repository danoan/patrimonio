import pytest

from patrimonio_core.memory import InMemoryStorage


@pytest.fixture(name="storage")
def storage_fixture() -> InMemoryStorage:
    return InMemoryStorage()
