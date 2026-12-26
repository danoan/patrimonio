"""SQLite tests use temporary files. Postgres tests need a server they may write to, named by
TEST_DATABASE_URL, and are skipped without it; they only touch schemas they create themselves,
which are dropped afterwards.
"""

import os
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import make_url, text

from patrimonio_connectors.postgres import PostgresConnector
from patrimonio_connectors.sql import schema
from patrimonio_connectors.sql.connector import SqlConnector
from patrimonio_connectors.sql.tables import metadata
from patrimonio_connectors.sqlite import SqliteConnector


@contextmanager
def _temporary_schema() -> Generator[PostgresConnector]:
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL is not set")
    name = f"patrimonio_test_{uuid4().hex}"
    admin = PostgresConnector(url)
    with admin.engine.begin() as connection:
        connection.execute(text(f'CREATE SCHEMA "{name}"'))
    scoped = make_url(url).update_query_dict({"options": f"-csearch_path={name}"})
    connector = PostgresConnector(scoped.render_as_string(hide_password=False))
    try:
        yield connector
    finally:
        connector.close()
        with admin.engine.begin() as connection:
            connection.execute(text(f'DROP SCHEMA "{name}" CASCADE'))
        admin.close()


@pytest.fixture(name="empty_postgres")
def empty_postgres_fixture() -> Generator[PostgresConnector]:
    with _temporary_schema() as connector:
        yield connector


@pytest.fixture(name="migrated_postgres", scope="session")
def migrated_postgres_fixture() -> Generator[PostgresConnector]:
    with _temporary_schema() as connector:
        schema.upgrade(connector)
        yield connector


@pytest.fixture(name="postgres")
def postgres_fixture(migrated_postgres: PostgresConnector) -> PostgresConnector:
    """The current schema, without any rows."""
    names = ", ".join(table.name for table in metadata.sorted_tables)
    with migrated_postgres.engine.begin() as connection:
        connection.execute(text(f"TRUNCATE {names} RESTART IDENTITY"))
    return migrated_postgres


@pytest.fixture(name="empty_sqlite")
def empty_sqlite_fixture(tmp_path: Path) -> Generator[SqliteConnector]:
    connector = SqliteConnector(f"sqlite:///{tmp_path}/target.db")
    yield connector
    connector.close()


@pytest.fixture(name="sqlite")
def sqlite_fixture(empty_sqlite: SqliteConnector) -> SqliteConnector:
    """The current schema, without any rows."""
    schema.upgrade(empty_sqlite)
    return empty_sqlite


@pytest.fixture(name="empty_database", params=["sqlite", "postgres"])
def empty_database_fixture(request: pytest.FixtureRequest) -> SqlConnector:
    return request.getfixturevalue(f"empty_{request.param}")


@pytest.fixture(name="database", params=["sqlite", "postgres"])
def database_fixture(request: pytest.FixtureRequest) -> SqlConnector:
    return request.getfixturevalue(request.param)
