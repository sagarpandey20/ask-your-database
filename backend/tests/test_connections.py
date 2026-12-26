"""Tests for connecting to a visitor's own database.

The sample database plays the part of the visitor's database. Normally, databases
on a private network are refused, so most tests here have to allow them.
"""

import socket
import time
from collections.abc import Iterator
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient

from app import connections
from app.config import Settings, get_settings
from app.connections import (
    Address, ConnectedDatabase, ConnectionFailedError, find_public_ip, open_database,
    parse_address,
)
from app.llm_client import get_llm_client
from app.main import app
from app.query_runner import QueryFailedError, QueryTimeoutError
from app.rate_limiter import RateLimiter, get_rate_limiter
from app.schema_service import TooManyTablesError
from tests.test_query import GOOD_SQL, FakeLLM

# --- The address ------------------------------------------------------------------


def test_address_is_read() -> None:
    address = parse_address(" postgresql://me:p%40ss%2Fword@db.example.com:6543/shop?sslmode=disable ")
    assert address == Address("db.example.com", 6543, "shop", "me", "p@ss/word")
    assert parse_address("postgres://a:b@h.com/d").port == 5432


def test_password_is_hidden_when_printed() -> None:
    assert "secret" not in repr(parse_address("postgresql://me:secret@h.com/d"))


@pytest.mark.parametrize(
    "text",
    [
        "", "hello", "https://me:p@h.com/d", "postgresql://h.com/d", "postgresql://me@h.com/d",
        "postgresql://me:p@h.com", "postgresql://me:p@/d", "postgresql://me:p@h.com:abc/d",
        "postgresql://me:p@h.com:99999/d", "postgresql://me:p@h1.com,h2.com/d",
        "postgresql://me:p@%2Ftmp/d", "postgresql://me:p@[::1]/d", "postgresql://me:p%00@h.com/d",
        "postgresql://me:p@h.com:22/d",  # Other services, such as SSH, are off limits.
    ],
)
def test_wrong_address_is_refused(text: str) -> None:
    with pytest.raises(ConnectionFailedError):
        parse_address(text)


# --- Private networks (SSRF) --------------------------------------------------------


def pretend_host_has(monkeypatch: pytest.MonkeyPatch, *addresses: str) -> None:
    found = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, 0)) for ip in addresses]
    monkeypatch.setattr(socket, "getaddrinfo", lambda *_, **__: found)


@pytest.mark.parametrize(
    "ip",
    [
        "127.0.0.1", "10.0.0.5", "172.16.0.1", "192.168.1.1", "0.0.0.0", "100.64.0.1",
        "169.254.169.254",  # Cloud servers can read their own secrets here.
        "224.0.0.1", "255.255.255.255",
    ],
)
def test_private_networks_are_refused(monkeypatch: pytest.MonkeyPatch, ip: str) -> None:
    pretend_host_has(monkeypatch, ip)
    with pytest.raises(ConnectionFailedError, match="private network"):
        find_public_ip("innocent.example.com")


def test_one_private_address_is_enough_to_refuse(monkeypatch: pytest.MonkeyPatch) -> None:
    pretend_host_has(monkeypatch, "8.8.8.8", "127.0.0.1")
    with pytest.raises(ConnectionFailedError):
        find_public_ip("mixed.example.com")


def test_public_address_is_accepted(monkeypatch: pytest.MonkeyPatch) -> None:
    pretend_host_has(monkeypatch, "8.8.8.8")
    assert find_public_ip("db.example.com") == "8.8.8.8"


def test_other_ways_to_write_localhost_are_refused() -> None:
    for host in ("localhost", "127.1", "2130706433"):
        with pytest.raises(ConnectionFailedError):
            find_public_ip(host)


# --- Using a database -----------------------------------------------------------------


def get_address(**changes: str) -> Address:
    settings = get_settings()
    values = {
        "host": settings.postgres_host,
        "port": settings.postgres_port,
        "database": settings.postgres_db,
        "user": settings.readonly_user,
        "password": settings.readonly_password.get_secret_value(),
    }
    return Address(**(values | changes))


@pytest.fixture(scope="module")
def database() -> ConnectedDatabase:
    return open_database(get_address(), allow_private=True)


def test_structure_is_read(database: ConnectedDatabase) -> None:
    assert {table.name for table in database.get_schema().tables} >= {"orders", "customers"}


def test_queries_run(database: ConnectedDatabase) -> None:
    result = database.run(GOOD_SQL, 200)
    assert result.rows[0] == ["Air Fryer", 5999]
    # More often than 5 times, because psycopg behaves differently after that.
    for _ in range(7):
        assert database.run("SELECT COUNT(*) FROM customers", 1).rows == [[200]]


