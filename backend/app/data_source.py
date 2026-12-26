"""One shape for everything that can be asked questions.

query_service does not know whether the data is in the sample store, in an uploaded file
or in a visitor's own database. It only uses these methods, so a new kind of source needs no changes there.
"""

from dataclasses import dataclass
from typing import Protocol

from sqlalchemy import Engine

from app.api_models import DatabaseSchema
from app.query_runner import QueryResult, run_query
from app.schema_service import get_database_schema


class DataSource(Protocol):
    @property
    def dialect(self) -> str:
        """The kind of SQL it understands: "postgres" or "sqlite"."""

    @property
    def uses_rupees(self) -> bool: ...

    def get_schema(self) -> DatabaseSchema: ...

    def run(self, sql: str, max_rows: int) -> QueryResult: ...


@dataclass(frozen=True)
class PostgresSource:
    """The sample store."""

    engine: Engine
    dialect: str = "postgres"
    uses_rupees: bool = True

    def get_schema(self) -> DatabaseSchema:
        return get_database_schema(self.engine)

    def run(self, sql: str, max_rows: int) -> QueryResult:
        return run_query(self.engine, sql, max_rows)
