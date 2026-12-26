from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    api_url: str = "http://127.0.0.1:8001"
    mcp_url: str = "http://127.0.0.1:8002/mcp"  # only shown: the address agents use

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")
