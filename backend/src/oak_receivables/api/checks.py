"""Exception, response and tie-out check routes. The flags and checks are provisional."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Query

from oak_receivables.api.ageing import Limit, Offset
from oak_receivables.api.deps import SessionDep
from oak_receivables.schemas.checks import (
    Checks,
    ExceptionPage,
    ReasonSave,
    ResponseHistory,
    ResponseSave,
)
from oak_receivables.schemas.engagements import PeriodKind
from oak_receivables.services.checks import tie_out_checks
from oak_receivables.services.exception_responses import history, save_response
from oak_receivables.services.exceptions import codes_of_bill, exception_page
from oak_receivables.services.other_exceptions import OTHER_TITLES, other_exceptions
from oak_receivables.services.reconciliation import save_reason

router = APIRouter()


@router.get("/engagements/{engagement_id}/exceptions")
def get_exceptions(
    engagement_id: uuid.UUID,
    session: SessionDep,
    period: PeriodKind | None = None,
    code: Annotated[str | None, Query(pattern=r"^E(0[1-9]|1[01])$")] = None,
    limit: Limit = 100,
    offset: Offset = 0,
) -> ExceptionPage:
    page = exception_page(session, engagement_id, period, code, limit, offset)
    others = [
        item
        for item in other_exceptions(session, engagement_id)
        if period is None or item.period == period
    ]
    for other in OTHER_TITLES:
        page.counts[other] = sum(1 for item in others if item.code == other)
    page.other_exceptions = [i for i in others if code is None or i.code == code]
    return page


@router.post("/engagements/{engagement_id}/exception-responses", status_code=201)
def add_exception_response(
    engagement_id: uuid.UUID, data: ResponseSave, session: SessionDep
) -> ResponseHistory:
    codes = codes_of_bill(session, engagement_id, data.bill_id)
    out = save_response(session, engagement_id, data, codes)
    session.commit()
    return out


@router.get("/engagements/{engagement_id}/exception-responses")
def get_exception_responses(
    engagement_id: uuid.UUID,
    session: SessionDep,
    bill_id: uuid.UUID,
    code: Annotated[str, Query(pattern=r"^E(0[1-8]|11)$")],
) -> ResponseHistory:
    return history(session, engagement_id, bill_id, code)


@router.post("/engagements/{engagement_id}/periods/{kind}/reconciliation-reasons", status_code=201)
def add_reconciliation_reason(
    engagement_id: uuid.UUID, kind: PeriodKind, data: ReasonSave, session: SessionDep
) -> Checks:
    save_reason(session, engagement_id, kind, data)
    session.commit()
    return tie_out_checks(session, engagement_id)


@router.get("/engagements/{engagement_id}/checks")
def get_checks(engagement_id: uuid.UUID, session: SessionDep) -> Checks:
    return tie_out_checks(session, engagement_id)
