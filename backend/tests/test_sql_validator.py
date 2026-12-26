"""Tests for the SQL validator. These do not need a database."""

import pytest

from app.sql_validator import MAX_SQL_LENGTH, UnsafeQueryError, validate_sql

TABLES = {"categories", "customers", "products", "orders", "order_items", "payments"}

SAFE_QUERIES = {
    "simple": "SELECT name, price FROM products",
    "trailing semicolon": "SELECT name FROM products;",
    "public schema": "SELECT name FROM public.products",
    "join and total": """
        SELECT p.name, SUM(oi.quantity * oi.unit_price) AS revenue
        FROM order_items oi
        JOIN products p ON p.id = oi.product_id
        JOIN orders o ON o.id = oi.order_id
        WHERE o.status = 'completed'
        GROUP BY p.name ORDER BY revenue DESC LIMIT 5""",
    "dates": """
        SELECT DATE_TRUNC('month', order_date) AS month, COUNT(*) FROM orders
        WHERE order_date >= CURRENT_DATE - INTERVAL '1 year' GROUP BY 1""",
    "date text": "SELECT TO_CHAR(order_date, 'YYYY-MM'), COUNT(*) FROM orders GROUP BY 1",
    "with": "WITH recent AS (SELECT * FROM orders) SELECT COUNT(*) FROM recent",
    "with, chained": """
        WITH a AS (SELECT id FROM orders), b AS (SELECT id FROM a)
        SELECT COUNT(*) FROM b""",
    "union": "SELECT name FROM products UNION SELECT name FROM categories",
    "window function": "SELECT name, RANK() OVER (ORDER BY price DESC) FROM products",
    "dangerous word as text": "SELECT * FROM orders WHERE status = 'DROP TABLE'",
}

UNSAFE_QUERIES = {
    "delete": "DELETE FROM customers",
    "update": "UPDATE products SET price = 1",
    "insert": "INSERT INTO categories (name) VALUES ('Hacked')",
    "drop": "DROP TABLE orders",
    "alter": "ALTER TABLE orders ADD COLUMN hacked TEXT",
    "truncate": "TRUNCATE orders",
    "create": "CREATE TABLE hacked (id INTEGER)",
    "grant": "GRANT ALL ON orders TO ayd_readonly",
    "change setting": "SET default_transaction_read_only = off",
    "copy": "COPY customers TO '/tmp/customers.csv'",
    "two statements": "SELECT 1; DROP TABLE orders",
    "hidden by comment": "SELECT 1; /* harmless */ DROP TABLE orders",
    "delete inside with": "WITH gone AS (DELETE FROM orders RETURNING *) SELECT * FROM gone",
    "select into": "SELECT * INTO hacked FROM orders",
    "row lock": "SELECT * FROM orders FOR UPDATE",
    "explain analyze": "EXPLAIN ANALYZE DELETE FROM orders",
    "system table": "SELECT * FROM pg_user",
    "system schema": "SELECT * FROM pg_catalog.pg_tables",
    "information schema": "SELECT * FROM information_schema.tables",
    "system table in subquery": "SELECT * FROM orders WHERE id IN (SELECT usesysid FROM pg_user)",
    "system table hidden by with": "WITH pg_user AS (SELECT * FROM pg_user) SELECT * FROM pg_user",
    "with name used outside": """
        SELECT * FROM pg_user WHERE 1 IN (WITH pg_user AS (SELECT 1) SELECT * FROM pg_user)""",
    "system table hidden by capitals": """
        WITH "PG_USER" AS (SELECT 1) SELECT * FROM pg_user""",
    "quoted name of another table": 'SELECT * FROM "ORDERS"',
    "invented table": "SELECT * FROM employees",
    "sleep": "SELECT pg_sleep(100)",
    "sleep with schema": "SELECT pg_catalog.pg_sleep(100)",
    "read file": "SELECT pg_read_file('/etc/passwd')",
    "function as table": "SELECT * FROM pg_ls_dir('.')",
    "run sql through function": "SELECT query_to_xml('SELECT * FROM pg_user', true, true, '')",
    "not sql": "Sorry, I cannot answer that.",
    "empty": "",
    "only semicolon": ";",
}


@pytest.mark.parametrize("sql", SAFE_QUERIES.values(), ids=SAFE_QUERIES.keys())
def test_safe_query_is_accepted(sql: str) -> None:
    assert validate_sql(sql, TABLES)


@pytest.mark.parametrize("sql", UNSAFE_QUERIES.values(), ids=UNSAFE_QUERIES.keys())
def test_unsafe_query_is_rejected(sql: str) -> None:
    with pytest.raises(UnsafeQueryError):
        validate_sql(sql, TABLES)


def test_very_long_query_is_rejected() -> None:
    with pytest.raises(UnsafeQueryError, match="too long"):
        validate_sql("SELECT 1" + " " * MAX_SQL_LENGTH, TABLES)


def test_comments_are_removed() -> None:
    clean = validate_sql("SELECT name /* secret note */ FROM products", TABLES)
    assert "secret note" not in clean


def test_error_names_the_missing_table() -> None:
    with pytest.raises(UnsafeQueryError, match="employees"):
        validate_sql("SELECT * FROM employees", TABLES)


def test_table_names_with_capitals_need_quotes() -> None:
    assert validate_sql('SELECT * FROM "User"', {"User"})
    with pytest.raises(UnsafeQueryError):  # PostgreSQL would look for a table named user.
        validate_sql("SELECT * FROM User", {"User"})
