"""Create and upgrade the database schema (Alembic, run from code)."""

from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect

from patrimonio_connectors.errors import UnusableDatabaseError
from patrimonio_connectors.sql.connector import SqlConnector


def alembic_config(connector: SqlConnector) -> Config:
    config = Config()
    config.set_main_option("script_location", str(Path(__file__).parent / "migrations"))
    config.set_main_option("path_separator", "os")
    config.attributes["engine"] = connector.engine
    return config


def _reject_old_layout(connector: SqlConnector) -> None:
    """The first versions also used a SQLite file, with other tables."""
    if "recurringrule" in inspect(connector.engine).get_table_names():
        raise UnusableDatabaseError(
            "this file is from an earlier version of Patrimônio. Point DATABASE_URL at a new "
            "database, then copy the data with: patrimonio db import-sqlite FILE"
        )


def upgrade(connector: SqlConnector, revision: str = "head") -> None:
    _reject_old_layout(connector)
    command.upgrade(alembic_config(connector), revision)


def downgrade(connector: SqlConnector, revision: str) -> None:
    command.downgrade(alembic_config(connector), revision)


def check(connector: SqlConnector) -> None:
    """Raise if the table definitions have changes no migration covers."""
    command.check(alembic_config(connector))


def create_revision(connector: SqlConnector, message: str) -> None:
    """Write a new migration from the difference between `tables.py` and the database."""
    command.revision(alembic_config(connector), message=message, autogenerate=True)
