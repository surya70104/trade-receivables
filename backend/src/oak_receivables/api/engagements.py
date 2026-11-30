"""Engagements, book balances, the upload template, uploads and the bill list.

Routes that change data call ``session.commit()`` only after everything has succeeded."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, File, Query, Response, UploadFile

from oak_receivables.api.deps import SessionDep
from oak_receivables.schemas.engagements import (
    BillPage,
    BookBalanceSet,
    EngagementCreate,
    EngagementOut,
    PeriodKind,
    UploadOut,
)
from oak_receivables.services import engagements as service
from oak_receivables.services.template import build_template
from oak_receivables.services.uploads import save_upload
from oak_receivables.services.workbook import MAX_FILE_BYTES

router = APIRouter()

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@router.get("/upload-template", response_class=Response)
def upload_template() -> Response:
    return Response(
        build_template(),
        media_type=XLSX,
        headers={"Content-Disposition": 'attachment; filename="trade-receivables-template.xlsx"'},
    )


@router.post("/engagements", status_code=201)
def create_engagement(data: EngagementCreate, session: SessionDep) -> EngagementOut:
    out = service.describe(session, service.create_engagement(session, data))
    session.commit()
    return out


@router.get("/engagements")
def list_engagements(session: SessionDep) -> list[EngagementOut]:
    return [service.describe(session, e) for e in service.list_engagements(session)]


@router.get("/engagements/{engagement_id}")
def get_engagement(engagement_id: uuid.UUID, session: SessionDep) -> EngagementOut:
    return service.describe(session, service.get_engagement(session, engagement_id))


@router.put("/engagements/{engagement_id}/periods/{kind}/book-balance")
def set_book_balance(
    engagement_id: uuid.UUID, kind: PeriodKind, data: BookBalanceSet, session: SessionDep
) -> EngagementOut:
    engagement = service.set_book_balance(session, engagement_id, kind, data.decimal())
    out = service.describe(session, engagement)
    session.commit()
    return out


@router.post("/engagements/{engagement_id}/uploads", status_code=201)
def upload_file(
    engagement_id: uuid.UUID, file: Annotated[UploadFile, File()], session: SessionDep
) -> UploadOut:
    # One byte past the limit is enough to know the file is too large.
    data = file.file.read(MAX_FILE_BYTES + 1)
    out = save_upload(session, engagement_id, file.filename, data)
    session.commit()
    return out


@router.get("/engagements/{engagement_id}/bills")
def list_bills(
    engagement_id: uuid.UUID,
    session: SessionDep,
    period: PeriodKind = "current",
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
) -> BillPage:
    return service.list_bills(session, engagement_id, period, limit, offset)
