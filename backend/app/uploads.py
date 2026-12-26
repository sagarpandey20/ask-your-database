"""Keeps each uploaded file in its own small, temporary SQLite database.

Why not our PostgreSQL database? Its user can only read, and it should stay that
way. A separate file for each upload also means that one visitor's query has no
way to reach another visitor's data: it is simply not in the same database.
"""

import hashlib
import math
import secrets
import sqlite3
import tempfile
import time
from collections.abc import Callable
from contextlib import closing
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from threading import Lock, Semaphore
from typing import Any

from app.api_models import ColumnInfo, DatabaseSchema, TableInfo
from app.file_reader import ParsedTable, read_file
from app.query_runner import QueryFailedError, QueryResult, QueryTimeoutError

MAX_IDLE_SECONDS = 2 * 60 * 60
MAX_AGE_SECONDS = 24 * 60 * 60
MAX_UPLOADS = 20  # For everyone together. The free server has little memory and disk.
MAX_UPLOADS_PER_VISITOR = 3

QUERY_SECONDS = 5
MAX_VALUE_BYTES = 1_000_000  # Stops a query from building one enormous text.
MAX_LISTED_VALUES = 12
MAX_LISTED_LENGTH = 40

# The second lock. SQLite asks about every action before it runs a query, and
# everything that is not on this list is refused: writing, ATTACH, PRAGMA, ...
ALLOWED_ACTIONS = {
    sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ,
    sqlite3.SQLITE_FUNCTION, sqlite3.SQLITE_RECURSIVE,
}
FORBIDDEN_FUNCTIONS = {"load_extension", "fts3_tokenizer"}


class UploadMissingError(Exception):
    """There is no upload with this key, or it was already deleted."""


class UploadLimitError(Exception):
    """There is no room for another file. The message is safe to show to the user."""


@dataclass
class UploadedData:
    """One uploaded file. It has the same methods as PostgresSource."""

    path: Path
    schema: DatabaseSchema
    uses_rupees: bool
    visitor: str
    created_at: float
    used_at: float

    dialect = "sqlite"

    def get_schema(self) -> DatabaseSchema:
        return self.schema

    def run(self, sql: str, max_rows: int) -> QueryResult:
        """Run SQL that validate_sql() has already approved."""
        started = time.perf_counter()
        deadline = started + QUERY_SECONDS

        try:
            # mode=ro opens the file for reading only.
            with closing(sqlite3.connect(f"{self.path.as_uri()}?mode=ro", uri=True)) as connection:
                connection.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, MAX_VALUE_BYTES)
                connection.set_authorizer(_authorize)
                # Called regularly while a query runs. Returning True stops the query.
                connection.set_progress_handler(lambda: time.perf_counter() > deadline, 10_000)

                cursor = connection.execute(sql)
                columns = [column[0] for column in cursor.description]
                rows = cursor.fetchmany(max_rows + 1)
        except sqlite3.Error as error:
            if getattr(error, "sqlite_errorcode", None) == sqlite3.SQLITE_INTERRUPT:
                raise QueryTimeoutError from error
            raise QueryFailedError(str(error)) from error

        return QueryResult(
            columns=columns,
            rows=[[_to_json_value(value) for value in row] for row in rows[:max_rows]],
            truncated=len(rows) > max_rows,
            execution_ms=round((time.perf_counter() - started) * 1000, 1),
        )


