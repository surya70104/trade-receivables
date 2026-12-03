"""Engagements, book balances, the upload template, uploads and the bill list.

Routes that change data call ``session.commit()`` only after everything has succeeded."""

from __future__ import annotations

import json
import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, File, Form, Query, Response, UploadFile
from pydantic import ValidationError

from oak_receivables.api.deps import SessionDep
from oak_receivables.errors import BadRequest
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

FIELD_NAMES = {
    "reference": "Engagement reference",
    "client_name": "Client name",
    "current_reporting_date": "Current year-end",
    "prior_reporting_date": "Previous year-end",
    "amount": "Book balance",
    "recorded_by": "Your name",
    "client_address": "Client address",
    "audit_type": "Type of audit",
}


def _plain(problem: ValidationError) -> str:
    """The reasons in plain words, without pydantic's technical details."""
    reasons: list[str] = []
    for found in problem.errors():
        text = str(found["msg"]).removeprefix("Value error, ")
        name = FIELD_NAMES.get(str(found["loc"][-1])) if found["loc"] else None
        reasons.append(f"{name}: {text}." if name else f"{text[:1].upper()}{text[1:]}.")
    return " ".join(reasons)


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


@router.post("/engagements/with-data", status_code=201)
def create_engagement_with_data(
    session: SessionDep,
    reference: Annotated[str, Form()],
    client_name: Annotated[str, Form()],
    current_reporting_date: Annotated[date, Form()],
    recorded_by: Annotated[str, Form()],
    prior_reporting_date: Annotated[date | None, Form()] = None,
    client_address: Annotated[str, Form()] = "",
    audit_type: Annotated[str, Form()] = "",
    current_book_balance: Annotated[str, Form()] = "",
    prior_book_balance: Annotated[str, Form()] = "",
    file: Annotated[UploadFile | None, File()] = None,
) -> EngagementOut:
    """Creates the engagement, the book balances and the bills in ONE transaction. If anything
    is wrong, including one row of the file, nothing at all is saved."""
    try:
        data = EngagementCreate(
            reference=reference,
            client_name=client_name,
            current_reporting_date=current_reporting_date,
            prior_reporting_date=prior_reporting_date,
            client_address=client_address.strip() or None,
            audit_type=audit_type.strip() or None,
        )
        current = current_book_balance.strip()
        prior = prior_book_balance.strip()
        if prior and prior_reporting_date is None:
            raise ValueError("a previous year book balance needs a previous year-end")
        current_set = BookBalanceSet(amount=current, recorded_by=recorded_by) if current else None
        prior_set = BookBalanceSet(amount=prior, recorded_by=recorded_by) if prior else None
    except ValidationError as problem:
        raise BadRequest(f"Nothing was saved. {_plain(problem)}") from None
    except ValueError as problem:
        raise BadRequest(f"Nothing was saved. {problem}") from None
    engagement = service.create_engagement(session, data)
    if current_set is not None:
        service.set_book_balance(
            session, engagement.id, "current", current_set.decimal(), current_set.recorded_by
        )
    if prior_set is not None:
        service.set_book_balance(
            session, engagement.id, "prior", prior_set.decimal(), prior_set.recorded_by
        )
    if file is not None and file.filename:
        content = file.file.read(MAX_FILE_BYTES + 1)
        save_upload(session, engagement.id, file.filename, content)
    out = service.describe(session, engagement)
    session.commit()
    return out


@router.get("/engagements")
def list_engagements(session: SessionDep) -> list[EngagementOut]:
    return [service.describe(session, e) for e in service.list_engagements(session)]


@router.get("/engagements/{engagement_id}")
def get_engagement(engagement_id: uuid.UUID, session: SessionDep) -> EngagementDetail:
    found = service.describe(session, service.get_engagement(session, engagement_id))
    return EngagementDetail(
        **found.model_dump(),
        locked=service.is_locked(session, engagement_id),
        uploaded_file_name=service.uploaded_file_name(session, engagement_id),
    )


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
