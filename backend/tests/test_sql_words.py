"""Tests for names that need quotes in SQL."""

from app import prompts
from app.api_models import ColumnInfo, DatabaseSchema, TableInfo
from app.sql_words import quote_if_needed


def test_names_are_quoted_only_when_needed() -> None:
    assert quote_if_needed("orders") == "orders"
    assert quote_if_needed("order") == '"order"'
    assert quote_if_needed("User") == '"User"'
    assert quote_if_needed('my "table"') == '"my ""table"""'


def test_ai_sees_names_with_their_quotes() -> None:
    column = ColumnInfo(name="createdAt", type="DATE", nullable=False, primary_key=False)
    schema = DatabaseSchema(tables=[TableInfo(name="User", columns=[column], foreign_keys=[])])
    instructions = prompts.build_sql_instructions(schema)
    assert 'Table "User"' in instructions
    assert '- "createdAt" DATE' in instructions
    assert prompts.QUOTES_NOTE in instructions
