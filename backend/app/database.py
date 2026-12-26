"""Creates and checks the database connection."""

from functools import lru_cache

from sqlalchemy import Engine, create_engine, text

from app.config import get_settings


@lru_cache
def get_engine() -> Engine:
    """Create one engine, with its pool of connections, for the whole application."""
    return create_engine(
        get_settings().database_url,
        pool_size=5,
        pool_pre_ping=True,  # Replace a connection that died, e.g. after a restart.
        connect_args={"connect_timeout": 5},
    )


def check_connection(engine: Engine) -> None:
    """Run a tiny query. Raises OperationalError if the database is unreachable."""
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
