"""Saving and reading responses to exception flags (stage 5D, decision DEC-26).

A response records what the auditor noted. It does not remove the flag and does not change any
amount, check result or Schedule III status. No person's name is recorded with a response: there is
no sign-in."""

from __future__ import annotations

import uuid
from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from oak_receivables.errors import Conflict, NotFound
from oak_receivables.limits import MAX_FLAG_RESPONSES
from oak_receivables.models import Bill, ExceptionResponse
from oak_receivables.schemas.checks import ResponseHistory, ResponseOut, ResponseSave
from oak_receivables.services.engagements import get_engagement


def _out(row: ExceptionResponse) -> ResponseOut:
    return ResponseOut.model_validate(
        {
            "status": row.status,
            "note": row.note,
            "recorded_by": row.recorded_by,
            "created_at": row.created_at,
        }
    )


def _bill_of(session: Session, engagement_id: uuid.UUID, bill_id: uuid.UUID) -> Bill:
    """The bill, only if it belongs to this engagement."""
    get_engagement(session, engagement_id)
    bill = session.scalars(
        select(Bill).where(Bill.id == bill_id, Bill.engagement_id == engagement_id)
    ).one_or_none()
    if bill is None:
        raise NotFound("There is no such bill in this engagement.")
    return bill


def _rows(session: Session, bill_id: uuid.UUID, code: str) -> list[ExceptionResponse]:
    query = (
        select(ExceptionResponse)
        .where(ExceptionResponse.bill_id == bill_id, ExceptionResponse.code == code)
        .order_by(ExceptionResponse.id.desc())
    )
    return list(session.scalars(query))


def latest_for(
    session: Session, bill_ids: Iterable[uuid.UUID]
) -> dict[tuple[uuid.UUID, str], tuple[ResponseOut, int]]:
    """For each (bill, code) with responses: the newest one and how many there are."""
    wanted = list(set(bill_ids))
    if not wanted:
        return {}
    query = (
        select(ExceptionResponse)
        .where(ExceptionResponse.bill_id.in_(wanted))
        .order_by(ExceptionResponse.id)
    )
    found: dict[tuple[uuid.UUID, str], tuple[ResponseOut, int]] = {}
    for row in session.scalars(query):
        key = (row.bill_id, row.code)
        found[key] = (_out(row), found[key][1] + 1 if key in found else 1)
    return found


def save_response(
    session: Session,
    engagement_id: uuid.UUID,
    data: ResponseSave,
    current_codes: set[str],
) -> ResponseHistory:
    """``current_codes`` are the flags the bill has now."""
    # The lock holds this back while the paper is being signed.
    get_engagement(session, engagement_id, lock=True)
    bill = _bill_of(session, engagement_id, data.bill_id)
    if data.code not in current_codes:
        raise Conflict("This bill does not have that flag.")
    if len(_rows(session, bill.id, data.code)) >= MAX_FLAG_RESPONSES:
        raise Conflict(f"This flag has reached {MAX_FLAG_RESPONSES} saved responses.")
    session.add(
        ExceptionResponse(
            bill_id=bill.id,
            code=data.code,
            status=data.status,
            note=data.note,
            recorded_by=data.recorded_by,
        )
    )
    session.flush()
    return history(session, engagement_id, bill.id, data.code)


def history(
    session: Session, engagement_id: uuid.UUID, bill_id: uuid.UUID, code: str
) -> ResponseHistory:
    """Newest first."""
    _bill_of(session, engagement_id, bill_id)
    return ResponseHistory(
        bill_id=bill_id, code=code, responses=[_out(r) for r in _rows(session, bill_id, code)]
    )
