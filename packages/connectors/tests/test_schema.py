import sqlite3
from pathlib import Path

import pytest
from sqlalchemy import inspect

from patrimonio_connectors.errors import UnusableDatabaseError
from patrimonio_connectors.sql import schema
from patrimonio_connectors.sql.connector import SqlConnector
from patrimonio_connectors.sql.tables import metadata
from patrimonio_connectors.sqlite import SqliteConnector

pytestmark = pytest.mark.integration


def test_migrations_match_the_table_definitions(database: SqlConnector) -> None:
    schema.check(database)


def test_upgrade_can_be_repeated_and_undone(empty_database: SqlConnector) -> None:
    schema.upgrade(empty_database)
    schema.upgrade(empty_database)
    schema.downgrade(empty_database, "base")
    assert inspect(empty_database.engine).get_table_names() == ["alembic_version"]


def test_migrations_keep_sqlite_from_reusing_ids(sqlite: SqliteConnector) -> None:
    """Rebuilding a table in a migration loses this unless asked to keep it."""
    with sqlite.engine.connect() as connection:
        rows = connection.exec_driver_sql("SELECT name, sql FROM sqlite_master").all()
    protected = {name for name, sql in rows if "AUTOINCREMENT" in (sql or "")}
    assert protected == {table.name for table in metadata.sorted_tables if "id" in table.c}


def test_a_file_of_the_first_versions_is_left_alone(tmp_path: Path) -> None:
    path = tmp_path / "old.db"
    old = sqlite3.connect(path)
    old.execute("CREATE TABLE recurringrule (id)")
    old.close()
    connector = SqliteConnector(f"sqlite:///{path}")
    with pytest.raises(UnusableDatabaseError, match="patrimonio db import-sqlite"):
        schema.upgrade(connector)
    assert inspect(connector.engine).get_table_names() == ["recurringrule"]
    connector.close()
