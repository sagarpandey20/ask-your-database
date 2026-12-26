"""Tests for reading CSV and Excel files. They need no database."""

import io
import zipfile
from datetime import datetime

import pytest
from openpyxl import Workbook

from app.file_reader import MAX_COLUMNS, MAX_FILE_BYTES, MAX_ROWS, FileError, read_file


def read_csv(text: str, name: str = "sales.csv"):
    [table] = read_file(name, text.encode())
    return table


def convert(*values: str):
    """Read one column and return its type and values."""
    table = read_csv("value,other\n" + "".join(f'"{value}",x\n' for value in values))
    return table.columns[0].type, [row[0] for row in table.rows]


def make_excel(**sheets: list[list]) -> bytes:
    workbook = Workbook()
    workbook.remove(workbook.active)
    for name, rows in sheets.items():
        sheet = workbook.create_sheet(name)
        for row in rows:
            sheet.append(row)
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def test_csv_becomes_a_table() -> None:
    table = read_csv("City,Total Sales\nPune,1200\nDelhi,950.5\n", "My Sales 2026.csv")
    assert table.name == "my_sales_2026"
    assert [(c.name, c.type) for c in table.columns] == [("city", "TEXT"), ("total_sales", "REAL")]
    assert table.rows == [["Pune", 1200.0], ["Delhi", 950.5]]


@pytest.mark.parametrize("separator", [",", ";", "\t", "|"])
def test_separator_is_found(separator: str) -> None:
    table = read_csv(f"city{separator}sales\nPune{separator}5\n")
    assert table.rows == [["Pune", 5]]


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "utf-16"])
def test_common_encodings_are_understood(encoding: str) -> None:
    [table] = read_file("a.csv", "city,sales\nपुणे,5\n".encode(encoding))
    assert table.columns[0].name == "city"
    assert table.rows == [["पुणे", 5]]


@pytest.mark.parametrize(
    ("values", "column_type", "expected"),
    [
        (["1", "2"], "INTEGER", [1, 2]),
        (["1.5", "-2"], "REAL", [1.5, -2.0]),
        (["₹1,20,000", "₹950.50"], "REAL", [120000.0, 950.5]),
        (["$1,234,567", "$5"], "INTEGER", [1234567, 5]),
        (["Rs. 500", "Rs 20"], "INTEGER", [500, 20]),
        (["12%", "7.5%"], "REAL", [12.0, 7.5]),
        (["5", "", "N/A"], "INTEGER", [5, None, None]),
        (["00123", "00456"], "TEXT", ["00123", "00456"]),  # Codes keep their zeros.
        (["9876543210123456", "1"], "TEXT", ["9876543210123456", "1"]),
        (["5", "unknown"], "TEXT", ["5", "unknown"]),
        (["2026-12-26", "2026-01-05"], "DATE", ["2026-12-26", "2026-01-05"]),
        (["26/12/2026", "05/01/2026"], "DATE", ["2026-12-26", "2026-01-05"]),
        (["12/26/2026", "01/05/2026"], "DATE", ["2026-12-26", "2026-01-05"]),
        (["26 Dec 2026", "5 Jan 2026"], "DATE", ["2026-12-26", "2026-01-05"]),
        (["2026-12-26 14:30", "2026-12-27 00:00"], "TIMESTAMP",
         ["2026-12-26 14:30:00", "2026-12-27 00:00:00"]),
    ],
)
def test_types_are_found(values: list[str], column_type: str, expected: list) -> None:
    assert convert(*values) == (column_type, expected)


def test_rupees_are_noticed() -> None:
    assert read_csv("price,x\n₹50,a\n").uses_rupees
    assert read_csv("Price (INR),x\n50,a\n").uses_rupees
    assert not read_csv("price,x\n$50,a\n").uses_rupees
    assert not read_csv("orders,x\n50,a\n").uses_rupees


def test_difficult_column_names_become_safe() -> None:
    table = read_csv('Order,"a""; DROP TABLE x;--",,Sales,sales,2026,शहर\n1,2,3,4,5,6,7\n')
    assert [column.name for column in table.columns] == [
        "order_value", "a_drop_table_x", "column_3", "sales", "sales_2", "n_2026", "column_7",
    ]
    assert table.columns[6].description == 'Called "शहर" in the file'


def test_short_and_empty_rows_are_accepted() -> None:
    table = read_csv("\n\na,b,c\n1,2\n\n4,5,6\n")
    assert table.rows == [[1, 2, None], [4, 5, 6]]


def test_each_excel_sheet_becomes_a_table() -> None:
    content = make_excel(
        Orders=[["Date", "Amount"], [datetime(2026, 12, 26), 50.5], [datetime(2026, 12, 27), 20]],
        Customers=[["Name"], ["Asha"]],
        Empty=[],
    )
    orders, customers = read_file("shop.xlsx", content)
    assert (orders.name, customers.name) == ("orders", "customers")
    assert [column.type for column in orders.columns] == ["DATE", "REAL"]
    assert orders.rows[0] == ["2026-12-26", 50.5]


def test_single_sheet_is_named_after_the_file() -> None:
    [table] = read_file("Staff List.xlsx", make_excel(Sheet1=[["Name"], ["Asha"]]))
    assert table.name == "staff_list"


@pytest.mark.parametrize(
    ("name", "content", "message"),
    [
        ("a.csv", b"", "empty"),
        ("a.csv", b"only,names\n", "at least one row"),
        ("a.csv", b"a,b\n\0\0,1\n", "does not look like"),
        ("a.pdf", b"%PDF", "CSV or Excel"),
        ("a.xls", b"old", "Old .xls"),
        ("a.xlsx", b"not a zip", "could not be read"),
        ("a.csv", b"x" * (MAX_FILE_BYTES + 1), "too large"),
        ("a.csv", b"a\n" + b"1\n" * (MAX_ROWS + 1), "more than 50,000 rows"),
        ("a.csv", b",".join([b"a"] * (MAX_COLUMNS + 1)) + b"\n1\n", "more than 50 columns"),
        ("a.xlsx", make_excel(**{f"S{n}": [["a"], [1]] for n in range(6)}), "6 sheets"),
    ],
)
def test_unusable_file_gives_a_clear_message(name: str, content: bytes, message: str) -> None:
    with pytest.raises(FileError, match=message):
        read_file(name, content)


def test_exact_row_limit_is_accepted() -> None:
    assert len(read_csv("a\n" + "1\n" * MAX_ROWS).rows) == MAX_ROWS


def test_zip_bomb_is_refused() -> None:
    """41 MB of zeros fits in a zip of about 40 KB."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("xl/worksheets/sheet1.xml", b"0" * (41 * 1024 * 1024))
    assert len(buffer.getvalue()) < 100_000
    with pytest.raises(FileError, match="too much data"):
        read_file("bomb.xlsx", buffer.getvalue())
