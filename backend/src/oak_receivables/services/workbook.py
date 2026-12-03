"""Reading an uploaded Excel file. Pure: no database. The file is either read completely or
refused with a list of problems (decision DEC-15).

Formulas are never calculated. A cell holding one is refused."""

from __future__ import annotations

import zipfile
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from io import BytesIO
from typing import Any, TypeVar

from openpyxl import load_workbook

from oak_receivables.services.template import (
    BILL_COLUMNS,
    BILL_SHEET,
    CREDIT_QUALITY,
    CURRENT_STATUS,
    CUSTOMER_COLUMNS,
    CUSTOMER_SHEET,
    NATURE,
    OPTIONAL_BILL_COLUMNS,
)
from oak_receivables.services.values import (
    ValueRefused,
    is_blank,
    read_amount,
    read_choice,
    read_date,
    read_text,
    read_yes_no,
)

MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_UNPACKED_BYTES = 50 * 1024 * 1024
MAX_PARTS = 500
MAX_BILLS = 20_000
MAX_CUSTOMERS = 20_000
# Includes blank rows, so a sheet stretched to a million empty rows is refused quickly.
MAX_SHEET_ROWS = 50_000
MAX_COLUMNS = 50
MAX_LISTED_PROBLEMS = 200

T = TypeVar("T")


@dataclass(frozen=True)
class Problem:
    sheet: str | None
    row: int | None
    column: str | None
    message: str


class FileRefused(Exception):
    def __init__(self, problems: list[Problem]) -> None:
        super().__init__(f"the file has {len(problems)} problem(s)")
        self.total = len(problems)
        self.problems = problems[:MAX_LISTED_PROBLEMS]


@dataclass(frozen=True)
class BillRow:
    row: int
    period: str
    party_code: str
    ledger: str | None
    bill_number: str | None
    bill_date: date | None
    amount: Decimal
    due_date: date | None
    no_due_date_agreed: bool | None
    transaction_date: date | None
    current_status: str | None
    unbilled: bool | None
    disputed: bool | None
    credit_quality: str | None
    secured: bool | None
    nature: str | None = None
    description: str | None = None


@dataclass(frozen=True)
class CustomerRow:
    code: str
    name: str
    classification: str | None
    director_related: bool | None


@dataclass(frozen=True)
class ParsedFile:
    bills: list[BillRow]
    customers: list[CustomerRow]


def _refuse(message: str, sheet: str | None = None) -> FileRefused:
    return FileRefused([Problem(sheet, None, None, message)])


def _check_package(data: bytes) -> None:
    """An .xlsx file is a zip package. Check its size before anything unpacks it."""
    if len(data) > MAX_FILE_BYTES:
        raise _refuse(f"The file is larger than {MAX_FILE_BYTES // (1024 * 1024)} MB.")
    try:
        with zipfile.ZipFile(BytesIO(data)) as package:
            parts = package.infolist()
    except (zipfile.BadZipFile, OSError, ValueError, NotImplementedError):
        raise _refuse("The file is not a readable .xlsx workbook.") from None
    if len(parts) > MAX_PARTS or sum(p.file_size for p in parts) > MAX_UNPACKED_BYTES:
        raise _refuse("The workbook is too large when unpacked.")
    if any(p.flag_bits & 0x1 for p in parts):
        raise _refuse("Password-protected files cannot be read.")


@contextmanager
def _opened(data: bytes) -> Iterator[Any]:
    try:
        # data_only=False keeps formulas visible as formulas, so they can be refused.
        workbook = load_workbook(BytesIO(data), read_only=True, data_only=False)
    except Exception:  # openpyxl raises many kinds of error for a damaged file
        raise _refuse("The file is not a readable .xlsx workbook.") from None
    try:
        yield workbook
    finally:
        workbook.close()


def _rows(sheet: Any, name: str) -> Iterator[tuple[int, list[Any]]]:
    """(row number, cells) for every row, trusting the cells rather than the size the file
    claims."""
    sheet.reset_dimensions()
    try:
        for number, cells in enumerate(sheet.iter_rows(), start=1):
            if number > MAX_SHEET_ROWS:
                raise _refuse(f"The sheet has more than {MAX_SHEET_ROWS} rows.", name)
            if len(cells) > MAX_COLUMNS:
                raise _refuse(f"The sheet has more than {MAX_COLUMNS} columns.", name)
            yield number, list(cells)
    except FileRefused:
        raise
    except Exception:  # damaged or unsafe XML is found only while reading
        raise _refuse("The sheet cannot be read.", name) from None


