"""Builds made-up Excel files for tests."""

from __future__ import annotations

from datetime import date
from io import BytesIO
from typing import Any

from openpyxl import Workbook

from oak_receivables.services.template import BILL_COLUMNS, CUSTOMER_COLUMNS

BILL: dict[str, Any] = {
    "Period": "current",
    "Customer code": "C001",
    "Ledger": "Sundry Debtors",
    "Bill number": "INV-1",
    "Bill date": date(2025, 4, 15),
    "Amount": 1000.5,
}
CUSTOMER: dict[str, Any] = {"Customer code": "C001", "Customer name": "Made-up Traders"}


def bill(**changes: Any) -> dict[str, Any]:
    """A valid bill row. Use names like Customer_code for columns with spaces."""
    return {**BILL, **{key.replace("_", " "): value for key, value in changes.items()}}


def workbook(
    bills: list[dict[str, Any]] | None = None,
    customers: list[dict[str, Any]] | None = None,
    *,
    bill_columns: tuple[str, ...] = BILL_COLUMNS,
    customer_columns: tuple[str, ...] = CUSTOMER_COLUMNS,
    sheets: tuple[str, str] = ("Bills", "Customers"),
) -> bytes:
    book = Workbook()
    first = book.active
    assert first is not None
    first.title = sheets[0]
    for sheet, columns, rows in (
        (first, bill_columns, [BILL] if bills is None else bills),
        (
            book.create_sheet(sheets[1]),
            customer_columns,
            [CUSTOMER] if customers is None else customers,
        ),
    ):
        sheet.append(list(columns))
        for row in rows:
            sheet.append([row.get(column) for column in columns])
    output = BytesIO()
    book.save(output)
    return output.getvalue()
