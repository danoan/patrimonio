import sqlite3

from sqlalchemy import Connection, create_engine, event, make_url

from patrimonio_connectors.errors import UnusableDatabaseError
from patrimonio_connectors.sql.connector import SqlConnector

_LOCK_TIMEOUT_SECONDS = 30


def _lower(value: str | float | bytes | None) -> str | float | bytes | None:
    return value.lower() if isinstance(value, str) else value


def _set_up_connection(connection: sqlite3.Connection, _: object) -> None:
    # Leave transactions to _begin: the driver's own handling starts them too late, after
    # the first reads, and not at all for schema changes.
    connection.isolation_level = None
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA journal_mode = WAL")  # backups can read while the app writes
    # SQLite's lower() knows only ASCII: searching "água" would miss "Água".
    connection.create_function("lower", 1, _lower, deterministic=True)


def _begin(connection: Connection) -> None:
    # Take the write lock up front. A transaction that reads first and writes later would
    # otherwise fail at once, instead of waiting, if another one wrote in between.
    connection.exec_driver_sql("BEGIN IMMEDIATE")


class SqliteConnector(SqlConnector):
    """For URLs like sqlite:///relative/file.db or sqlite:////absolute/file.db

    Transactions run one at a time; others wait for their turn. That suits a household,
    not a busy server.
    """

    def __init__(self, database_url: str) -> None:
        url = make_url(database_url)
        if url.database in (None, "", ":memory:"):
            raise UnusableDatabaseError(
                "a SQLite URL must name a file, like sqlite:///patrimonio.db "
                "(to keep nothing, use patrimonio_core.memory.InMemoryStorage)"
            )
        engine = create_engine(
            url, connect_args={"timeout": _LOCK_TIMEOUT_SECONDS, "check_same_thread": False}
        )
        event.listen(engine, "connect", _set_up_connection)
        event.listen(engine, "begin", _begin)
        super().__init__(engine)
