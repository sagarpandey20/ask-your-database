"""Connects to a visitor's own PostgreSQL database.

This needs more care than anything else in the project:

- The visitor chooses where our server connects to. Without checks, they could
  reach private systems next to our server (this attack is called SSRF).
- They trust us with a password. It is kept in memory only, and never logged.
- They may connect as an administrator, so we cannot rely on database permissions.
  Every transaction is therefore read-only.
"""

import os
import re
import socket
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass, field
from functools import lru_cache
from ipaddress import ip_address
from threading import Timer
from typing import Any
from urllib.parse import unquote, urlsplit

from sqlalchemy import URL, Connection, Engine, NullPool, create_engine, event
from sqlalchemy.exc import DBAPIError, OperationalError

from app.api_models import DatabaseSchema
from app.query_runner import QueryResult, run_query
from app.schema_service import get_database_schema
from app.temporary_store import TemporaryStore

MAX_TABLES = 50
MAX_COLUMNS = 1_000
MAX_TEXT_LENGTH = 1_000
QUERY_MILLISECONDS = 5_000
CONNECTION_SECONDS = 30  # No connection lives longer, even if their server hangs.

MAX_CONNECTIONS = 20
MAX_CONNECTIONS_PER_VISITOR = 5  # People in one college can share an address.
MAX_IDLE_SECONDS = 30 * 60  # Shorter than for files, because we hold a password.
MAX_AGE_SECONDS = 4 * 60 * 60

# A dot never appears in the random part, so these keys differ from upload keys.
KEY_PREFIX = "db."
HOST_NAME = re.compile(r"[a-z0-9]([a-z0-9.-]{0,251}[a-z0-9])?", re.IGNORECASE)


class ConnectionFailedError(Exception):
    """We could not use the database. The message is safe to show to the user."""


@dataclass(frozen=True)
class Address:
    host: str
    port: int
    database: str
    user: str
    password: str = field(repr=False)


def parse_address(text: str) -> Address:
    """Read postgresql://user:password@host:port/database

    Everything after a "?" is ignored on purpose. Such options could, for example,
    make our server read its own files or connect to a different host.
    """
    problem = ConnectionFailedError(
        "The address should look like postgresql://user:password@host/database"
    )
    try:
        parts = urlsplit(text.strip())
        host, port = parts.hostname or "", parts.port or 5432
    except ValueError:
        raise problem from None  # "from None" keeps the password out of the error log.

    database = unquote(parts.path.removeprefix("/"))
    user, password = unquote(parts.username or ""), unquote(parts.password or "")
    values = (database, user, password)
    if (
        parts.scheme not in ("postgresql", "postgres")
        or not HOST_NAME.fullmatch(host)
        or not all(values)
        or any("\0" in value for value in values)
    ):
        raise problem
    if port < 1024:
        raise ConnectionFailedError("This port is not allowed. PostgreSQL normally uses 5432.")
    return Address(host, port, database, user, password)


def find_public_ip(host: str, allow_private: bool = False) -> str:
    """Look up the host, and refuse addresses inside private networks.

    The name alone proves nothing: anybody can make evil.example.com point to
    127.0.0.1. The caller must connect to exactly the address returned here,
    because a second lookup could give a different answer.
    """
    try:
        found = socket.getaddrinfo(host, None, socket.AF_INET, socket.SOCK_STREAM)
    except (OSError, UnicodeError):
        found = []
    addresses = [ip_address(info[4][0]) for info in found]
    if not addresses:
        raise ConnectionFailedError(
            "The host was not found. Check the address. If your provider offers a "
            "pooler or IPv4 address, use that one."
        )

    is_public = all(ip.is_global and not ip.is_multicast for ip in addresses)
    if not is_public and not allow_private:
        raise ConnectionFailedError(
            "This host is on a private network. Only databases on the internet can be used."
        )
    return str(addresses[0])


@dataclass
class ConnectedDatabase:
    """A visitor's database. It has the same methods as PostgresSource."""

    name: str
    engine: Engine
    schema: DatabaseSchema

    dialect = "postgres"
    uses_rupees = False  # We do not know the currency.

    def get_schema(self) -> DatabaseSchema:
        return self.schema  # Read once, because every reading takes many queries.

    def run(self, sql: str, max_rows: int) -> QueryResult:
        try:
            result = run_query(self.engine, sql, max_rows)
        except OperationalError as error:
            raise ConnectionFailedError(_explain(error)) from None
        result.rows = [[_shorten(value) for value in row] for row in result.rows]
        return result


