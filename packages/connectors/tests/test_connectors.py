from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from sqlalchemy.exc import IntegrityError

from patrimonio_connectors.config import connect, connector_from_env
from patrimonio_connectors.errors import UnusableDatabaseError
from patrimonio_connectors.postgres import PostgresConnector
from patrimonio_connectors.sql import schema
from patrimonio_connectors.sql.connector import SqlConnector
from patrimonio_connectors.sqlite import SqliteConnector
from patrimonio_core.models import Setting, Txn

pytestmark = pytest.mark.integration


def test_sqlite_is_the_default(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.chdir(tmp_path)  # away from any .env file
    connector = connector_from_env()
    schema.upgrade(connector)
    connector.close()
    assert (tmp_path / "patrimonio.db").is_file()


def test_the_url_selects_the_connector() -> None:
    assert isinstance(connect("postgresql://user@host/db"), PostgresConnector)
    assert isinstance(connect("sqlite:///file.db"), SqliteConnector)


@pytest.mark.parametrize(
    ("url", "message"),
    [
        ("mysql://host/db", "must start with postgresql:// or sqlite://, not mysql://"),
        ("not a url", "is not a URL"),
        ("sqlite://", "must name a file"),
        ("sqlite:///:memory:", "must name a file"),
    ],
)
def test_unusable_urls_are_explained(url: str, message: str) -> None:
    with pytest.raises(UnusableDatabaseError, match=message):
        connect(url)


def test_references_are_enforced(database: SqlConnector) -> None:
    with pytest.raises(IntegrityError), database.transaction() as storage:
        storage.txns.save(Txn(date="2024-01-01", to_account=404, amount_cents=1))


def test_sqlite_transactions_wait_for_each_other(sqlite: SqliteConnector) -> None:
    """Each reads, then writes what it read: none may fail or overwrite another."""
    with sqlite.transaction() as storage:
        storage.settings.save(Setting(key="n", value="0"))

    def increment(_: int) -> None:
        with sqlite.transaction() as storage:
            current = storage.settings.get("n")
            assert current is not None
            storage.settings.save(Setting(key="n", value=str(int(current.value) + 1)))

    with ThreadPoolExecutor(8) as pool:
        list(pool.map(increment, range(80)))
    with sqlite.transaction() as storage:
        assert storage.settings.get("n") == Setting(key="n", value="80")
