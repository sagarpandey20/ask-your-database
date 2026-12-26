"""Reads the structure of the connected database: tables, columns and links.

Only tables and columns that our database user may read are included. PostgreSQL
permissions are the single source of truth: hide a column there, and the AI never
even learns that it exists.
"""

from collections import defaultdict

from sqlalchemy import Engine, inspect, text
from sqlalchemy.engine import Inspector

from app.api_models import ColumnInfo, DatabaseSchema, ForeignKeyInfo, TableInfo

SCHEMA_NAME = "public"


def get_database_schema(engine: Engine) -> DatabaseSchema:
    """Describe every table we may read."""
    inspector = inspect(engine)
    readable = _get_readable_columns(engine)
    table_names = sorted(
        name for name in inspector.get_table_names(schema=SCHEMA_NAME) if name in readable
    )
    return DatabaseSchema(
        tables=[_read_table(inspector, name, readable[name]) for name in table_names]
    )


def get_table(engine: Engine, table_name: str) -> TableInfo | None:
    """Describe one table, or return None if it does not exist or is private."""
    schema = get_database_schema(engine)
    return next((table for table in schema.tables if table.name == table_name), None)


def _get_readable_columns(engine: Engine) -> dict[str, set[str]]:
    """Map each table to the columns we may read.

    PostgreSQL lists a column in information_schema.columns only if the current
    user has some permission on it.
    """
    query = text(
        "SELECT table_name, column_name FROM information_schema.columns "
        "WHERE table_schema = :schema"
    )
    readable: dict[str, set[str]] = defaultdict(set)
    with engine.connect() as connection:
        for table_name, column_name in connection.execute(query, {"schema": SCHEMA_NAME}):
            readable[table_name].add(column_name)
    return dict(readable)


def _read_table(inspector: Inspector, table_name: str, readable: set[str]) -> TableInfo:
    primary_key = inspector.get_pk_constraint(table_name, schema=SCHEMA_NAME)
    key_columns = primary_key["constrained_columns"]

    columns = [
        ColumnInfo(
            name=column["name"],
            type=str(column["type"]),
            nullable=column["nullable"],
            primary_key=column["name"] in key_columns,
            description=column.get("comment"),
        )
        for column in inspector.get_columns(table_name, schema=SCHEMA_NAME)
        if column["name"] in readable
    ]

    # A foreign key can use several columns, so pair each one with its target.
    foreign_keys = [
        ForeignKeyInfo(
            column=column,
            references_table=key["referred_table"],
            references_column=target,
        )
        for key in inspector.get_foreign_keys(table_name, schema=SCHEMA_NAME)
        for column, target in zip(key["constrained_columns"], key["referred_columns"])
    ]

    rules = [
        check["sqltext"]
        for check in inspector.get_check_constraints(table_name, schema=SCHEMA_NAME)
    ]

    return TableInfo(
        name=table_name,
        description=inspector.get_table_comment(table_name, schema=SCHEMA_NAME)["text"],
        columns=columns,
        foreign_keys=foreign_keys,
        rules=rules,
    )
