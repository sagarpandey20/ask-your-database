"""Tests for the evaluation itself. A wrong checker would give a false score."""

import pytest

from app.database import get_engine
from app.query_runner import run_query
from evaluation.compare import same_answer
from evaluation.questions import CASES


@pytest.mark.parametrize(
    ("expected", "actual", "ordered", "result"),
    [
        ([["Pan", 10.004]], [["pan", 10.0]], False, True),
        ([["Pan", 10]], [[7, "Pan", 10]], False, True),  # An extra column is fine.
        ([["A", 1], ["B", 2]], [["B", 2], ["A", 1]], False, True),
        ([["A", 1], ["B", 2]], [["B", 2], ["A", 1]], True, False),
        ([["2026-11-01T00:00:00+00:00", 5]], [["2026-11", 5]], False, True),
        ([["A", 1]], [["A", 2]], False, False),
        ([["A", 1]], [["A", 1], ["B", 2]], False, False),
        ([["A", 1], ["A", 1]], [["A", 1], ["B", 1]], False, False),
    ],
)
def test_comparison(expected: list, actual: list, ordered: bool, result: bool) -> None:
    assert same_answer(expected, actual, ordered) is result


@pytest.mark.parametrize("case", [c for c in CASES if c.sql], ids=lambda c: c.question)
def test_reference_queries_return_data(case) -> None:
    assert run_query(get_engine(), case.sql, 200).rows
