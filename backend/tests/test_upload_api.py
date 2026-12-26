"""Tests for asking questions about an uploaded file, through the whole application."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.file_reader import MAX_FILE_BYTES
from app.llm_client import get_llm_client
from app.main import app
from app.rate_limiter import RateLimiter, get_rate_limiter
from app.sql_validator import UnsafeQueryError, validate_sql
from app.uploads import UploadStore, get_upload_store
from tests.test_query import FakeLLM
from tests.test_uploads import CSV

TOTAL_SQL = "SELECT city, SUM(amount) AS total FROM orders GROUP BY city ORDER BY city"

# Queries that a good AI writes for SQLite. The validator rebuilds each one, so
# this also checks that rebuilding does not change the answer.
SQLITE_QUERIES = {
    "total": (TOTAL_SQL, [["Delhi", 50], ["Pune", 0.3]]),
    "filter": ("SELECT COUNT(*) FROM orders WHERE city LIKE 'pune'", [[2]]),
    "months": (
        "SELECT strftime('%Y-%m', order_date) AS month, COUNT(*) AS n FROM orders "
        "GROUP BY strftime('%Y-%m', order_date) ORDER BY month",
        [["2026-11", 1], ["2026-12", 2]],
    ),
    "date steps": (
        "SELECT DISTINCT date(order_date, 'start of month', '-1 month') AS d "
        "FROM orders WHERE city = 'Delhi'",
        [["2026-11-01"]],
    ),
    "now": ("SELECT COUNT(*) FROM orders WHERE order_date < date('now', '+200 years')", [[3]]),
    "days between": (
        "SELECT julianday('2026-12-02') - julianday(order_date) FROM orders WHERE amount = 0.2",
        [[1]],
    ),
    "percent": (
        "SELECT ROUND(100.0 * SUM(CASE WHEN status = 'Completed' THEN 1 ELSE 0 END) "
        "/ COUNT(*), 1) FROM orders",
        [[66.7]],
    ),
    "with and rank": (
        "WITH t AS (SELECT city, SUM(amount) AS s FROM orders GROUP BY city) "
        "SELECT city, RANK() OVER (ORDER BY s DESC) AS place FROM t ORDER BY place",
        [["Delhi", 1], ["Pune", 2]],
    ),
}


@pytest.fixture
def client() -> Iterator[TestClient]:
    store = UploadStore()
    app.dependency_overrides[get_rate_limiter] = lambda: RateLimiter(1000)
    app.dependency_overrides[get_upload_store] = lambda: store
    yield TestClient(app)
    app.dependency_overrides.clear()


def upload(client: TestClient, content: bytes = CSV, name: str = "orders.csv"):
    return client.post("/api/uploads", content=content, headers={"X-File-Name": name})


@pytest.fixture
def headers(client: TestClient) -> dict[str, str]:
    return {"X-Upload-Key": upload(client).json()["key"]}


def use_ai(*replies: str) -> FakeLLM:
    llm = FakeLLM(*replies)
    app.dependency_overrides[get_llm_client] = lambda: llm
    return llm


def test_upload_describes_the_file(client: TestClient) -> None:
    response = upload(client, name="My%20orders.csv")
    body = response.json()
    assert response.status_code == 201
    assert body["file_name"] == "My orders.csv"
    assert body["tables"][0]["name"] == "my_orders"
    assert response.headers["cache-control"] == "private, no-store"


def test_question_is_answered_from_the_upload(client: TestClient, headers: dict) -> None:
    llm = use_ai(TOTAL_SQL, "Delhi has the highest total.")
    response = client.post("/api/query", json={"question": "Total by city"}, headers=headers)

    assert response.status_code == 200
    assert response.json()["rows"] == [["Delhi", 50], ["Pune", 0.3]]
    assert "SQLite" in llm.calls[0][0]
    assert "status is one of" in llm.calls[0][0]
    assert "Table customers" not in llm.calls[0][0]
    assert "currency is unknown" in llm.calls[1][0]


def test_sample_store_still_uses_postgresql(client: TestClient, headers: dict) -> None:
    llm = use_ai("SELECT COUNT(*) FROM customers", "There are 200 customers.")
    response = client.post("/api/query", json={"question": "How many customers?"})
    assert response.json()["rows"] == [[200]]
    assert "PostgreSQL" in llm.calls[0][0]


@pytest.mark.parametrize(
    ("sql", "expected"), SQLITE_QUERIES.values(), ids=SQLITE_QUERIES.keys()
)
def test_common_sqlite_queries_work(
    client: TestClient, headers: dict, sql: str, expected: list
) -> None:
    response = client.post(
        "/api/sql", json={"question": "My query", "sql": sql}, headers=headers
    )
    assert response.status_code == 200, response.text
    assert response.json()["rows"] == expected


@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM orders",
        "DROP TABLE orders",
        "SELECT * FROM sqlite_master",
        "SELECT * FROM customers",  # The sample store is not reachable from here.
        "ATTACH DATABASE 'other.db' AS other",
        "PRAGMA table_info(orders)",
        "SELECT load_extension('evil')",
        "SELECT * FROM pragma_database_list",
        "SELECT 1; DROP TABLE orders",
    ],
)
def test_attacks_on_uploads_are_refused(client: TestClient, headers: dict, sql: str) -> None:
    with pytest.raises(UnsafeQueryError):
        validate_sql(sql, {"orders"}, "sqlite")

    use_ai(sql, sql)
    response = client.post("/api/query", json={"question": "Break it"}, headers=headers)
    assert response.status_code == 422
    assert client.get("/api/schema/orders", headers=headers).status_code == 200


def test_wrong_key_gives_404_and_never_the_sample_store(client: TestClient) -> None:
    response = client.get("/api/schema", headers={"X-Upload-Key": "wrong"})
    assert response.status_code == 404
    assert "upload or connect it again" in response.json()["detail"]


def test_file_can_be_deleted(client: TestClient, headers: dict) -> None:
    assert client.delete("/api/uploads", headers=headers).status_code == 204
    assert client.get("/api/schema", headers=headers).status_code == 404


def test_large_file_is_stopped(client: TestClient) -> None:
    assert upload(client, b"x" * (MAX_FILE_BYTES + 1)).status_code == 413


def test_unusable_file_is_explained(client: TestClient) -> None:
    response = upload(client, b"%PDF", "report.pdf")
    assert response.status_code == 422
    assert "CSV or Excel" in response.json()["detail"]