def _table(
    workbook: Any, name: str, columns: tuple[str, ...], problems: list[Problem]
) -> Iterator[tuple[int, dict[str, Any]]]:
    """Data rows as {column name: value}. Columns may be in any order."""
    if name not in workbook.sheetnames:
        problems.append(Problem(name, None, None, f"The sheet '{name}' is missing."))
        return
    rows = _rows(workbook[name], name)
    header = next(rows, None)
    wanted = {c.casefold(): c for c in columns}
    positions: dict[int, str] = {}
    before = len(problems)
    for index, cell in enumerate(header[1] if header else []):
        if is_blank(cell.value):
            continue
        found = wanted.get(str(cell.value).strip().casefold())
        if found is None:
            problems.append(Problem(name, 1, None, f"Column {index + 1} is not a template column."))
        elif found in positions.values():
            problems.append(Problem(name, 1, found, "appears more than once"))
        else:
            positions[index] = found
    for column in columns:
        if column not in positions.values() and column not in OPTIONAL_BILL_COLUMNS:
            problems.append(Problem(name, 1, column, "column is missing"))
    if len(problems) > before:
        return

    for number, cells in rows:
        filled = [(i, c) for i, c in enumerate(cells) if not is_blank(c.value)]
        if not filled:
            continue
        values: dict[str, Any] = {column: None for column in columns}
        bad = False
        for index, cell in filled:
            heading = positions.get(index)
            if heading is None:
                problems.append(
                    Problem(name, number, None, f"Column {index + 1} has data but no heading.")
                )
                bad = True
            elif cell.data_type == "f":
                problems.append(
                    Problem(name, number, heading, "holds a formula; paste the value instead")
                )
                bad = True
            elif cell.data_type == "e":
                problems.append(Problem(name, number, heading, "holds an Excel error"))
                bad = True
            else:
                values[heading] = cell.value
        if not bad:
            yield number, values


class _Reader:
    """Reads the cells of one row, noting every problem instead of stopping at the first."""

    def __init__(self, sheet: str, row: int, values: dict[str, Any], problems: list[Problem]):
        self.sheet, self.row, self.values, self.problems = sheet, row, values, problems
        self.ok = True

    def fail(self, column: str, message: str) -> None:
        self.ok = False
        self.problems.append(Problem(self.sheet, self.row, column, message))

    def read(self, column: str, reader: Callable[[object], T]) -> T | None:
        try:
            return reader(self.values[column])
        except ValueRefused as error:
            self.fail(column, str(error))
            return None

    def text(self, column: str, *, required: bool = False) -> str | None:
        try:
            value = read_text(self.values[column])
        except ValueRefused as error:
            self.fail(column, str(error))
            return None
        if required and value is None:
            self.fail(column, "is missing")
        return value


def _read_bills(workbook: Any, problems: list[Problem]) -> list[BillRow]:
    bills: list[BillRow] = []
    seen = 0
    for number, values in _table(workbook, BILL_SHEET, BILL_COLUMNS, problems):
        seen += 1
        if seen > MAX_BILLS:
            raise _refuse(f"There are more than {MAX_BILLS} bill rows.", BILL_SHEET)
        reader = _Reader(BILL_SHEET, number, values, problems)
        period = (reader.text("Period", required=True) or "").casefold()
        if period and period not in ("current", "prior"):
            reader.fail("Period", "must be current or prior")
        code = reader.text("Customer code", required=True)
        ledger = reader.text("Ledger")
        bill_number = reader.text("Bill number")
        bill_date: date | None = None
        amount = Decimal(0)
        try:
            bill_date = read_date(values["Bill date"])
        except ValueRefused as error:
            reader.fail("Bill date", str(error))
        try:
            amount = read_amount(values["Amount"])
        except ValueRefused as error:
            reader.fail("Amount", str(error))
        row = BillRow(
            row=number,
            period=period,
            party_code=code or "",
            ledger=ledger,
            bill_number=bill_number,
            bill_date=bill_date,
            amount=amount,
            due_date=reader.read("Due date", read_date),
            no_due_date_agreed=reader.read("No due date agreed", read_yes_no),
            transaction_date=reader.read("Transaction date", read_date),
            current_status=reader.read(
                "Current or non-current", lambda v: read_choice(v, CURRENT_STATUS)
            ),
            unbilled=reader.read("Unbilled", read_yes_no),
            disputed=reader.read("Disputed", read_yes_no),
            credit_quality=reader.read("Credit quality", lambda v: read_choice(v, CREDIT_QUALITY)),
            secured=reader.read("Secured", read_yes_no),
            nature=reader.read("Nature", lambda v: read_choice(v, NATURE)),
            description=reader.text("Description"),
        )
        if reader.ok and code is not None:
            bills.append(row)
    return bills


def _read_customers(workbook: Any, problems: list[Problem]) -> list[CustomerRow]:
    customers: dict[str, CustomerRow] = {}
    seen = 0
    for number, values in _table(workbook, CUSTOMER_SHEET, CUSTOMER_COLUMNS, problems):
        seen += 1
        if seen > MAX_CUSTOMERS:
            raise _refuse(f"There are more than {MAX_CUSTOMERS} customer rows.", CUSTOMER_SHEET)
        reader = _Reader(CUSTOMER_SHEET, number, values, problems)
        code = reader.text("Customer code", required=True)
        name = reader.text("Customer name", required=True)
        classification = reader.text("Classification")
        director_related = reader.read("Director related", read_yes_no)
        if code is not None and code in customers:
            reader.fail("Customer code", "is repeated; each customer needs one row")
        if reader.ok and code is not None and name is not None:
            customers[code] = CustomerRow(code, name, classification, director_related)
    return list(customers.values())


def parse_workbook(data: bytes) -> ParsedFile:
    _check_package(data)
    problems: list[Problem] = []
    with _opened(data) as workbook:
        bills = _read_bills(workbook, problems)
        customers = _read_customers(workbook, problems)
    if not problems and not bills:
        problems.append(Problem(BILL_SHEET, None, None, "There are no bill rows."))
    if problems:
        raise FileRefused(problems)
    return ParsedFile(bills, customers)
