"""Runs validated SQL and returns rows that can be sent as JSON."""

import time
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from psycopg.errors import QueryCanceled
from sqlalchemy import Engine
from sqlalchemy.exc import DBAPIError, OperationalError


class QueryFailedError(Exception):
    """PostgreSQL rejected the query, for example because of a wrong column name."""


class QueryTimeoutError(Exception):
    """The query was stopped because it ran for too long."""


@dataclass
class QueryResult:
    columns: list[str]
    rows: list[list[Any]]
    truncated: bool
    execution_ms: float


def run_query(engine: Engine, sql: str, max_rows: int) -> QueryResult:
    """Run SQL that validate_sql() has already approved."""
    started = time.perf_counter()

    try:
        with engine.connect() as connection:
            # stream_results: fetch only the rows we ask for, not the whole result.
            # no_parameters: treat % as a normal character, as in LIKE '%shoes%'.
            result = connection.execution_options(
                stream_results=True, no_parameters=True
            ).exec_driver_sql(sql)
            columns = list(result.keys())
            # Ask for one extra row, to find out whether there are more.
            rows = result.fetchmany(max_rows + 1)
    except OperationalError as error:
        if isinstance(error.orig, QueryCanceled):
            raise QueryTimeoutError from error
        raise  # The database is unreachable: main.py handles this.
    except DBAPIError as error:
        raise QueryFailedError(str(error.orig)) from error

    return QueryResult(
        columns=columns,
        rows=[[_to_json_value(value) for value in row] for row in rows[:max_rows]],
        truncated=len(rows) > max_rows,
        execution_ms=round((time.perf_counter() - started) * 1000, 1),
    )


def _to_json_value(value: Any) -> Any:
    """Convert PostgreSQL types that JSON does not have."""
    if isinstance(value, Decimal):
        if not value.is_finite():
            return None
        return int(value) if value == value.to_integral_value() else float(value)
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    return str(value)
