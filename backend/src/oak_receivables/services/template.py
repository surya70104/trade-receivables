"""The blank Excel upload template, version 1: basic columns only (proposal P-08).

The statutory columns are added after a CA approves them (proposal P-17)."""

from __future__ import annotations

from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

BILL_SHEET = "Bills"
CUSTOMER_SHEET = "Customers"
BILL_COLUMNS = ("Period", "Customer code", "Ledger", "Bill number", "Bill date", "Amount")
CUSTOMER_COLUMNS = ("Customer code", "Customer name")

# Rows that get cell formats in the blank template. Rows below them are still read.
FORMATTED_ROWS = 2000
TEXT_FORMAT = "@"
FORMATS = {
    "Customer code": TEXT_FORMAT,
    "Customer name": TEXT_FORMAT,
    "Ledger": TEXT_FORMAT,
    "Bill number": TEXT_FORMAT,
    "Bill date": "DD-MM-YYYY",
    "Amount": "0.00",
}

INSTRUCTIONS = (
    "Fill in the Bills and Customers sheets. Do not rename the sheets or columns, and do not "
    "add columns.",
    "Period: type current or prior.",
    "Customer code: required. Codes must be typed the same way on both sheets; capital and "
    "small letters count as different.",
    "Bill date: an Excel date or YYYY-MM-DD. It may be left blank.",
    "Amount: required, at most 2 decimals. Credit balances are negative.",
    "Ledger and Bill number may be left blank. Customer name is required on the Customers sheet.",
    "No formulas: paste values only. If you paste codes with leading zeros, paste them into "
    "the Text-formatted cells as values.",
    "If any row has an error, the whole file is refused and nothing is saved.",
    "Use made-up or fully anonymised data only: the module has no sign-in yet.",
)


def build_template() -> bytes:
    workbook = Workbook()
    bills = workbook.active
    if bills is None:
        raise RuntimeError("a new workbook has no sheet")
    bills.title = BILL_SHEET
    for sheet, columns in (
        (bills, BILL_COLUMNS),
        (workbook.create_sheet(CUSTOMER_SHEET), CUSTOMER_COLUMNS),
    ):
        sheet.append(list(columns))
        sheet.freeze_panes = "A2"
        for index, name in enumerate(columns, start=1):
            letter = get_column_letter(index)
            sheet.cell(row=1, column=index).font = Font(bold=True)
            sheet.column_dimensions[letter].width = 22
            if name in FORMATS:
                # A column style covers every row without creating thousands of empty cells.
                sheet.column_dimensions[letter].number_format = FORMATS[name]
                for row in range(2, FORMATTED_ROWS + 2):
                    sheet.cell(row=row, column=index).number_format = FORMATS[name]
    choice = DataValidation(type="list", formula1='"current,prior"', allow_blank=True)
    bills.add_data_validation(choice)
    choice.add(f"A2:A{FORMATTED_ROWS + 1}")

    guide = workbook.create_sheet("Instructions")
    guide.column_dimensions["A"].width = 100
    for line in INSTRUCTIONS:
        guide.append([line])
        guide.cell(row=guide.max_row, column=1).alignment = Alignment(wrap_text=True)

    output = BytesIO()
    workbook.save(output)
    return output.getvalue()
