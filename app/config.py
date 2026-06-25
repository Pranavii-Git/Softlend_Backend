"""
Centralised, environment-driven configuration.

Nothing in this project hardcodes a DB path, host, or port — everything
flows from `.env` (or sane defaults if `.env` is absent), per the
assessment's "no hardcoded credentials or ports" requirement.
"""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "sqlite:///./softlend.db"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    debug: bool = True

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")


settings = Settings()
