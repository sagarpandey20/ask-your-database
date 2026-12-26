"""Reads the structure of the connected database: tables, columns and links."""

from sqlalchemy import Engine, inspect
from sqlalchemy.engine import Inspector

from app.api_models import ColumnInfo, DatabaseSchema, ForeignKeyInfo, TableInfo

SCHEMA_NAME = "public"


def get_database_schema(engine: Engine) -> DatabaseSchema:
    """Describe every table."""
    inspector = inspect(engine)
    table_names = sorted(inspector.get_table_names(schema=SCHEMA_NAME))
    return DatabaseSchema(tables=[_read_table(inspector, name) for name in table_names])


def get_table(engine: Engine, table_name: str) -> TableInfo | None:
    """Describe one table, or return None if it does not exist."""
    inspector = inspect(engine)
    if table_name not in inspector.get_table_names(schema=SCHEMA_NAME):
        return None
    return _read_table(inspector, table_name)


def _read_table(inspector: Inspector, table_name: str) -> TableInfo:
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
