"""Ageing, settings, exception and check responses. Money travels as text."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, StrictInt, StrictStr, field_validator

from oak_receivables.schemas.engagements import PeriodKind
from oak_receivables.schemas.names import RecorderName
from oak_receivables.services.operational import check_day_limits
from oak_receivables.services.values import read_amount

PROVISIONAL = "Provisional: not confirmed by a CA. Use only made-up or fully anonymised data."


class ColumnOut(BaseModel):
    key: str
    label: str


class Cell(BaseModel):
    bills: int
    amount: Decimal


class SettingsOut(BaseModel):
    status: str = PROVISIONAL
    operational_day_limits: list[int]
    book_tolerance: Decimal
    book_tolerance_is_standard: bool


class SettingsIn(BaseModel):
    """Replaces both settings. Leave one out to put it back to its default."""

    model_config = ConfigDict(extra="forbid")

    operational_day_limits: list[StrictInt] | None = Field(
        default=None, examples=[[30, 60, 90, 180, 365]]
    )
    book_tolerance: StrictStr | None = Field(default=None, examples=["0.00"])
    recorded_by: RecorderName

    @field_validator("operational_day_limits")
    @classmethod
    def _limits(cls, value: list[int] | None) -> list[int] | None:
        if value is not None:
            check_day_limits(value)
        return value

    @field_validator("book_tolerance")
    @classmethod
    def _tolerance(cls, value: str | None) -> str | None:
        if value is not None and read_amount(value) < 0:
            raise ValueError("the allowed difference cannot be negative")
        return value

    def tolerance(self) -> Decimal | None:
        return None if self.book_tolerance is None else read_amount(self.book_tolerance)


class CustomerAgeing(BaseModel):
    party_code: str
    party_name: str | None
    in_customer_list: bool
    cells: dict[str, Cell]
    total: Cell


class OperationalYear(BaseModel):
    kind: PeriodKind
    reporting_date: date
    totals: dict[str, Cell]
    total: Cell
    total_customers: int
    customers: list[CustomerAgeing]


class OperationalAgeing(BaseModel):
    status: str = PROVISIONAL
    basis: str = "Days from the bill date. This is not the Schedule III ageing."
    columns: list[ColumnOut]
    limit: int
    offset: int
    years: list[OperationalYear]
