"""Exception and tie-out check routes. Every result here is provisional."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Query

from oak_receivables.api.ageing import Limit, Offset
from oak_receivables.api.deps import SessionDep
from oak_receivables.schemas.checks import Checks, ExceptionPage
from oak_receivables.schemas.engagements import PeriodKind
from oak_receivables.services.checks import tie_out_checks
from oak_receivables.services.exceptions import exception_page

router = APIRouter()


@router.get("/engagements/{engagement_id}/exceptions")
def get_exceptions(
    engagement_id: uuid.UUID,
    session: SessionDep,
    period: PeriodKind | None = None,
    code: Annotated[str | None, Query(pattern=r"^E0[1-8]$")] = None,
    limit: Limit = 100,
    offset: Offset = 0,
) -> ExceptionPage:
    return exception_page(session, engagement_id, period, code, limit, offset)


@router.get("/engagements/{engagement_id}/checks")
def get_checks(engagement_id: uuid.UUID, session: SessionDep) -> Checks:
    return tie_out_checks(session, engagement_id)