def test_every_transaction_is_read_only(database: ConnectedDatabase) -> None:
    """Visitors may connect as an administrator, so permissions cannot protect them.

    lo_create() stores a new object, and every user is normally allowed to call it.
    """
    with database.engine.connect() as connection:
        assert connection.connection.driver_connection.read_only is True
    with pytest.raises(QueryFailedError, match="read-only"):
        database.run("SELECT lo_create(0)", 1)


def test_slow_query_is_stopped(
    database: ConnectedDatabase, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(connections, "QUERY_MILLISECONDS", 200)
    with pytest.raises(QueryTimeoutError):
        database.run("SELECT pg_sleep(20)", 1)


def test_connection_is_cut_if_their_server_ignores_the_time_limit(
    database: ConnectedDatabase, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(connections, "QUERY_MILLISECONDS", 0)  # No limit.
    monkeypatch.setattr(connections, "CONNECTION_SECONDS", 0.5)
    started = time.monotonic()
    with pytest.raises(ConnectionFailedError):
        database.run("SELECT pg_sleep(4)", 1)
    assert time.monotonic() - started < 3


def test_very_long_text_is_shortened(database: ConnectedDatabase) -> None:
    [[text]] = database.run("SELECT repeat('a', 100000)", 1).rows
    assert len(text) == connections.MAX_TEXT_LENGTH + 1


def test_wrong_password_is_explained() -> None:
    with pytest.raises(ConnectionFailedError, match="password is wrong") as caught:
        open_database(get_address(password="not-the-password"), allow_private=True)
    assert "not-the-password" not in str(caught.value)


def test_closed_port_is_explained() -> None:
    with pytest.raises(ConnectionFailedError, match="Could not connect"):
        open_database(get_address(port=5999), allow_private=True)


def test_too_many_tables_are_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(connections, "MAX_TABLES", 2)
    with pytest.raises(TooManyTablesError, match="6 tables"):
        open_database(get_address(), allow_private=True)


# --- Through the whole application ----------------------------------------------------


@pytest.fixture
def client() -> Iterator[TestClient]:
    app.dependency_overrides[get_rate_limiter] = lambda: RateLimiter(1000)
    app.dependency_overrides[connections.get_connection_store] = lambda: store
    store = connections.get_connection_store.__wrapped__()  # A new one for each test.
    allow_private(True)
    yield TestClient(app)
    app.dependency_overrides.clear()


def allow_private(value: bool) -> None:
    settings: Settings = get_settings().model_copy(update={"allow_private_databases": value})
    app.dependency_overrides[get_settings] = lambda: settings


def connect(client: TestClient):
    address = get_address()
    password = quote(address.password, safe="")
    text = f"postgresql://{address.user}:{password}@{address.host}:{address.port}/{address.database}"
    return client.post("/api/connections", json={"address": text})


def test_visitor_can_connect_ask_and_disconnect(client: TestClient) -> None:
    response = connect(client)
    assert response.status_code == 201
    assert get_address().password not in response.text
    headers = {"X-Upload-Key": response.json()["key"]}

    llm = FakeLLM(GOOD_SQL, "The Air Fryer costs the most.")
    app.dependency_overrides[get_llm_client] = lambda: llm
    answer = client.post("/api/query", json={"question": "Most expensive?"}, headers=headers)
    assert answer.json()["rows"][0] == ["Air Fryer", 5999]
    assert "currency is unknown" in llm.calls[1][0]

    assert client.delete("/api/connections", headers=headers).status_code == 204
    assert client.get("/api/schema", headers=headers).status_code == 404


def test_attack_is_refused_on_a_connected_database(client: TestClient) -> None:
    headers = {"X-Upload-Key": connect(client).json()["key"]}
    for sql in ("DELETE FROM orders", "SELECT * FROM pg_user", "SELECT pg_read_file('x')",
                "SELECT set_config('transaction_read_only', 'off', true)",
                "SELECT * FROM dblink('host=10.0.0.1', 'SELECT 1') AS t(a int)"):
        body = {"question": "Break it", "sql": sql}
        assert client.post("/api/sql", json=body, headers=headers).status_code == 422, sql


def test_private_databases_are_refused_by_default(client: TestClient) -> None:
    assert Settings.model_fields["allow_private_databases"].default is False
    allow_private(False)
    response = connect(client)
    assert response.status_code == 422
    assert "private network" in response.json()["detail"]
