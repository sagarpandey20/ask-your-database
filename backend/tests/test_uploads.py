"""Tests for storing uploads and for the second lock around them.

These tests skip the SQL validator on purpose: SQLite itself must refuse attacks.
"""

from collections.abc import Iterator

import pytest

from app import uploads
from app.query_runner import QueryFailedError, QueryTimeoutError
from app.temporary_store import DataLimitError, DataMissingError
from app.uploads import (
    MAX_AGE_SECONDS, MAX_IDLE_SECONDS, MAX_UPLOADS, MAX_UPLOADS_PER_VISITOR, UploadedData,
    UploadStore,
)

CSV = b"""City,Status,Amount,Order date
Pune,Completed,0.1,2026-11-05
Pune,Completed,0.2,2026-12-01
Delhi,Cancelled,50,2026-12-02
"""


@pytest.fixture
def store() -> UploadStore:
    return UploadStore()


@pytest.fixture
def upload(store: UploadStore) -> Iterator[UploadedData]:
    yield store.add("orders.csv", CSV, "visitor")[1]


def test_questions_can_be_answered(upload: UploadedData) -> None:
    result = upload.run(
        "SELECT city, SUM(amount) AS total FROM orders GROUP BY city ORDER BY city", 200
    )
    assert result.columns == ["city", "total"]
    assert result.rows == [["Delhi", 50.0], ["Pune", 0.3]]  # Not 0.30000000000000004.


def test_months_and_temporary_names_work(upload: UploadedData) -> None:
    result = upload.run(
        "WITH m AS (SELECT strftime('%Y-%m', order_date) AS month FROM orders) "
        "SELECT month, COUNT(*) FROM m GROUP BY month ORDER BY month", 200,
    )
    assert result.rows == [["2026-11", 1], ["2026-12", 2]]
    assert upload.run("WITH m AS (SELECT city FROM orders) SELECT COUNT(*) FROM m", 1).rows == [[3]]


def test_rows_are_limited(upload: UploadedData) -> None:
    result = upload.run("SELECT * FROM orders", 2)
    assert len(result.rows) == 2
    assert result.truncated


@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM orders",
        "UPDATE orders SET amount = 0",
        "DROP TABLE orders",
        "CREATE TABLE hacked (id INTEGER)",
        "CREATE TEMP TABLE hacked (id INTEGER)",
        "PRAGMA table_info(orders)",
        "SELECT * FROM pragma_database_list",
        "SELECT * FROM sqlite_master",
        "SELECT load_extension('evil')",
        "SELECT 1; SELECT 2",
        "VACUUM INTO '/tmp/copy.db'",
        "SELECT hex(zeroblob(100000000))",
    ],
)
def test_sqlite_refuses_attacks_without_the_validator(upload: UploadedData, sql: str) -> None:
    with pytest.raises(QueryFailedError):
        upload.run(sql, 200)
    assert upload.run("SELECT COUNT(*) FROM orders", 1).rows == [[3]]


def test_one_upload_cannot_open_another(store: UploadStore, upload: UploadedData) -> None:
    _, other = store.add("secret.csv", b"password,x\nhunter2,1\n", "somebody else")
    with pytest.raises(QueryFailedError):
        upload.run(f"ATTACH DATABASE '{other.path}' AS stolen", 1)
    with pytest.raises(QueryFailedError):
        upload.run("SELECT * FROM secret", 1)


def test_endless_query_is_stopped(
    upload: UploadedData, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(uploads, "QUERY_SECONDS", 0.2)
    with pytest.raises(QueryTimeoutError):
        upload.run(
            "WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n) "
            "SELECT COUNT(*) FROM n", 1,
        )


def test_ai_is_told_the_possible_values(store: UploadStore) -> None:
    _, shared = store.add("orders.csv", CSV, "visitor")
    assert "status is one of: 'Cancelled', 'Completed'" in shared.schema.tables[0].rules

    _, private = store.add("orders.csv", CSV, "visitor", list_values=False)
    assert private.schema.tables[0].rules == []


def test_only_the_right_key_opens_an_upload(store: UploadStore) -> None:
    key, upload = store.add("orders.csv", CSV, "visitor")
    assert store.get(key) is upload
    with pytest.raises(DataMissingError):
        store.get(key + "x")


def test_deleted_file_is_really_gone(store: UploadStore) -> None:
    key, upload = store.add("orders.csv", CSV, "visitor")
    assert upload.path.exists()
    store.delete(key)
    assert not upload.path.exists()
    with pytest.raises(DataMissingError):
        store.get(key)


def test_unused_file_is_deleted() -> None:
    now = 0.0
    store = UploadStore(clock=lambda: now)
    key, upload = store.add("orders.csv", CSV, "visitor")

    now = MAX_IDLE_SECONDS - 1
    store.get(key)  # Using it starts the waiting time again.
    now += MAX_IDLE_SECONDS - 1
    store.get(key)
    now += MAX_IDLE_SECONDS + 1
    store.remove_expired()
    assert not upload.path.exists()


def test_file_is_deleted_after_a_day_even_if_it_is_used() -> None:
    now = 0.0
    store = UploadStore(clock=lambda: now)
    key, _ = store.add("orders.csv", CSV, "visitor")
    while now <= MAX_AGE_SECONDS:
        store.get(key)
        now += MAX_IDLE_SECONDS / 2
    with pytest.raises(DataMissingError):
        store.get(key)


def test_number_of_files_is_limited() -> None:
    store = UploadStore()
    for _ in range(MAX_UPLOADS_PER_VISITOR):
        store.add("orders.csv", CSV, "visitor")
    with pytest.raises(DataLimitError, match="Remove one"):
        store.add("orders.csv", CSV, "visitor")

    for number in range(MAX_UPLOADS - MAX_UPLOADS_PER_VISITOR):
        store.add("orders.csv", CSV, f"visitor {number}")
    with pytest.raises(DataLimitError, match="full"):
        store.add("orders.csv", CSV, "one more")


def test_damaged_file_leaves_nothing_behind(store: UploadStore) -> None:
    with pytest.raises(ValueError):
        store.add("a.xlsx", b"not excel", "visitor")
    assert len(store) == 0
