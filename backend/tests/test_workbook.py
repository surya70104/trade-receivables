"""Reading uploaded files. No database."""

from __future__ import annotations

import zipfile
from datetime import date
from decimal import Decimal
from io import BytesIO

import openpyxl.xml
import pytest
from openpyxl import load_workbook

from oak_receivables.services import workbook as reader
from oak_receivables.services.template import (
    BILL_COLUMNS,
    CUSTOMER_COLUMNS,
    OPTIONAL_BILL_COLUMNS,
    build_template,
)
from oak_receivables.services.workbook import FileRefused, parse_workbook
from tests.excel import CUSTOMER, bill, workbook


def problems(data: bytes) -> list[tuple[str | None, int | None, str | None, str]]:
    with pytest.raises(FileRefused) as caught:
        parse_workbook(data)
    return [(p.sheet, p.row, p.column, p.message) for p in caught.value.problems]


def test_the_safe_xml_parser_is_in_use() -> None:
    assert openpyxl.xml.DEFUSEDXML is True


def test_a_valid_file_is_read_exactly() -> None:
    parsed = parse_workbook(workbook())

    assert len(parsed.bills) == len(parsed.customers) == 1
    row = parsed.bills[0]
    assert (row.period, row.party_code, row.bill_number) == ("current", "C001", "INV-1")
    assert (row.bill_date, row.amount) == (date(2025, 4, 15), Decimal("1000.50"))


def test_allowed_gaps_are_kept_for_later_reporting() -> None:
    rows = [
        bill(Bill_date=None, Ledger=None, Bill_number=None),
        bill(Customer_code="UNKNOWN"),
        bill(),
        bill(),
        bill(Period=" PRIOR ", Amount=-25),
    ]

    parsed = parse_workbook(workbook(rows))

    assert len(parsed.bills) == 5
    assert parsed.bills[0].bill_date is None and parsed.bills[0].ledger is None
    assert parsed.bills[1].party_code == "UNKNOWN"
    assert parsed.bills[4].period == "prior"


def test_blank_rows_are_skipped_and_row_numbers_stay_true() -> None:
    data = workbook([bill(), {}, bill(Amount="abc")])

    assert problems(data)[0][:3] == ("Bills", 4, "Amount")


def test_every_bad_row_is_listed() -> None:
    data = workbook(
        [
            bill(Amount=100.255),
            bill(Amount=None),
            bill(Customer_code=None),
            bill(Bill_date="15-04-2025"),
            bill(Period="last year"),
            bill(Period=None),
        ]
    )

    assert [(p[1], p[2]) for p in problems(data)] == [
        (2, "Amount"),
        (3, "Amount"),
        (4, "Customer code"),
        (5, "Bill date"),
        (6, "Period"),
        (7, "Period"),
    ]


def test_error_messages_do_not_repeat_cell_contents() -> None:
    data = workbook([bill(Amount="SECRET-VALUE", Bill_date="PRIVATE")])

    assert "SECRET" not in str(problems(data)) and "PRIVATE" not in str(problems(data))


@pytest.mark.parametrize("column", ["Amount", "Customer code", "Ledger", "Bill date"])
def test_a_formula_is_refused(column: str) -> None:
    data = workbook([{**bill(), column: "=1+1"}])

    assert problems(data) == [("Bills", 2, column, "holds a formula; paste the value instead")]


@pytest.mark.parametrize("missing", [c for c in BILL_COLUMNS if c not in OPTIONAL_BILL_COLUMNS])
def test_a_missing_bill_column_is_refused(missing: str) -> None:
    columns = tuple(c for c in BILL_COLUMNS if c != missing)

    assert ("Bills", 1, missing, "column is missing") in problems(workbook(bill_columns=columns))


def test_an_older_file_without_nature_and_description_is_still_read() -> None:
    columns = tuple(c for c in BILL_COLUMNS if c not in OPTIONAL_BILL_COLUMNS)

    row = parse_workbook(workbook(bill_columns=columns)).bills[0]

    assert (row.nature, row.description) == (None, None)


@pytest.mark.parametrize(
    ("typed", "kept"),
    [("Goods", "goods"), ("services", "services"), (" Not trade ", "not_trade"), (None, None)],
)
def test_the_nature_is_read(typed: str | None, kept: str | None) -> None:
    row = parse_workbook(workbook([bill(Nature=typed, Description="Tax audit fees")])).bills[0]

    assert (row.nature, row.description) == (kept, "Tax audit fees")


def test_an_unknown_nature_is_refused() -> None:
    found = problems(workbook([bill(Nature="Rent")]))

    assert found == [("Bills", 2, "Nature", "must be one of: goods, services, not trade; or blank")]


