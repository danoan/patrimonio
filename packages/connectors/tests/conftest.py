"""Tests here need a Postgres server they may write to: set TEST_DATABASE_URL.

They only touch schemas they create themselves, which are dropped afterwards.
"""

import os
from collections.abc import Generator
from contextlib import contextmanager
from uuid import uuid4

import pytest
from sqlalchemy import make_url, text

from patrimonio_connectors.postgres import schema
from patrimonio_connectors.postgres.connector import PostgresConnector
from patrimonio_connectors.postgres.tables import metadata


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


@pytest.fixture(name="empty_database")
def empty_database_fixture() -> Generator[PostgresConnector]:
    with _temporary_schema() as connector:
        yield connector


@pytest.fixture(name="migrated_database", scope="session")
def migrated_database_fixture() -> Generator[PostgresConnector]:
    with _temporary_schema() as connector:
        schema.upgrade(connector)
        yield connector


@pytest.fixture(name="postgres")
def postgres_fixture(migrated_database: PostgresConnector) -> PostgresConnector:
    """The current schema, without any rows."""
    names = ", ".join(table.name for table in metadata.sorted_tables)
    with migrated_database.engine.begin() as connection:
        connection.execute(text(f"TRUNCATE {names} RESTART IDENTITY"))
    return migrated_database