def open_database(address: Address, allow_private: bool = False) -> ConnectedDatabase:
    """Connect, read the structure and return something that can be asked questions."""
    engine = _create_engine(address, allow_private)
    try:
        schema = get_database_schema(engine, max_tables=MAX_TABLES)
    except DBAPIError as error:
        raise ConnectionFailedError(_explain(error)) from None

    if not schema.tables:
        raise ConnectionFailedError(
            "This user cannot read any tables in the public schema of this database."
        )
    if sum(len(table.columns) for table in schema.tables) > MAX_COLUMNS:
        raise ConnectionFailedError(f"The tables have more than {MAX_COLUMNS:,} columns in total.")
    return ConnectedDatabase(address.database, engine, schema)


def _create_engine(address: Address, allow_private: bool) -> Engine:
    engine = create_engine(
        URL.create(
            "postgresql+psycopg",
            username=address.user,
            password=address.password,
            host=address.host,
            port=address.port,
            database=address.database,
        ),
        poolclass=NullPool,  # Close each connection after use. It is not our server.
        hide_parameters=True,
        connect_args={
            "connect_timeout": 5,
            # Passwords and data must be encrypted on the internet.
            "sslmode": "prefer" if allow_private else "require",
            "gssencmode": "disable",
            "prepare_threshold": None,  # Many hosted databases use a pooler, which needs this.
            "application_name": "ask-your-database",
        },
    )

    @event.listens_for(engine, "do_connect")
    def connect(dialect: Any, record: Any, args: Any, options: dict[str, Any]) -> Any:
        # Checked again for every connection. hostaddr is the exact address to use,
        # and the host name is still needed for encryption.
        options["hostaddr"] = find_public_ip(address.host, allow_private)
        connection = dialect.connect(*args, **options)
        record.info["stop_timer"] = _limit_lifetime(connection.fileno())
        connection.read_only = True  # Every transaction starts with BEGIN READ ONLY.
        return connection

    @event.listens_for(engine, "close")
    def close(connection: Any, record: Any) -> None:
        stop_timer = record.info.pop("stop_timer", None)
        if stop_timer is not None:
            stop_timer()

    @event.listens_for(engine, "begin")
    def begin(connection: Connection) -> None:
        # LOCAL: only for this transaction. A normal SET could be lost in a pooler.
        # stream_results is off, because SET returns no rows that could be streamed.
        connection.exec_driver_sql(
            f"SET LOCAL statement_timeout = {QUERY_MILLISECONDS}",
            execution_options={"stream_results": False},
        )

    return engine


def _limit_lifetime(file_number: int) -> Callable[[], None]:
    """Cut the connection after a while. Returns a function that stops the timer.

    statement_timeout is only a request to their server. A broken or hostile server
    could ignore it and keep one of our threads waiting forever.
    """
    connection = socket.socket(fileno=os.dup(file_number))

    def cut() -> None:
        with suppress(OSError):
            connection.shutdown(socket.SHUT_RDWR)
        connection.close()

    timer = Timer(CONNECTION_SECONDS, cut)
    timer.daemon = True
    timer.start()

    def stop() -> None:
        timer.cancel()
        connection.close()

    return stop


def _explain(error: DBAPIError) -> str:
    """Turn a technical error into help, without repeating details from the server."""
    text = str(error.orig).lower()
    if "password authentication failed" in text:
        return "The user name or password is wrong."
    if "does not exist" in text:
        return "There is no database or user with this name."
    if "ssl" in text and "not support" in text:
        return "This database does not support encrypted connections, which are required."
    return "Could not connect. Check that the database is running and accepts internet connections."


def _shorten(value: Any) -> Any:
    """One cell can hold a whole book. The page and the AI do not need all of it."""
    if isinstance(value, str) and len(value) > MAX_TEXT_LENGTH:
        return value[:MAX_TEXT_LENGTH] + "…"
    return value


@lru_cache
def get_connection_store() -> TemporaryStore[ConnectedDatabase]:
    """Create one store for the whole application."""
    return TemporaryStore(
        close=lambda database: database.engine.dispose(),
        max_items=MAX_CONNECTIONS,
        max_per_visitor=MAX_CONNECTIONS_PER_VISITOR,
        max_idle_seconds=MAX_IDLE_SECONDS,
        max_age_seconds=MAX_AGE_SECONDS,
        key_prefix=KEY_PREFIX,
    )