class UploadStore:
    """Remembers the uploads and deletes the old ones."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._uploads: dict[str, UploadedData] = {}
        self._lock = Lock()  # Protects the dictionary above.
        self._reading = Semaphore(1)  # Reading a file needs memory, so one at a time.
        # Python deletes this folder when the server stops.
        self._folder = tempfile.TemporaryDirectory(prefix="ask-your-database-")

    def add(
        self, file_name: str, content: bytes, visitor: str, list_values: bool = True
    ) -> tuple[str, UploadedData]:
        """Store a file. Returns the secret key that is needed to use it."""
        with self._reading:
            self._check_space(visitor)
            tables = read_file(file_name, content)
            path = Path(self._folder.name) / f"{secrets.token_hex(16)}.db"
            try:
                _write_database(path, tables)
            except BaseException:
                path.unlink(missing_ok=True)
                raise

            now = self._clock()
            upload = UploadedData(
                path=path,
                schema=DatabaseSchema(tables=[_describe(t, list_values) for t in tables]),
                uses_rupees=any(table.uses_rupees for table in tables),
                visitor=visitor,
                created_at=now,
                used_at=now,
            )
            key = secrets.token_urlsafe(32)
            with self._lock:
                self._uploads[_hash(key)] = upload
            return key, upload

    def get(self, key: str) -> UploadedData:
        self.remove_expired()
        with self._lock:
            upload = self._uploads.get(_hash(key))
            if upload is None:
                raise UploadMissingError
            upload.used_at = self._clock()
            return upload

    def delete(self, key: str) -> None:
        with self._lock:
            upload = self._uploads.pop(_hash(key), None)
        if upload is not None:
            upload.path.unlink(missing_ok=True)

    def remove_expired(self) -> None:
        now = self._clock()
        with self._lock:
            expired = [
                name for name, upload in self._uploads.items()
                if now - upload.used_at > MAX_IDLE_SECONDS
                or now - upload.created_at > MAX_AGE_SECONDS
            ]
            removed = [self._uploads.pop(name) for name in expired]
        for upload in removed:
            upload.path.unlink(missing_ok=True)

    def _check_space(self, visitor: str) -> None:
        self.remove_expired()
        with self._lock:
            uploads = list(self._uploads.values())
        if sum(upload.visitor == visitor for upload in uploads) >= MAX_UPLOADS_PER_VISITOR:
            raise UploadLimitError(
                f"You already have {MAX_UPLOADS_PER_VISITOR} files here. Remove one first."
            )
        if len(uploads) >= MAX_UPLOADS:
            raise UploadLimitError("The free server is full right now. Please try again later.")


@lru_cache
def get_upload_store() -> UploadStore:
    """Create one store for the whole application."""
    return UploadStore()


def _hash(key: str) -> str:
    """We only keep a fingerprint of the key, in the same way as with passwords."""
    return hashlib.sha256(key.encode()).hexdigest()


def _write_database(path: Path, tables: list[ParsedTable]) -> None:
    """The names were cleaned by file_reader, and the values are sent separately."""
    with closing(sqlite3.connect(path)) as connection, connection:
        for table in tables:
            # DATE is stored as text, such as 2026-12-26, because SQLite has no date type.
            columns = ", ".join(
                f'"{c.name}" {c.type if c.type in ("INTEGER", "REAL") else "TEXT"}'
                for c in table.columns
            )
            connection.execute(f'CREATE TABLE "{table.name}" ({columns})')
            places = ", ".join("?" * len(table.columns))
            connection.executemany(f'INSERT INTO "{table.name}" VALUES ({places})', table.rows)


def _describe(table: ParsedTable, list_values: bool) -> TableInfo:
    columns = [
        ColumnInfo(
            name=column.name,
            type=column.type,
            nullable=any(row[index] is None for row in table.rows),
            primary_key=False,
            description=column.description,
        )
        for index, column in enumerate(table.columns)
    ]
    return TableInfo(
        name=table.name,
        description=f"{len(table.rows)} rows",
        columns=columns,
        foreign_keys=[],
        rules=_list_values(table) if list_values else [],
    )


def _list_values(table: ParsedTable) -> list[str]:
    """Tell the AI that status is "Completed" and not "complete", for example."""
    rules = []
    for index, column in enumerate(table.columns):
        if column.type != "TEXT":
            continue
        values = {row[index] for row in table.rows if row[index] is not None}
        # If every row is different, these are names or notes, not a fixed set.
        is_a_set = 0 < len(values) <= MAX_LISTED_VALUES and len(values) < len(table.rows)
        if is_a_set and all(len(value) <= MAX_LISTED_LENGTH for value in values):
            listed = ", ".join(repr(value) for value in sorted(values))
            rules.append(f"{column.name} is one of: {listed}")
    return rules


def _authorize(action: int, first: str | None, second: str | None, *_: Any) -> int:
    if action not in ALLOWED_ACTIONS:
        return sqlite3.SQLITE_DENY
    if action == sqlite3.SQLITE_READ and (first or "").lower().startswith("sqlite_"):
        return sqlite3.SQLITE_DENY
    if action == sqlite3.SQLITE_FUNCTION and (second or "").lower() in FORBIDDEN_FUNCTIONS:
        return sqlite3.SQLITE_DENY
    return sqlite3.SQLITE_OK


def _to_json_value(value: Any) -> Any:
    if isinstance(value, float):
        # Adding decimals can give 0.30000000000000004. JSON has no infinity.
        return round(value, 6) if math.isfinite(value) else None
    return str(value) if isinstance(value, bytes) else value
