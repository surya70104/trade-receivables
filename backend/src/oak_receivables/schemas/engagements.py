"""Requests and responses for engagements, uploads and bills. Money travels as text, such as
"1234.50", so no program in between can round it."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictStr,
    StringConstraints,
    field_validator,
    model_validator,
)

from oak_receivables.schemas.names import RecorderName
from oak_receivables.services.values import FIRST_YEAR, LAST_YEAR, read_amount

PeriodKind = Literal["current", "prior"]
Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Address = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
# Only audits in which trade receivables are examined. "stock" is the stock and book-debts audit.
AuditType = Literal["statutory", "tax", "internal", "stock"]


def one_year_before(day: date) -> date:
    """The same calendar day a year earlier (29 February becomes 28 February)."""
    try:
        return day.replace(year=day.year - 1)
    except ValueError:
        return day.replace(year=day.year - 1, day=28)


class EngagementCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reference: Label
    client_name: Label
    current_reporting_date: date = Field(examples=["2026-03-31"])
    prior_reporting_date: date | None = Field(default=None, examples=["2025-03-31"])
    # Asked for on the screen. Optional here, so older callers still work.
    client_address: Address | None = None
    audit_type: AuditType | None = None

    @field_validator("reference", "client_name", "client_address")
    @classmethod
    def _storable(cls, value: str | None) -> str | None:
        if value is not None and "\x00" in value:
            raise ValueError("contains a character that cannot be stored")
        return value

    @field_validator("current_reporting_date", "prior_reporting_date")
    @classmethod
    def _sensible_year(cls, value: date | None) -> date | None:
        if value is not None and not FIRST_YEAR <= value.year <= LAST_YEAR:
            raise ValueError(f"the year must be from {FIRST_YEAR} to {LAST_YEAR}")
        if value is not None and value > date.today():
            raise ValueError("a year-end that has not happened yet cannot be used")
        return value

    @model_validator(mode="after")
    def _prior_is_earlier(self) -> EngagementCreate:
        if self.prior_reporting_date is None:
            return self
        if self.prior_reporting_date >= self.current_reporting_date:
            raise ValueError("the prior year must end before the current year")
        if self.prior_reporting_date > one_year_before(self.current_reporting_date):
            raise ValueError(
                "the previous year-end must be at least one year before the current year-end"
            )
        return self


class BookBalanceSet(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Text only: a JSON number could already have lost paise.
    amount: StrictStr = Field(examples=["150000.00"])
    recorded_by: RecorderName

    @field_validator("amount")
    @classmethod
    def _exact(cls, value: str) -> str:
        read_amount(value)
        return value

    def decimal(self) -> Decimal:
        return read_amount(self.amount)


class PeriodOut(BaseModel):
    kind: PeriodKind
    reporting_date: date
    book_balance: Decimal | None


class EngagementOut(BaseModel):
    id: uuid.UUID
    reference: str
    client_name: str
    client_address: str | None = None
    audit_type: AuditType | None = None
    periods: list[PeriodOut]


class EngagementDetail(EngagementOut):
    """One engagement as the screen opens it. ``locked`` is kept out of EngagementOut
    because the paper holds that, and the paper must not change when it is locked."""

    locked: bool = False
    # The name of the saved bills file, or None. The screen then shows it, not the upload box.
    uploaded_file_name: str | None = None


class PeriodTotal(BaseModel):
    kind: PeriodKind
    bills: int
    amount: Decimal


class UploadOut(BaseModel):
    id: uuid.UUID
    file_name: str
    bills: int
    customers: int
    bills_not_in_customer_list: int
    undated_bills: int
    totals: list[PeriodTotal]


class BillOut(BaseModel):
    id: uuid.UUID
    party_code: str
    party_name: str | None
    in_customer_list: bool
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


class BillPage(BaseModel):
    total: int
    limit: int
    offset: int
    bills: list[BillOut]