def test_extra_and_repeated_columns_are_refused() -> None:
    extra = workbook(bill_columns=(*BILL_COLUMNS, "Colour"))
    twice = workbook(customer_columns=(*CUSTOMER_COLUMNS, "Customer code"))

    assert "not a template column" in problems(extra)[0][3]
    assert problems(twice)[0][3] == "appears more than once"


def test_columns_may_be_reordered() -> None:
    parsed = parse_workbook(workbook(bill_columns=tuple(reversed(BILL_COLUMNS))))

    assert parsed.bills[0].amount == Decimal("1000.50")


def test_data_without_a_heading_is_refused() -> None:
    book = load_workbook(BytesIO(workbook()))
    book["Bills"]["Z2"] = "stray"
    output = BytesIO()
    book.save(output)

    assert "no heading" in problems(output.getvalue())[0][3]


def test_a_missing_sheet_is_refused() -> None:
    assert "is missing" in problems(workbook(sheets=("Bills", "Parties")))[0][3]


def test_customers_need_one_complete_row_each() -> None:
    data = workbook(customers=[CUSTOMER, CUSTOMER, {"Customer code": "C002"}])

    assert [(p[1], p[2]) for p in problems(data)] == [(3, "Customer code"), (4, "Customer name")]


def test_a_file_without_bills_is_refused() -> None:
    assert problems(workbook([]))[0][3] == "There are no bill rows."


@pytest.mark.parametrize("data", [b"", b"not a workbook", b"PK\x03\x04broken"])
def test_a_file_that_is_not_a_workbook_is_refused(data: bytes) -> None:
    assert "not a readable" in problems(data)[0][3]


def test_a_zip_that_is_not_a_workbook_is_refused() -> None:
    output = BytesIO()
    with zipfile.ZipFile(output, "w") as package:
        package.writestr("hello.txt", "hi")

    assert "not a readable" in problems(output.getvalue())[0][3]


def test_a_file_that_unpacks_too_large_is_refused() -> None:
    output = BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as package:
        package.writestr("big.bin", b"0" * (reader.MAX_UNPACKED_BYTES + 1))

    assert "too large when unpacked" in problems(output.getvalue())[0][3]


def test_a_file_over_the_size_limit_is_refused() -> None:
    assert "larger than 5 MB" in problems(b"0" * (reader.MAX_FILE_BYTES + 1))[0][3]


def test_unsafe_xml_is_refused() -> None:
    bomb = (
        '<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "aaaaaaaaaa"><!ENTITY b "&a;&a;&a;&a;&a;">]>'
    )
    source = zipfile.ZipFile(BytesIO(workbook()))
    output = BytesIO()
    with zipfile.ZipFile(output, "w") as package:
        for item in source.infolist():
            content = source.read(item.filename)
            if item.filename == "xl/worksheets/sheet1.xml":
                content = (bomb + content.decode().split("?>", 1)[-1]).encode()
            package.writestr(item.filename, content)

    with pytest.raises(FileRefused):
        parse_workbook(output.getvalue())


def test_row_limits(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(reader, "MAX_BILLS", 2)
    assert "more than 2 bill rows" in problems(workbook([bill(), bill(), bill()]))[0][3]

    monkeypatch.setattr(reader, "MAX_SHEET_ROWS", 3)
    assert "more than 3 rows" in problems(workbook([{}, {}, {}, bill()]))[0][3]


def test_only_the_first_200_problems_are_listed() -> None:
    with pytest.raises(FileRefused) as caught:
        parse_workbook(workbook([bill(Amount="x")] * 250))

    assert (caught.value.total, len(caught.value.problems)) == (250, 200)


def test_the_template_can_be_filled_in_and_read_back() -> None:
    book = load_workbook(BytesIO(build_template()))
    assert book.sheetnames == ["Bills", "Customers", "Instructions"]
    assert tuple(c.value for c in book["Bills"][1]) == BILL_COLUMNS
    assert book["Bills"]["B2"].number_format == "@"
    for column, value in enumerate(bill(Customer_code="007").values(), start=1):
        book["Bills"].cell(row=2, column=column, value=value)
    book["Customers"].cell(row=2, column=1, value="007")
    book["Customers"].cell(row=2, column=2, value="Made-up Traders")
    output = BytesIO()
    book.save(output)

    parsed = parse_workbook(output.getvalue())

    assert parsed.bills[0].party_code == "007" == parsed.customers[0].code


def test_the_blank_template_has_no_bills() -> None:
    assert problems(build_template())[0][3] == "There are no bill rows."
