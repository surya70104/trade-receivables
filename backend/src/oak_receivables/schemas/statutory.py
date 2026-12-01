from __future__ import annotations

from datetime import date
from decimal import Decimal

from pydantic import BaseModel

from oak_receivables.schemas.ageing import PROVISIONAL, Cell, ColumnOut
from oak_receivables.schemas.engagements import PeriodKind


class StatutoryRow(BaseModel):
    key: str
    label: str
    cells: dict[str, Cell]
    total: Cell


class StatutoryTable(BaseModel):
    key: str
    label: str
    rows: list[StatutoryRow]
    column_totals: dict[str, Cell]
    total: Cell


class ComparisonRow(BaseModel):
    key: str
    label: str
    # As in the tables for disclosure: from the due date, else the transaction date.
    for_disclosure: Cell
    # The same bills counted from the bill date. Not for disclosure.
    from_bill_date: Cell


class StatutoryYear(BaseModel):
    kind: PeriodKind
    reporting_date: date
    tables: list[StatutoryTable]
    total_in_tables: Cell
    # Listed for review; not netted against the tables.
    credit_balances_outside_tables: Cell
    net_of_all_bills: Decimal
    sub_classification: dict[str, Cell]
    director_related: dict[str, Cell]
    information_complete: bool
    disclosure_status: str
    missing_information: list[str]
    bill_date_comparison: list[ComparisonRow]


class StatutoryAgeing(BaseModel):
    status: str = PROVISIONAL
    basis: str = (
        "Schedule III Division II layout. Positive and zero amounts, assumed to be before any "
        "loss allowance. Loss allowance and related disclosures are not calculated."
    )
    columns: list[ColumnOut]
    years: list[StatutoryYear]
