from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictStr,
    StringConstraints,
    field_validator,
)

from oak_receivables.schemas.ageing import PROVISIONAL
from oak_receivables.schemas.engagements import PeriodKind
from oak_receivables.schemas.names import RecorderName
from oak_receivables.services.values import read_amount

ResponseStatus = Literal["follow_up", "reviewed"]
Note = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class ResponseSave(BaseModel):
    model_config = ConfigDict(extra="forbid")

    bill_id: uuid.UUID
    code: str = Field(pattern=r"^E(0[1-8]|11)$")
    status: ResponseStatus
    note: Note
    recorded_by: RecorderName

    @field_validator("note", "recorded_by")
    @classmethod
    def _storable(cls, value: str) -> str:
        if "\x00" in value:
            raise ValueError("contains a character that cannot be stored")
        return value


class ResponseOut(BaseModel):
    status: ResponseStatus
    note: str
    recorded_by: str | None = None
    created_at: datetime


class ResponseHistory(BaseModel):
    bill_id: uuid.UUID
    code: str
    # Newest first; the first one is the current response.
    responses: list[ResponseOut]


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
    # "information": worth knowing, and not an unfinished item when unanswered.
    severity: Literal["attention", "information"] = "attention"
    # None means no response yet.
    response: ResponseOut | None = None
    response_count: int = 0


class OtherException(BaseModel):
    """An exception that is not about one bill (E09, E10)."""

    code: str
    title: str
    message: str
    period: PeriodKind
    party_code: str | None
    party_name: str | None
    # The customer's figure or the positive bills, minus the books.
    difference: Decimal
    explained: bool


class ExceptionPage(BaseModel):
    status: str = PROVISIONAL
    # Flags per code for the chosen years. One bill can have several flags.
    counts: dict[str, int]
    total: int
    limit: int
    offset: int
    exceptions: list[ExceptionItem]
    # All of them for the chosen years and type; not paged, not counted in total.
    other_exceptions: list[OtherException] = []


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


class ReasonSave(BaseModel):
    """A reason for the difference, and the two amounts the person was looking at."""

    model_config = ConfigDict(extra="forbid")

    book_amount: StrictStr
    positive_bills: StrictStr
    reason: Note
    recorded_by: RecorderName

    @field_validator("reason", "recorded_by")
    @classmethod
    def _storable(cls, value: str) -> str:
        if "\x00" in value:
            raise ValueError("contains a character that cannot be stored")
        return value

    @field_validator("book_amount", "positive_bills")
    @classmethod
    def _exact(cls, value: str) -> str:
        read_amount(value)
        return value


class ReasonOut(BaseModel):
    reason: str
    recorded_by: str
    book_amount: Decimal
    positive_bills: Decimal
    difference: Decimal
    recorded_at: datetime
    # True for the newest reason given for the amounts as they are now.
    applies: bool


class BookComparison(BaseModel):
    book_balance: Decimal | None
    positive_bills: Decimal
    credit_bills: Decimal
    net_of_all_bills: Decimal
    # Always shown when a book balance exists, whether or not the check passes.
    positive_minus_book: Decimal | None
    net_minus_book: Decimal | None
    # True when there is a difference and a recorded reason still applies to it.
    explained: bool = False
    # Newest first.
    reasons: list[ReasonOut] = []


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
