"""Words with a special meaning in SQL. As names, they need double quotes."""

import re

PLAIN_NAME = re.compile(r"[a-z_][a-z0-9_]*")

SQL_WORDS = set("""
    all alter analyse analyze and any array as asc asymmetric between both by case cast
    check collate column commit constraint create cross current current_date current_role
    current_time current_timestamp current_user default deferrable delete desc distinct do
    drop else end escape except exists false fetch filter following for foreign from full
    grant group having if in index initially inner insert intersect into is isnull join key
    lateral leading left like limit localtime localtimestamp natural not notnull null offset
    on only or order outer over partition placing preceding primary range recursive
    references returning right row rows select session_user set some symmetric table then to
    trailing transaction trigger true union unique update user using values variadic view
    when where window with
""".split())


def needs_quotes(name: str) -> bool:
    return name in SQL_WORDS or not PLAIN_NAME.fullmatch(name)


def quote_if_needed(name: str) -> str:
    """User becomes "User", because PostgreSQL would read it as user without quotes."""
    return '"' + name.replace('"', '""') + '"' if needs_quotes(name) else name
