"""The shape of the JSON that the API receives and returns."""

from typing import Annotated, Any

from pydantic import BaseModel, StringConstraints

Question = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)
]


class HealthResponse(BaseModel):
    status: str
    database: str


class ColumnInfo(BaseModel):
    name: str
    type: str
    nullable: bool
    primary_key: bool
    description: str | None = None


class ForeignKeyInfo(BaseModel):
    column: str
    references_table: str
    references_column: str


class TableInfo(BaseModel):
    name: str
    description: str | None = None
    columns: list[ColumnInfo]
    foreign_keys: list[ForeignKeyInfo]
    rules: list[str] = []  # CHECK constraints, such as the allowed status values.


class DatabaseSchema(BaseModel):
    tables: list[TableInfo]


class QueryRequest(BaseModel):
    question: Question


class QueryResponse(BaseModel):
    question: str
    sql: str
    columns: list[str]
    rows: list[list[Any]]
    row_count: int
    truncated: bool  # True if the query had more rows than we return.
    explanation: str | None
    execution_ms: float
    attempts: int
