"""The shape of the JSON that the API receives and returns."""

from typing import Annotated, Any

from pydantic import BaseModel, Field, SecretStr, StringConstraints

from app.sql_validator import MAX_SQL_LENGTH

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


Sql = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_SQL_LENGTH)
]


class PreviousQuery(BaseModel):
    """The answer that a follow-up question refers to."""

    question: Question
    sql: Sql


class QueryRequest(BaseModel):
    question: Question
    previous: PreviousQuery | None = None


class SqlRequest(BaseModel):
    """SQL edited by the user, or saved earlier."""

    question: Question
    sql: Sql


class UploadResponse(BaseModel):
    key: str  # A secret. Whoever has it can ask questions about the file.
    file_name: str
    uses_rupees: bool
    tables: list[TableInfo]


class ConnectionRequest(BaseModel):
    # SecretStr is printed as ****, so the password cannot end up in a log by accident.
    address: SecretStr = Field(min_length=1, max_length=2000)


class ConnectionResponse(BaseModel):
    key: str  # A secret. Whoever has it can ask questions about the database.
    database_name: str
    uses_rupees: bool
    tables: list[TableInfo]


class SuggestionsResponse(BaseModel):
    questions: list[str]


class QueryResponse(BaseModel):
    question: str
    sql: str
    columns: list[str]
    rows: list[list[Any]]
    row_count: int
    truncated: bool  # True if the query had more rows than we return.
    explanation: str | None
    execution_ms: float  # Time spent in the database.
    total_ms: float  # The whole request. Most of it is usually the AI.
    attempts: int
