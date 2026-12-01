"""SA 505 confirmation routes. The statuses and steps are provisional."""

from __future__ import annotations

import uuid
from datetime import date

from fastapi import APIRouter

from oak_receivables.api.ageing import Limit, Offset
from oak_receivables.api.deps import SessionDep
from oak_receivables.schemas.confirmations import (
    ConfirmationAdd,
    ConfirmationOut,
    ConfirmationPage,
    EntrySave,
    SelectionSave,
    Show,
)
from oak_receivables.services.confirmations import (
    add_confirmation,
    add_entry,
    add_selection,
    confirmation_page,
)

router = APIRouter()


@router.get("/engagements/{engagement_id}/confirmations")
def get_confirmations(
    engagement_id: uuid.UUID,
    session: SessionDep,
    show: Show = "all",
    limit: Limit = 100,
    offset: Offset = 0,
) -> ConfirmationPage:
    return confirmation_page(session, engagement_id, show, limit, offset)


@router.post("/engagements/{engagement_id}/confirmations", status_code=201)
def choose_customer(
    engagement_id: uuid.UUID, data: ConfirmationAdd, session: SessionDep
) -> ConfirmationOut:
    out = add_confirmation(session, engagement_id, data)
    session.commit()
    return out


@router.post(
    "/engagements/{engagement_id}/confirmations/{confirmation_id}/selection", status_code=201
)
def record_selection(
    engagement_id: uuid.UUID,
    confirmation_id: uuid.UUID,
    data: SelectionSave,
    session: SessionDep,
) -> ConfirmationOut:
    out = add_selection(session, engagement_id, confirmation_id, data)
    session.commit()
    return out


@router.post(
    "/engagements/{engagement_id}/confirmations/{confirmation_id}/entries", status_code=201
)
def record_step(
    engagement_id: uuid.UUID,
    confirmation_id: uuid.UUID,
    data: EntrySave,
    session: SessionDep,
) -> ConfirmationOut:
    # "Today" is this computer's date.
    out = add_entry(session, engagement_id, confirmation_id, data, date.today())
    session.commit()
    return out
