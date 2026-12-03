"""Saving an accepted file. The caller runs this inside one transaction, so either all of it
is saved or none of it."""

from __future__ import annotations

import uuid
from decimal import Decimal
from pathlib import PurePosixPath

from sqlalchemy import insert, select
from sqlalchemy.orm import Session

from oak_receivables.errors import Conflict
from oak_receivables.models import Bill, Party, Upload
from oak_receivables.schemas.engagements import PeriodTotal, UploadOut
from oak_receivables.services.engagements import get_engagement, periods_of
from oak_receivables.services.template import BILL_SHEET
from oak_receivables.services.workbook import FileRefused, Problem, parse_workbook


def safe_file_name(name: str | None) -> str:
    """The last part of the name only, without control characters. Used as a label; the file
    itself is never written to disk by this module."""
    last = PurePosixPath((name or "").replace("\\", "/")).name
    cleaned = "".join(c for c in last if c.isprintable()).strip()
    return cleaned[:200]


def _year_name(period: str) -> str:
    return "previous" if period == "prior" else "current"


def save_upload(
    session: Session, engagement_id: uuid.UUID, file_name: str | None, data: bytes
) -> UploadOut:
    # The lock stops two uploads for one engagement from both passing the check below.
    get_engagement(session, engagement_id, lock=True)
    if session.scalar(select(Upload.id).where(Upload.engagement_id == engagement_id).limit(1)):
        raise Conflict(
            "This engagement already has uploaded data. Replacing it is not supported yet."
        )
    name = safe_file_name(file_name)
    if not name.casefold().endswith(".xlsx"):
        raise FileRefused([Problem(None, None, None, "Only .xlsx files are accepted.")])
    parsed = parse_workbook(data)

    periods = periods_of(session, engagement_id)
    missing = [
        Problem(
            BILL_SHEET,
            bill.row,
            "Period",
            f"this engagement has no {bill.period} year. Add a {_year_name(bill.period)} "
            f"year-end, or remove the {bill.period} rows from the file",
        )
        for bill in parsed.bills
        if bill.period not in periods
    ]
    if missing:
        raise FileRefused(missing)

    upload = Upload(engagement_id=engagement_id, file_name=name)
    session.add(upload)
    session.flush()

    parties = [
        Party(
            engagement_id=engagement_id,
            code=c.code,
            name=c.name,
            classification=c.classification,
            director_related=c.director_related,
        )
        for c in parsed.customers
    ]
    session.add_all(parties)
    session.flush()
    party_ids = {party.code: party.id for party in parties}

    session.execute(
        insert(Bill),
        [
            {
                "engagement_id": engagement_id,
                "period_id": periods[bill.period].id,
                "upload_id": upload.id,
                "party_code": bill.party_code,
                # Empty when the code is not in the customer list: the bill is still saved.
                "party_id": party_ids.get(bill.party_code),
                "ledger": bill.ledger,
                "bill_number": bill.bill_number,
                "bill_date": bill.bill_date,
                "amount": bill.amount,
                "due_date": bill.due_date,
                "no_due_date_agreed": bill.no_due_date_agreed,
                "transaction_date": bill.transaction_date,
                "current_status": bill.current_status,
                "unbilled": bill.unbilled,
                "disputed": bill.disputed,
                "credit_quality": bill.credit_quality,
                "secured": bill.secured,
                "nature": bill.nature,
                "description": bill.description,
            }
            for bill in parsed.bills
        ],
    )

    totals = [
        PeriodTotal(
            kind=kind,
            bills=len(rows),
            amount=sum((b.amount for b in rows), Decimal("0.00")),
        )
        for kind in ("current", "prior")
        if (rows := [b for b in parsed.bills if b.period == kind])
    ]
    return UploadOut(
        id=upload.id,
        file_name=name,
        bills=len(parsed.bills),
        customers=len(parsed.customers),
        bills_not_in_customer_list=sum(b.party_code not in party_ids for b in parsed.bills),
        undated_bills=sum(b.bill_date is None for b in parsed.bills),
        totals=totals,
    )
