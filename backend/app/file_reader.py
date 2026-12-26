"""Turns an uploaded CSV or Excel file into tables with clean names and types.

Files come from strangers, so nothing about them is trusted: not the name, the
size, the column names or the contents.
"""

import csv
import io
import re
import unicodedata
import zipfile
from dataclasses import dataclass, field
from datetime import date, datetime, time
from pathlib import PurePath
from typing import Any

from openpyxl import load_workbook

MAX_FILE_BYTES = 4 * 1024 * 1024
MAX_UNZIPPED_BYTES = 40 * 1024 * 1024
MAX_ROWS = 50_000
MAX_COLUMNS = 50
MAX_TABLES = 5
MAX_NAME_LENGTH = 50

MISSING = {"", "na", "n/a", "#n/a", "nan", "null", "none", "-", "--"}
NUMBER = re.compile(r"-?\d+(\.\d+)?|-?\.\d+")
THOUSANDS = re.compile(r"-?\d{1,3}(,\d{2,3})+(\.\d+)?")  # 1,234,567 and 12,34,567
RUPEES = re.compile(r"₹|\brs\b\.?|\binr\b", re.IGNORECASE)
CURRENCY = re.compile(r"^(-?)\s*(?:₹|\$|€|£|rs\.?|inr)\s*(?=[\d.-])", re.IGNORECASE)

# When 03/04/2026 could be read both ways, the day comes first, as in India.
DATE_FORMATS = (
    "%Y-%m-%d", "%Y/%m/%d", "%d-%m-%Y", "%d/%m/%Y", "%d.%m.%Y", "%m/%d/%Y", "%m-%d-%Y",
    "%d-%b-%Y", "%d %b %Y", "%d %B %Y", "%b %d, %Y", "%B %d, %Y", "%d-%m-%y", "%d/%m/%y",
)
TIME_FORMATS = ("", " %H:%M", " %H:%M:%S", "T%H:%M:%S", " %I:%M %p", " %I:%M:%S %p")

# Words with a special meaning in SQL would need quotes, so they get a suffix.
SQL_WORDS = set("""
    all alter and any as asc between by case cast check column commit constraint create
    cross current current_date current_time current_timestamp default delete desc distinct
    drop else end escape except exists filter following for foreign from full group having
    if in index inner insert intersect into is isnull join key left like limit natural not
    notnull null offset on or order outer over partition preceding primary range recursive
    references right row rows select set table then to transaction trigger true false union
    unique update using values view when where window with
""".split())


class FileError(ValueError):
    """The file cannot be used. The message is safe to show to the user."""


@dataclass
class Column:
    name: str
    type: str  # TEXT, INTEGER, REAL, DATE or TIMESTAMP
    description: str | None = None


@dataclass
class ParsedTable:
    name: str
    columns: list[Column]
    rows: list[list[Any]] = field(repr=False)
    uses_rupees: bool = False


def read_file(file_name: str, content: bytes) -> list[ParsedTable]:
    """Return one table for a CSV file, or one for each sheet of an Excel file."""
    if not content:
        raise FileError("The file is empty.")
    if len(content) > MAX_FILE_BYTES:
        raise FileError("The file is too large. The limit is 4 MB.")

    path = PurePath(file_name.replace("\\", "/"))
    extension = path.suffix.lower()
    if extension in (".csv", ".tsv", ".txt"):
        sheets = [(path.stem, _read_csv(content))]
    elif extension == ".xlsx":
        sheets = _read_excel(content, path.stem)
    elif extension == ".xls":
        raise FileError("Old .xls files are not supported. Save it as .xlsx or CSV first.")
    else:
        raise FileError("Please choose a CSV or Excel (.xlsx) file.")

    tables: list[ParsedTable] = []
    used_names: set[str] = set()
    for name, rows in sheets:
        table = _build_table(_clean_name(name, "data", used_names), rows)
        if table is not None:
            tables.append(table)

    if not tables:
        raise FileError("The file needs a row of column names and at least one row of data.")
    return tables


# --- Reading rows ---------------------------------------------------------------


