"""Loads settings from the .env file in the project root."""

from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """The settings the backend needs.

    The admin username and password are deliberately left out:
    the web server must never be able to change the database.
    """

    model_config = SettingsConfigDict(env_file=PROJECT_ROOT / ".env", extra="ignore")

    postgres_host: str = "127.0.0.1"
    postgres_port: int = 5432
    postgres_db: str
    postgres_sslmode: str = "prefer"  # Use "require" for a database on the internet.
    readonly_user: str
    readonly_password: SecretStr

    # Any provider that supports the OpenAI chat format works: change these in .env.
    llm_api_key: SecretStr
    llm_base_url: str
    llm_model: str
    llm_timeout_seconds: float = 30
    llm_reasoning_effort: str = "low"  # Lower is faster.

    max_rows: int = 200
    max_questions_per_minute: int = 10  # For each visitor.
    max_total_questions_per_minute: int = 30  # For all visitors together.
    # Only for your own computer, to connect to a database that runs there. On the
    # internet this must stay False: see connections.py.
    allow_private_databases: bool = False
    # If False, query results never leave this server and no explanation is written.
    share_results_with_llm: bool = True

    @property
    def database_url(self) -> URL:
        return URL.create(
            drivername="postgresql+psycopg",
            username=self.readonly_user,
            password=self.readonly_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
            query={"sslmode": self.postgres_sslmode},
        )


@lru_cache
def get_settings() -> Settings:
    """Read .env once and reuse the result."""
    return Settings()
