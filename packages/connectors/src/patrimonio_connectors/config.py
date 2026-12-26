from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import make_url
from sqlalchemy.exc import ArgumentError

from patrimonio_connectors.errors import UnusableDatabaseError
from patrimonio_connectors.postgres import PostgresConnector
from patrimonio_connectors.sql.connector import SqlConnector
from patrimonio_connectors.sqlite import SqliteConnector

_CONNECTORS: dict[str, type[PostgresConnector] | type[SqliteConnector]] = {
    "postgresql": PostgresConnector,
    "sqlite": SqliteConnector,
}


class ConnectorSettings(BaseSettings):
    """Read from the environment, or from a `.env` file in the working directory."""

    database_url: str = "sqlite:///patrimonio.db"  # in the working directory

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


def connect(database_url: str) -> SqlConnector:
    """The connector for the kind of database the URL names."""
    expected = " or ".join(f"{name}://" for name in _CONNECTORS)
    try:
        backend = make_url(database_url).get_backend_name()
    except ArgumentError as exc:  # not repeated in the message: it may hold a password
        raise UnusableDatabaseError(f"DATABASE_URL is not a URL ({expected}...)") from exc
    if backend not in _CONNECTORS:
        raise UnusableDatabaseError(f"DATABASE_URL must start with {expected}, not {backend}://")
    return _CONNECTORS[backend](database_url)


def connector_from_env() -> SqlConnector:
    return connect(ConnectorSettings().database_url)