def _read_csv(content: bytes) -> list[list[Any]]:
    text = _decode(content)
    if "\0" in text:
        raise FileError("This does not look like a CSV file.")

    try:
        rows = csv.reader(io.StringIO(text, newline=""), delimiter=_find_delimiter(text))
        return _take_rows(rows)
    except csv.Error as error:
        raise FileError("The CSV file is damaged and could not be read.") from error


def _decode(content: bytes) -> str:
    if content.startswith((b"\xff\xfe", b"\xfe\xff")):
        return content.decode("utf-16", errors="replace")
    try:
        return content.decode("utf-8-sig")
    except UnicodeDecodeError:
        return content.decode("cp1252", errors="replace")  # Common in older Excel files.


def _find_delimiter(text: str) -> str:
    """Use the separator that splits the first rows into the most equal columns."""
    sample = io.StringIO(text[:20_000], newline="").readlines()[:10]

    def score(delimiter: str) -> int:
        widths = [len(row) for row in csv.reader(sample, delimiter=delimiter) if row]
        return min(widths, default=0)

    return max(",;\t|", key=score)


def _read_excel(content: bytes, file_stem: str) -> list[tuple[str, list[list[Any]]]]:
    try:
        # An .xlsx file is a zip. A tiny one can grow to fill all memory (a "zip bomb").
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            if sum(item.file_size for item in archive.infolist()) > MAX_UNZIPPED_BYTES:
                raise FileError("The Excel file holds too much data. Try a smaller one.")

        # data_only: read the results of formulas, not the formulas.
        workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        try:
            sheets = []
            for sheet in workbook.worksheets:
                sheet.reset_dimensions()  # Some programs write a wrong size here.
                rows = _take_rows(sheet.iter_rows(values_only=True))
                if rows:
                    sheets.append((sheet.title, rows))
        finally:
            workbook.close()
    except FileError:
        raise
    except Exception as error:  # openpyxl raises many kinds of errors for bad files.
        raise FileError("The Excel file could not be read. It may be damaged or locked.") from error

    if len(sheets) > MAX_TABLES:
        raise FileError(f"The file has {len(sheets)} sheets with data. The limit is {MAX_TABLES}.")
    # "Sheet1" tells the AI nothing. The file name is usually better.
    return [(file_stem, sheets[0][1])] if len(sheets) == 1 else sheets


def _take_rows(rows: Any) -> list[list[Any]]:
    """Collect the rows that are not empty, and stop as soon as a limit is passed."""
    taken: list[list[Any]] = []
    for row in rows:
        values = [value.strip() if isinstance(value, str) else value for value in row]
        while values and values[-1] in (None, ""):
            values.pop()
        if not values:
            continue
        if len(values) > MAX_COLUMNS:
            raise FileError(f"The file has more than {MAX_COLUMNS} columns.")
        if len(taken) > MAX_ROWS:  # One extra, because the first row holds the names.
            raise FileError(f"The file has more than {MAX_ROWS:,} rows.")
        taken.append(values)
    return taken


# --- Names ----------------------------------------------------------------------


def _clean_name(raw: Any, fallback: str, used: set[str]) -> str:
    """Turn "Total Sales (₹)" into total_sales, and make sure it is not used twice."""
    ascii_text = unicodedata.normalize("NFKD", str(raw or "")).encode("ascii", "ignore").decode()
    name = re.sub(r"[^a-z0-9]+", "_", ascii_text.lower()).strip("_")[:MAX_NAME_LENGTH].strip("_")
    name = name or fallback
    if name[0].isdigit():
        name = f"n_{name}"
    if name in SQL_WORDS or name.startswith("sqlite"):
        name = f"{name}_value"

    unique, number = name, 2
    while unique in used:
        unique = f"{name}_{number}"
        number += 1
    used.add(unique)
    return unique


# --- Types ----------------------------------------------------------------------


