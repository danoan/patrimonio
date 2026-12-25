from pydantic_settings import BaseSettings, SettingsConfigDict

from patrimonio_connectors.postgres.connector import PostgresConnector


class ConnectorSettings(BaseSettings):
    """Read from the environment, or from a `.env` file in the working directory."""

    database_url: str

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


def connector_from_env() -> PostgresConnector:
    return PostgresConnector(ConnectorSettings().database_url)  # pyright: ignore[reportCallIssue]
