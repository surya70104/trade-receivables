"""Loss allowance, related-party and director-interest records (Schedule III Division II).
Money travels as text. The app records and shows these; it calculates no loss allowance."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    StrictBool,
    StrictStr,
    StringConstraints,
    field_validator,
    model_validator,
)

from oak_receivables.schemas.checks import Note
from oak_receivables.schemas.engagements import Label, PeriodKind
from oak_receivables.schemas.names import RecorderName
from oak_receivables.services.values import read_amount

RelatedCategory = Literal[
    "holding",
    "subsidiary",
    "associate",
    "joint_venture",
    "key_management_personnel",
    "other",
]
Remark = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]
NOTE = (
    "Entered by the auditor from management's own working and records. The app calculates no "
    "loss allowance and decides no related-party or director matter. Provisional."
)


class LossAllowanceSave(BaseModel):
    model_config = ConfigDict(extra="forbid")

    year: PeriodKind
    # Text only, so paise cannot be lost.
    amount: StrictStr
    # Where it comes from, for example a reference to management's working.
    basis: Note
    recorded_by: RecorderName

    @field_validator("amount")
    @classmethod
    def _exact(cls, value: str) -> str:
        if read_amount(value) < 0:
            raise ValueError("the loss allowance cannot be negative")
        return value

    @field_validator("basis", "recorded_by")
    @classmethod
    def _storable(cls, value: str) -> str:
        if "\x00" in value:
            raise ValueError("contains a character that cannot be stored")
        return value

    def decimal(self) -> Decimal:
        return read_amount(self.amount)


class PartyDisclosureSave(BaseModel):
    model_config = ConfigDict(extra="forbid")

    party_code: Label
    related_party: StrictBool
    related_category: RelatedCategory | None = None
    # A director or officer, or a firm or private company in which a director is interested.
    director_interest: StrictBool
    note: Remark = ""
    recorded_by: RecorderName

    @field_validator("note", "recorded_by")
    @classmethod
    def _storable(cls, value: str) -> str:
        if "\x00" in value:
            raise ValueError("contains a character that cannot be stored")
        return value

    @model_validator(mode="after")
    def _category_fits(self) -> PartyDisclosureSave:
        if self.related_party and self.related_category is None:
            raise ValueError("choose the kind of related party")
        if not self.related_party and self.related_category is not None:
            raise ValueError("a kind of related party goes only with a related party")
        return self


class AllowanceOut(BaseModel):
    amount: Decimal
    basis: str
    recorded_by: str
    recorded_at: datetime


class DisclosureYear(BaseModel):
    kind: PeriodKind
    reporting_date: date
    # Positive and zero bills: what the Schedule III tables hold.
    gross_receivables: Decimal
    credit_balances: Decimal
    # The newest entry, if any.
    allowance: AllowanceOut | None
    # Gross receivables minus the allowance entered. Plain subtraction, for display.
    after_allowance: Decimal | None
    # Newest first.
    history: list[AllowanceOut]


class PartyRecordOut(BaseModel):
    related_party: bool
    related_category: RelatedCategory | None
    director_interest: bool
    note: str
    recorded_by: str
    recorded_at: datetime


class DisclosureCustomer(BaseModel):
    party_code: str
    party_name: str | None
    in_customer_list: bool
    # The "Director related" answer in the uploaded customer list.
    uploaded_director_flag: Literal["yes", "no", "not_given"]
    # The customer's net total of the current year's bills.
    net: Decimal
    record: PartyRecordOut | None


class DisclosureTotals(BaseModel):
    related_party_net: Decimal
    director_interest_net: Decimal
    by_category: dict[str, Decimal]
    customers_without_record: int


class Disclosures(BaseModel):
    note: str = NOTE
    years: list[DisclosureYear]
    customers: list[DisclosureCustomer]
    totals: DisclosureTotals