def _build_table(name: str, rows: list[list[Any]]) -> ParsedTable | None:
    if len(rows) < 2:
        return None

    header, *data = rows
    width = max(len(row) for row in rows)
    header = header + [None] * (width - len(header))

    used: set[str] = set()
    columns: list[Column] = []
    converted: list[list[Any]] = []
    uses_rupees = False

    for index, raw_name in enumerate(header):
        values = [row[index] if index < len(row) else None for row in data]
        title = re.sub(r"\s+", " ", str(raw_name or "")).strip()[:80]
        column_type, clean_values, notes = _convert_column(values)

        name_in_sql = _clean_name(title, f"column_{index + 1}", used)
        if title and title.lower() != name_in_sql.replace("_", " "):
            notes.insert(0, f'Called "{title}" in the file')
        columns.append(Column(name_in_sql, column_type, ". ".join(notes) or None))
        converted.append(clean_values)
        if column_type in ("INTEGER", "REAL"):
            uses_rupees |= bool(RUPEES.search(title)) or _has_rupees(values)

    return ParsedTable(name, columns, [list(row) for row in zip(*converted)], uses_rupees)


def _convert_column(values: list[Any]) -> tuple[str, list[Any], list[str]]:
    """Find the one type that fits every value. If none does, the column is text."""
    known = [value for value in values if not _is_missing(value)]
    if known:
        for convert in (_to_numbers, _to_dates):
            result = convert(known)
            if result is not None:
                column_type, converted, notes = result
                remaining = iter(converted)
                return (
                    column_type,
                    [None if _is_missing(value) else next(remaining) for value in values],
                    notes,
                )
    return "TEXT", [None if value in (None, "") else _to_text(value) for value in values], []


def _is_missing(value: Any) -> bool:
    return value is None or (isinstance(value, str) and value.lower() in MISSING)


def _to_numbers(values: list[Any]) -> tuple[str, list[Any], list[str]] | None:
    numbers: list[int | float] = []
    percents = 0
    for value in values:
        if isinstance(value, bool):
            return None
        if isinstance(value, str):
            text = CURRENCY.sub(r"\1", value)
            if text.endswith("%"):
                percents += 1
                text = text[:-1].rstrip()
            if THOUSANDS.fullmatch(text):
                text = text.replace(",", "")
            if not NUMBER.fullmatch(text):
                return None
            # 00123 or a very long number is a code, such as a PIN or account number.
            digits = text.lstrip("-")
            if (len(digits) > 1 and digits[0] == "0" and digits[1] != ".") or len(digits) > 15:
                return None
            value = float(text) if "." in text else int(text)
        if not isinstance(value, (int, float)) or abs(value) > 1e15:
            return None
        numbers.append(value)

    if percents not in (0, len(values)):
        return None  # Mixing 12% and 12 in one column has no clear meaning.
    notes = ["Values are percentages, so 12 means 12%"] if percents else []
    if all(float(number).is_integer() for number in numbers):
        return "INTEGER", [int(number) for number in numbers], notes
    return "REAL", [float(number) for number in numbers], notes


def _to_dates(values: list[Any]) -> tuple[str, list[str], list[str]] | None:
    moments = _parse_dates(values)
    if moments is None:
        return None
    if all(moment.time() == time.min for moment in moments):
        return "DATE", [moment.strftime("%Y-%m-%d") for moment in moments], []
    return "TIMESTAMP", [moment.strftime("%Y-%m-%d %H:%M:%S") for moment in moments], []


def _parse_dates(values: list[Any]) -> list[datetime] | None:
    if all(isinstance(value, date) for value in values):  # Real dates from Excel.
        return [
            value if isinstance(value, datetime) else datetime.combine(value, time.min)
            for value in values
        ]
    if not all(isinstance(value, str) and 6 <= len(value) <= 30 for value in values):
        return None

    for time_format in TIME_FORMATS:
        for date_format in DATE_FORMATS:
            try:
                parsed = [datetime.strptime(value, date_format + time_format) for value in values]
            except ValueError:
                continue
            if all(1900 <= moment.year <= 2200 for moment in parsed):
                return [moment.replace(tzinfo=None) for moment in parsed]
    return None


def _to_text(value: Any) -> str:
    if isinstance(value, datetime) and value.time() == time.min:
        value = value.date()
    return str(value)


def _has_rupees(values: list[Any]) -> bool:
    return any(isinstance(value, str) and RUPEES.search(value) for value in values[:100])
