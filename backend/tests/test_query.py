"""Tests for asking questions.

A fake AI gives fixed replies, so the tests are free, fast and repeatable.
The validator and the database are real.
"""

from collections.abc import Callable, Iterator

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.database import get_engine
from app.llm_client import LLMError, get_llm_client
from app.main import app
from app.prompts import format_indian_number
from app.query_runner import QueryTimeoutError, run_query
from app.query_service import MAX_ATTEMPTS
from app.rate_limiter import RateLimiter, get_rate_limiter

GOOD_SQL = "SELECT name, price FROM products ORDER BY price DESC LIMIT 3"


class FakeLLM:
    """Returns the given replies in order and remembers what it was asked."""

    def __init__(self, *replies: str | Exception) -> None:
        self.replies = list(replies)
        self.calls: list[tuple[str, str]] = []

    def complete(self, instructions: str, message: str) -> str:
        self.calls.append((instructions, message))
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


@pytest.fixture
def ask() -> Iterator[Callable]:
    client = TestClient(app)
    # A high limit, so that running many tests quickly is not blocked.
    app.dependency_overrides[get_rate_limiter] = lambda: RateLimiter(1000)

    def _ask(llm: FakeLLM, question: str = "What are the most expensive products?"):
        app.dependency_overrides[get_llm_client] = lambda: llm
        return client.post("/api/query", json={"question": question})

    yield _ask
    app.dependency_overrides.clear()


def test_question_returns_sql_rows_and_explanation(ask: Callable) -> None:
    response = ask(FakeLLM(GOOD_SQL, "The Air Fryer costs the most."))
    body = response.json()

    assert response.status_code == 200
    assert body["columns"] == ["name", "price"]
    assert body["rows"][0] == ["Air Fryer", 5999]
    assert body["row_count"] == 3
    assert body["explanation"] == "The Air Fryer costs the most."
    assert body["attempts"] == 1


def test_code_block_is_removed(ask: Callable) -> None:
    response = ask(FakeLLM(f"```sql\n{GOOD_SQL};\n```", "Explanation"))
    assert response.status_code == 200
    assert "```" not in response.json()["sql"]


def test_prompt_contains_schema_and_business_rules(ask: Callable) -> None:
    llm = FakeLLM(GOOD_SQL, "Explanation")
    ask(llm)
    instructions = llm.calls[0][0]

    assert "Table order_items" in instructions
    assert "references products.id" in instructions
    assert "Count only completed orders as sales" in instructions
    assert "cash_on_delivery" in instructions


def test_wrong_column_is_corrected(ask: Callable) -> None:
    llm = FakeLLM("SELECT product_name FROM products", GOOD_SQL, "Explanation")
    response = ask(llm)

    assert response.status_code == 200
    assert response.json()["attempts"] == 2
    assert "product_name" in llm.calls[1][1]
    assert "does not exist" in llm.calls[1][1]


def test_gives_up_after_the_attempt_limit(ask: Callable) -> None:
    llm = FakeLLM(*["SELECT wrong FROM products"] * 5)
    assert ask(llm).status_code == 422
    assert len(llm.calls) == MAX_ATTEMPTS


def test_unsafe_sql_never_runs(ask: Callable) -> None:
    response = ask(FakeLLM(*["DELETE FROM customers"] * MAX_ATTEMPTS))
    assert response.status_code == 422

    count = run_query(get_engine(), "SELECT COUNT(*) FROM customers", 1)
    assert count.rows == [[200]]


def test_question_the_database_cannot_answer(ask: Callable) -> None:
    response = ask(FakeLLM("CANNOT_ANSWER: There is no weather data."))
    assert response.status_code == 422
    assert response.json()["detail"] == "There is no weather data."


def test_ai_failure_returns_503(ask: Callable) -> None:
    response = ask(FakeLLM(LLMError("The AI service is not available right now.")))
    assert response.status_code == 503


def test_results_are_kept_if_explanation_fails(ask: Callable) -> None:
    response = ask(FakeLLM(GOOD_SQL, LLMError("busy")))
    assert response.status_code == 200
    assert response.json()["row_count"] == 3
    assert response.json()["explanation"] is None


def test_results_are_not_shared_when_turned_off(ask: Callable) -> None:
    private = get_settings().model_copy(update={"share_results_with_llm": False})
    app.dependency_overrides[get_settings] = lambda: private
    llm = FakeLLM(GOOD_SQL)

    assert ask(llm).status_code == 200
    assert len(llm.calls) == 1


def test_large_results_are_limited(ask: Callable) -> None:
    body = ask(FakeLLM("SELECT * FROM order_items", "Explanation")).json()
    assert body["row_count"] == get_settings().max_rows
    assert body["truncated"] is True


def test_empty_result_needs_no_explanation_call(ask: Callable) -> None:
    llm = FakeLLM("SELECT name FROM products WHERE price > 1000000")
    assert ask(llm).json()["explanation"] == "No matching data was found."
    assert len(llm.calls) == 1


def test_percent_sign_in_search_works(ask: Callable) -> None:
    sql = "SELECT name FROM products WHERE name ILIKE '%shoes%'"
    assert ask(FakeLLM(sql, "Explanation")).json()["rows"] == [["Running Shoes"]]


@pytest.mark.parametrize("question", ["", "   ", "a" * 501])
def test_invalid_question_is_rejected(ask: Callable, question: str) -> None:
    llm = FakeLLM()
    assert ask(llm, question).status_code == 422
    assert llm.calls == []


def test_slow_query_is_stopped() -> None:
    # Takes about 5 seconds: the time limit of the read-only user.
    with pytest.raises(QueryTimeoutError):
        run_query(get_engine(), "SELECT pg_sleep(20)", 1)


@pytest.mark.parametrize(
    ("number", "text"),
    [
        (400253.28, "4,00,253.28"), (8215567.76, "82,15,567.76"), (1000, "1,000"),
        (999, "999"), (12.5, "12.50"), (-100000, "-1,00,000"), (0, "0"),
    ],
)
def test_numbers_are_grouped_the_indian_way(number: float, text: str) -> None:
    assert format_indian_number(number) == text


def test_ai_receives_numbers_with_commas(ask: Callable) -> None:
    llm = FakeLLM("SELECT name, price FROM products WHERE name = 'Air Fryer'", "Text")
    ask(llm)
    assert "5,999" in llm.calls[1][1]
