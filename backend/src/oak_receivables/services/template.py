"""The blank Excel upload template, version 2: the basic columns (P-08) and the audit
columns (P-17, provisional until a CA confirms them). Every column must be present. Audit
cells may be left blank, which means "not given"."""

from __future__ import annotations

from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

BILL_SHEET = "Bills"
CUSTOMER_SHEET = "Customers"
BILL_COLUMNS = (
    "Period",
    "Customer code",
    "Ledger",
    "Bill number",
    "Bill date",
    "Amount",
    "Due date",
    "No due date agreed",
    "Transaction date",
    "Current or non-current",
    "Unbilled",
    "Disputed",
    "Credit quality",
    "Secured",
    "Nature",
    "Description",
)
CUSTOMER_COLUMNS = ("Customer code", "Customer name", "Classification", "Director related")

# What the bill is for. "Not trade" is for amounts that are not trade receivables, such as
# interest on a fixed deposit, a loan or a deposit: they are flagged for review (E11).
NATURE = {"goods": "goods", "services": "services", "not trade": "not_trade"}
# Older files without these two columns are still accepted.
OPTIONAL_BILL_COLUMNS = frozenset({"Nature", "Description"})

CURRENT_STATUS = {"current": "current", "non-current": "non_current"}
CREDIT_QUALITY = {
    "good": "good",
    "significant increase in credit risk": "significant_increase",
    "credit impaired": "impaired",
}
CHOICES = {
    "Period": ("current", "prior"),
    "Current or non-current": tuple(CURRENT_STATUS),
    "Credit quality": tuple(CREDIT_QUALITY),
    "No due date agreed": ("Yes", "No"),
    "Unbilled": ("Yes", "No"),
    "Disputed": ("Yes", "No"),
    "Secured": ("Yes", "No"),
    "Director related": ("Yes", "No"),
    "Nature": ("Goods", "Services", "Not trade"),
}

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
    "Due date": "DD-MM-YYYY",
    "Transaction date": "DD-MM-YYYY",
    "Classification": TEXT_FORMAT,
    "Description": TEXT_FORMAT,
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
    "The remaining columns may be left blank. Blank means not given: it is never read as No "
    "or as good.",
    "Due date: the date payment is due under the agreed terms. If no terms were agreed, in "
    "writing or orally, leave it blank, choose Yes in No due date agreed and give the "
    "Transaction date (when the right to payment became unconditional).",
    "Amounts are before any loss allowance. Classification is your own text.",
    "Nature: what the bill is for. Goods (for example machinery), Services (for example tax "
    "audit fees) or Not trade (for example interest on a fixed deposit, a loan or a deposit). "
    "Not trade rows are flagged for review. Description: your own words, for example "
    "Machinery or Tax audit fees. Both may be left blank.",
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
            if name in CHOICES:
                options = ",".join(CHOICES[name])
                choice = DataValidation(type="list", formula1=f'"{options}"', allow_blank=True)
                sheet.add_data_validation(choice)
                choice.add(f"{letter}2:{letter}{FORMATTED_ROWS + 1}")
            if name in FORMATS:
                # A column style covers every row without creating thousands of empty cells.
                sheet.column_dimensions[letter].number_format = FORMATS[name]
                for row in range(2, FORMATTED_ROWS + 2):
                    sheet.cell(row=row, column=index).number_format = FORMATS[name]
    guide = workbook.create_sheet("Instructions")
    guide.column_dimensions["A"].width = 100
    for line in INSTRUCTIONS:
        guide.append([line])
        guide.cell(row=guide.max_row, column=1).alignment = Alignment(wrap_text=True)

    output = BytesIO()
    workbook.save(output)
    return output.getvalue()
