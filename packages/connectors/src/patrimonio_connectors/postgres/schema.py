"""Create and upgrade the database schema (Alembic, run from code)."""

from pathlib import Path

from alembic import command
from alembic.config import Config

from patrimonio_connectors.postgres.connector import PostgresConnector


def alembic_config(connector: PostgresConnector) -> Config:
    config = Config()
    config.set_main_option("script_location", str(Path(__file__).parent / "migrations"))
    config.set_main_option("path_separator", "os")
    config.attributes["engine"] = connector.engine
    return config


def upgrade(connector: PostgresConnector, revision: str = "head") -> None:
    command.upgrade(alembic_config(connector), revision)


def downgrade(connector: PostgresConnector, revision: str) -> None:
    command.downgrade(alembic_config(connector), revision)


def check(connector: PostgresConnector) -> None:
    """Raise if the table definitions have changes no migration covers."""
    command.check(alembic_config(connector))


def create_revision(connector: PostgresConnector, message: str) -> None:
    """Write a new migration from the difference between `tables.py` and the database."""
    command.revision(alembic_config(connector), message=message, autogenerate=True)
