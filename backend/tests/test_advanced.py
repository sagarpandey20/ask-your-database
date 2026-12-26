"""Tests for follow-ups, edited SQL and suggestions."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.llm_client import get_llm_client
from app.main import app
from app.rate_limiter import RateLimiter, get_rate_limiter
from tests.test_query import GOOD_SQL, FakeLLM
from tests.test_security import ATTACKS


@pytest.fixture
def client() -> Iterator[TestClient]:
    app.dependency_overrides[get_rate_limiter] = lambda: RateLimiter(1000)
    yield TestClient(app)
    app.dependency_overrides.clear()


def use_ai(*replies: str) -> FakeLLM:
    llm = FakeLLM(*replies)
    app.dependency_overrides[get_llm_client] = lambda: llm
    return llm


def run_sql(client: TestClient, sql: str):
    return client.post("/api/sql", json={"question": "My query", "sql": sql})


def test_follow_up_sends_the_previous_question_and_query(client: TestClient) -> None:
    llm = use_ai(GOOD_SQL, "Explanation")
    previous = {"question": "Orders by city", "sql": "SELECT city FROM customers"}
    response = client.post(
        "/api/query", json={"question": "Only in Pune", "previous": previous}
    )

    assert response.status_code == 200
    assert "Orders by city" in llm.calls[0][1]
    assert "SELECT city FROM customers" in llm.calls[0][1]
    assert "Orders by city" in llm.calls[1][1]  # The explanation needs it too.


def test_previous_query_cannot_smuggle_in_an_attack(client: TestClient) -> None:
    attack = "DROP TABLE orders"
    use_ai(attack, attack)
    previous = {"question": "Orders by city", "sql": attack}
    response = client.post(
        "/api/query", json={"question": "Run it again", "previous": previous}
    )
    assert response.status_code == 422
    assert client.get("/api/schema/orders").status_code == 200


def test_total_time_includes_database_time(client: TestClient) -> None:
    use_ai(GOOD_SQL, "Explanation")
    body = client.post("/api/query", json={"question": "Show products"}).json()
    assert body["total_ms"] >= body["execution_ms"] > 0


def test_edited_sql_runs_without_the_ai(client: TestClient) -> None:
    llm = use_ai()
    response = run_sql(client, GOOD_SQL)

    assert response.status_code == 200
    assert response.json()["row_count"] == 3
    assert response.json()["explanation"] is None
    assert llm.calls == []


@pytest.mark.parametrize("sql", ATTACKS.values(), ids=ATTACKS.keys())
def test_edited_sql_passes_the_same_security_checks(client: TestClient, sql: str) -> None:
    response = run_sql(client, sql)
    assert response.status_code == 422
    assert "@example.com" not in response.text


def test_mistake_in_edited_sql_is_explained(client: TestClient) -> None:
    response = run_sql(client, "SELECT product_name FROM products")
    assert response.status_code == 422
    assert "product_name" in response.json()["detail"]


def test_edited_sql_that_is_too_long_is_rejected(client: TestClient) -> None:
    assert run_sql(client, "SELECT 1" + " + 1" * 5000).status_code == 422


def test_suggestions_are_returned(client: TestClient) -> None:
    llm = use_ai('```json\n["What is the total revenue?", "Which city orders most?"]\n```')
    response = client.post("/api/suggestions")
    assert response.json()["questions"] == [
        "What is the total revenue?", "Which city orders most?",
    ]
    assert "Table orders" in llm.calls[0][0]


@pytest.mark.parametrize("reply", ["Here are some ideas!", "{}", "[]", "[1, 2]"])
def test_unusable_suggestions_give_a_clear_error(client: TestClient, reply: str) -> None:
    use_ai(reply)
    assert client.post("/api/suggestions").status_code == 503
