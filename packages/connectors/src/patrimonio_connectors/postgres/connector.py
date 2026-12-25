from collections.abc import Generator
from contextlib import contextmanager

from sqlalchemy import URL, Engine, create_engine, make_url

from patrimonio_connectors.postgres.storage import PostgresStorage


def _psycopg_url(database_url: str) -> URL:
    """Accept the usual 'postgresql://…' form and select the installed driver."""
    url = make_url(database_url)
    if url.get_backend_name() not in ("postgresql", "postgres"):
        raise ValueError(f"expected a postgresql:// database URL, got {url.get_backend_name()}://")
    return url.set(drivername="postgresql+psycopg")


class PostgresConnector:
    """Hands out storages, each bound to one database transaction."""

    def __init__(self, database_url: str) -> None:
        self.engine: Engine = create_engine(_psycopg_url(database_url), pool_pre_ping=True)

    @contextmanager
    def transaction(self) -> Generator[PostgresStorage]:
        with self.engine.begin() as connection:
            yield PostgresStorage(connection)

    def close(self) -> None:
        self.engine.dispose()
