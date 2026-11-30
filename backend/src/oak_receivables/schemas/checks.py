from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel

from oak_receivables.schemas.ageing import PROVISIONAL
from oak_receivables.schemas.engagements import PeriodKind


class ExceptionItem(BaseModel):
    code: str
    title: str
    message: str
    period: PeriodKind
    bill_id: uuid.UUID
    party_code: str
    party_name: str | None
    ledger: str | None
    bill_number: str | None
    bill_date: date | None
    amount: Decimal


class ExceptionPage(BaseModel):
    status: str = PROVISIONAL
    # Flags per code for the chosen years. One bill can have several flags.
    counts: dict[str, int]
    total: int
    limit: int
    offset: int
    exceptions: list[ExceptionItem]


CheckResult = Literal["passed", "failed", "not_checked"]


class Check(BaseModel):
    code: str
    title: str
    result: CheckResult
    expected: Decimal | None = None
    found: Decimal | None = None
    difference: Decimal | None = None
    allowed_difference: Decimal | None = None
    note: str | None = None


class BookComparison(BaseModel):
    book_balance: Decimal | None
    positive_bills: Decimal
    credit_bills: Decimal
    net_of_all_bills: Decimal
    # Always shown when a book balance exists, whether or not the check passes.
    positive_minus_book: Decimal | None
    net_minus_book: Decimal | None


class YearChecks(BaseModel):
    kind: PeriodKind
    reporting_date: date
    bills: int
    checks: list[Check]
    book_comparison: BookComparison


class Checks(BaseModel):
    status: str = PROVISIONAL
    note: str = (
        "Agreement between views shows the module counted the same bills. It does not show "
        "the data or the rules are correct."
    )
    years: list[YearChecks]
