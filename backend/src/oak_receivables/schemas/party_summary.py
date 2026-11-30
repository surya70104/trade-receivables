"""The customer summary. Money and percentages travel as text so nothing rounds them."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from pydantic import BaseModel

from oak_receivables.schemas.engagements import PeriodKind


class Totals(BaseModel):
    bills: int
    positive: Decimal
    credit: Decimal
    net: Decimal


class CustomerAmounts(Totals):
    # None when the net total is zero or negative.
    share_percent: Decimal | None


class YearTotals(Totals):
    # What the shares are measured against: the sum of the positive customer net totals.
    positive_net_total: Decimal


class YearSummary(BaseModel):
    kind: PeriodKind
    reporting_date: date
    totals: YearTotals


class CustomerSummary(BaseModel):
    party_code: str
    party_name: str | None
    in_customer_list: bool
    current: CustomerAmounts
    # None when the engagement has no prior year.
    prior: CustomerAmounts | None


class PartySummary(BaseModel):
    total_customers: int
    limit: int
    offset: int
    share_rule_status: str
    years: list[YearSummary]
    customers: list[CustomerSummary]
