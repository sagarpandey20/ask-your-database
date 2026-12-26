"""Decides whether two query results contain the same answer.

The AI may name columns differently or add a useful extra one, so we compare
values and ignore column names.
"""

import re
from collections import Counter
from typing import Any

FIRST_OF_MONTH = re.compile(r"^(\d{4}-\d{2})(-01(T.*)?)?$")


def same_answer(expected: list[list[Any]], actual: list[list[Any]], ordered: bool) -> bool:
    if len(expected) != len(actual):
        return False

    wanted = [_normalise(row) for row in expected]
    found = [_normalise(row) for row in actual]
    if ordered:
        return all(_contains(row, needed) for row, needed in zip(found, wanted))

    for needed in wanted:
        match = next((row for row in found if _contains(row, needed)), None)
        if match is None:
            return False
        found.remove(match)
    return True


def _contains(row: Counter, needed: Counter) -> bool:
    return not needed - row


def _normalise(row: list[Any]) -> Counter:
    return Counter(_normalise_value(value) for value in row)


def _normalise_value(value: Any) -> Any:
    if isinstance(value, (int, float)):
        return round(float(value), 2)
    if isinstance(value, str):
        month = FIRST_OF_MONTH.match(value)
        return month.group(1) if month else value.strip().lower()
    return value
