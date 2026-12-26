from collections.abc import Generator
from contextlib import contextmanager

from sqlalchemy import Engine

from patrimonio_connectors.sql.storage import SqlStorage


class SqlConnector:
    """Hands out storages, each bound to one database transaction."""

    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    @contextmanager
    def transaction(self) -> Generator[SqlStorage]:
        with self.engine.begin() as connection:
            yield SqlStorage(connection)

    def close(self) -> None:
        self.engine.dispose()
