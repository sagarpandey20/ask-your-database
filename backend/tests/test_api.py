"""Tests for the API. PostgreSQL must be running with the sample data loaded."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from app.database import get_engine
from app.main import app


@pytest.fixture
def client() -> Iterator[TestClient]:
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_health_reports_database_connected(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "connected"}


def test_backend_connects_as_read_only_user() -> None:
    with get_engine().connect() as connection:
        user = connection.execute(text("SELECT current_user")).scalar_one()
    assert user == "ayd_readonly"


def test_schema_lists_all_tables(client: TestClient) -> None:
    response = client.get("/api/schema")
    assert response.status_code == 200
    names = {table["name"] for table in response.json()["tables"]}
    assert names == {
        "categories", "customers", "order_items", "orders", "payments", "products",
    }


def test_table_includes_keys_and_descriptions(client: TestClient) -> None:
    table = client.get("/api/schema/order_items").json()
    columns = {column["name"]: column for column in table["columns"]}

    assert columns["order_id"]["primary_key"] is True
    assert columns["quantity"]["primary_key"] is False
    assert "Revenue" in columns["unit_price"]["description"]
    assert {
        "column": "product_id",
        "references_table": "products",
        "references_column": "id",
    } in table["foreign_keys"]


def test_unknown_table_returns_404(client: TestClient) -> None:
    assert client.get("/api/schema/employees").status_code == 404


def test_invalid_table_name_returns_422(client: TestClient) -> None:
    assert client.get("/api/schema/orders;DROP TABLE orders").status_code == 422


def test_database_failure_returns_safe_message(client: TestClient) -> None:
    # Nothing listens on port 1, so this engine can never connect.
    broken_engine = create_engine("postgresql+psycopg://secret_user:secret_pw@127.0.0.1:1/x")
    app.dependency_overrides[get_engine] = lambda: broken_engine

    response = client.get("/api/health")

    assert response.status_code == 503
    assert "secret" not in response.text


def test_live_check_does_not_use_the_database(client: TestClient) -> None:
    broken_engine = create_engine("postgresql+psycopg://nobody@127.0.0.1:1/x")
    app.dependency_overrides[get_engine] = lambda: broken_engine
    assert client.get("/api/live").status_code == 200
