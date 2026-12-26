"""Checks AI-generated SQL before it is allowed near the database.

The SQL is parsed into a tree, and the tree is checked. This is safer than
searching the text for words: a word search would block the harmless filter
status = 'DROP' and could be fooled by comments or unusual spacing.

This is the first lock. The second is the database itself: a read-only user in
PostgreSQL, or a list of allowed actions for uploaded files (uploads.py).
"""

import sqlglot
from sqlglot import exp
from sqlglot.errors import SqlglotError

MAX_SQL_LENGTH = 10_000

# Parts that change data, change tables, lock rows, or that sqlglot cannot
# understand (Command). None of them may appear anywhere, even inside a subquery.
FORBIDDEN_PARTS = (exp.DML, exp.DDL, exp.Command, exp.Into, exp.Lock)

# sqlglot knows most common functions. One it does not know is blocked unless it
# is on this list, because some functions read files or run other SQL.
EXTRA_SAFE_FUNCTIONS = {
    "postgres": {
        "age", "cume_dist", "date_part", "dense_rank", "make_date", "ntile",
        "percent_rank", "rank", "to_char",
    },
    "sqlite": {
        "cume_dist", "date", "datetime", "dense_rank", "format", "ifnull", "iif", "instr",
        "julianday", "ntile", "percent_rank", "printf", "rank", "strftime", "time",
        "total", "unixepoch",
    },
}

# The name of the main schema can be written before a table: public.orders
MAIN_SCHEMA = {"postgres": "public", "sqlite": "main"}


class UnsafeQueryError(ValueError):
    """The query broke a rule. The message is safe to show to the user."""


def validate_sql(sql: str, allowed_tables: set[str], dialect: str = "postgres") -> str:
    """Return a clean version of the SQL, or raise UnsafeQueryError."""
    query = _parse_single_query(sql, dialect)

    if query.find(*FORBIDDEN_PARTS):
        raise UnsafeQueryError("Only queries that read data are allowed.")

    _check_functions(query, EXTRA_SAFE_FUNCTIONS[dialect])
    _check_tables(query, allowed_tables, dialect)

    # Rebuild the SQL from the tree we checked, so that what runs is exactly
    # what was validated. Comments are dropped.
    return query.sql(dialect=dialect, comments=False, pretty=True)


def _parse_single_query(sql: str, dialect: str) -> exp.Query:
    if len(sql) > MAX_SQL_LENGTH:
        raise UnsafeQueryError("The query is too long.")

    try:
        parsed = sqlglot.parse(sql, read=dialect)
    except (SqlglotError, RecursionError) as error:
        raise UnsafeQueryError("The query is not valid SQL.") from error

    # A trailing semicolon can produce an empty statement, which is harmless.
    statements = [
        statement for statement in parsed
        if statement is not None and not isinstance(statement, exp.Semicolon)
    ]
    if not statements:
        raise UnsafeQueryError("The query is empty.")
    if len(statements) > 1:
        raise UnsafeQueryError("Only one query can run at a time.")

    # exp.Query covers SELECT, WITH ... SELECT and UNION.
    query = statements[0]
    if not isinstance(query, exp.Query):
        raise UnsafeQueryError("Only SELECT queries are allowed.")
    return query


def _check_functions(query: exp.Query, extra_safe: set[str]) -> None:
    for function in query.find_all(exp.Func):
        is_unknown = isinstance(function, exp.Anonymous)
        name = (function.name if is_unknown else function.sql_name()).lower()

        if name.startswith("pg_") or (is_unknown and name not in extra_safe):
            raise UnsafeQueryError(f"The function '{name}' is not allowed.")


def _check_tables(query: exp.Query, allowed_tables: set[str], dialect: str) -> None:
    for table in query.find_all(exp.Table):
        # A function used as a table, such as generate_series(), was checked above.
        if isinstance(table.this, exp.Func):
            continue

        if table.catalog or table.db.lower() not in ("", MAIN_SCHEMA[dialect]):
            raise UnsafeQueryError(f"The schema '{table.db}' is not available.")

        name = _get_real_name(table.this, dialect)
        if name not in allowed_tables and not _is_temporary_name(table, dialect):
            raise UnsafeQueryError(f"The table '{name}' is not available.")


def _get_real_name(identifier: exp.Expression, dialect: str) -> str:
    """The name that the database will look for.

    PostgreSQL reads Orders as orders, but "Orders" with quotes stays "Orders".
    SQLite never cares about capital letters.
    """
    is_exact = dialect == "postgres" and identifier.args.get("quoted")
    return identifier.name if is_exact else identifier.name.lower()


def _is_temporary_name(table: exp.Table, dialect: str) -> bool:
    """Is this a name created earlier by WITH (a CTE), not a real table?

    Order matters. In WITH pg_user AS (SELECT * FROM pg_user) ..., the inner
    pg_user is the REAL system table, because the CTE does not exist yet.
    """
    if table.db:
        return False

    name = _get_real_name(table.this, dialect)
    current_cte = None
    node = table.parent

    while node is not None:
        if isinstance(node, exp.CTE):
            current_cte = node
        elif isinstance(node, exp.Query):
            for cte in node.ctes:
                if cte is current_cte and not cte.parent.args.get("recursive"):
                    break
                if _get_real_name(cte.args["alias"].this, dialect) == name:
                    return True
                if cte is current_cte:
                    break
        node = node.parent

    return False
