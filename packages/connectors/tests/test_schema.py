import pytest
from sqlalchemy import inspect

from patrimonio_connectors.postgres import schema
from patrimonio_connectors.postgres.connector import PostgresConnector

pytestmark = pytest.mark.integration


def test_migrations_match_the_table_definitions(postgres: PostgresConnector) -> None:
    schema.check(postgres)


def test_upgrade_can_be_repeated_and_undone(empty_database: PostgresConnector) -> None:
    schema.upgrade(empty_database)
    schema.upgrade(empty_database)
    schema.downgrade(empty_database, "base")
    assert inspect(empty_database.engine).get_table_names() == ["alembic_version"]


def test_only_postgres_urls_are_accepted() -> None:
    with pytest.raises(ValueError, match="expected a postgresql"):
        PostgresConnector("sqlite:///x.db")
