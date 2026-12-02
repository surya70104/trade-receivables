"""Settings and ageing routes. Every result here is provisional."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Query

from oak_receivables.api.deps import SessionDep
from oak_receivables.schemas.ageing import OperationalAgeing, SettingsIn, SettingsOut
from oak_receivables.schemas.statutory import StatutoryAgeing
from oak_receivables.services.engagements import get_engagement
from oak_receivables.services.operational_report import operational_ageing
from oak_receivables.services.settings import Settings, read_settings, save_settings
from oak_receivables.services.statutory_report import statutory_ageing

router = APIRouter()

Limit = Annotated[int, Query(ge=1, le=500)]
Offset = Annotated[int, Query(ge=0, le=1_000_000)]


def _settings_out(settings: Settings) -> SettingsOut:
    return SettingsOut(
        operational_day_limits=list(settings.operational_day_limits),
        book_tolerance=settings.book_tolerance,
        book_tolerance_is_standard=settings.tolerance_is_standard,
    )


@router.get("/engagements/{engagement_id}/settings")
def get_settings(engagement_id: uuid.UUID, session: SessionDep) -> SettingsOut:
    get_engagement(session, engagement_id)
    return _settings_out(read_settings(session, engagement_id))


@router.put("/engagements/{engagement_id}/settings")
def put_settings(engagement_id: uuid.UUID, data: SettingsIn, session: SessionDep) -> SettingsOut:
    limits = data.operational_day_limits
    saved = save_settings(
        session,
        engagement_id,
        None if limits is None else tuple(limits),
        data.tolerance(),
        data.recorded_by,
    )
    session.commit()
    return _settings_out(saved)


@router.get("/engagements/{engagement_id}/statutory-ageing")
def get_statutory_ageing(engagement_id: uuid.UUID, session: SessionDep) -> StatutoryAgeing:
    return statutory_ageing(session, engagement_id)


@router.get("/engagements/{engagement_id}/operational-ageing")
def get_operational_ageing(
    engagement_id: uuid.UUID, session: SessionDep, limit: Limit = 100, offset: Offset = 0
) -> OperationalAgeing:
    return operational_ageing(session, engagement_id, limit, offset)
