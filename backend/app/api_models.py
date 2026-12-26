"""The shape of the JSON that the API returns."""

from pydantic import BaseModel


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


class DatabaseSchema(BaseModel):
    tables: list[TableInfo]
