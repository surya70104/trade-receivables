"""Engagements, book balances, the upload template, uploads and the bill list.

Routes that change data call ``session.commit()`` only after everything has succeeded."""

from __future__ import annotations

import json
import uuid
from typing import Annotated

from fastapi import APIRouter, File, Query, Response, UploadFile

from oak_receivables.api.deps import SessionDep
from oak_receivables.schemas.engagements import (
    BillPage,
    BookBalanceSet,
    EngagementCreate,
    EngagementDetail,
    EngagementOut,
    PeriodKind,
    UploadOut,
)
from oak_receivables.schemas.history import HistoryOut
from oak_receivables.schemas.party_summary import PartySummary
from oak_receivables.services import engagements as service
from oak_receivables.services.history import read_history
from oak_receivables.services.party_summary import party_summary
from oak_receivables.services.shared_data import shared_bill_data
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
def get_engagement(engagement_id: uuid.UUID, session: SessionDep) -> EngagementDetail:
    found = service.describe(session, service.get_engagement(session, engagement_id))
    return EngagementDetail(**found.model_dump(), locked=service.is_locked(session, engagement_id))


@router.get("/engagements/{engagement_id}/shared-bill-data", response_class=Response)
def get_shared_bill_data(engagement_id: uuid.UUID, session: SessionDep) -> Response:
    data = shared_bill_data(session, engagement_id)
    return Response(
        json.dumps(data, ensure_ascii=False, indent=1).encode("utf-8"),
        media_type="application/json",
        headers={"Content-Disposition": 'attachment; filename="shared-bill-data.json"'},
    )


@router.get("/engagements/{engagement_id}/history")
def get_history(engagement_id: uuid.UUID, session: SessionDep) -> HistoryOut:
    service.get_engagement(session, engagement_id)
    return read_history(session, engagement_id)


@router.put("/engagements/{engagement_id}/periods/{kind}/book-balance")
def set_book_balance(
    engagement_id: uuid.UUID, kind: PeriodKind, data: BookBalanceSet, session: SessionDep
) -> EngagementOut:
    engagement = service.set_book_balance(
        session, engagement_id, kind, data.decimal(), data.recorded_by
    )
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
    # Exactly as shown in the customer summary. The pattern refuses the one character the
    # database cannot take.
    party_code: Annotated[
        str | None, Query(min_length=1, max_length=200, pattern=r"^[^\x00]+$")
    ] = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
) -> BillPage:
    return service.list_bills(session, engagement_id, period, limit, offset, party_code)


@router.get("/engagements/{engagement_id}/party-summary")
def get_party_summary(
    engagement_id: uuid.UUID,
    session: SessionDep,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
) -> PartySummary:
    return party_summary(session, engagement_id, limit, offset)
