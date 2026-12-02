"""Loss allowance, related-party and director-interest records. Provisional."""

from __future__ import annotations

import uuid

from fastapi import APIRouter

from oak_receivables.api.deps import SessionDep
from oak_receivables.schemas.disclosures import (
    Disclosures,
    LossAllowanceSave,
    PartyDisclosureSave,
)
from oak_receivables.services import disclosures
from oak_receivables.services.engagements import get_engagement

router = APIRouter()
BASE = "/engagements/{engagement_id}"


@router.get(BASE + "/disclosures")
def get_disclosures(engagement_id: uuid.UUID, session: SessionDep) -> Disclosures:
    get_engagement(session, engagement_id)
    return disclosures.read_disclosures(session, engagement_id)


@router.post(BASE + "/loss-allowance", status_code=201)
def save_loss_allowance(
    engagement_id: uuid.UUID, data: LossAllowanceSave, session: SessionDep
) -> Disclosures:
    disclosures.save_loss_allowance(session, engagement_id, data)
    session.commit()
    return disclosures.read_disclosures(session, engagement_id)


@router.post(BASE + "/party-disclosures", status_code=201)
def save_party_disclosure(
    engagement_id: uuid.UUID, data: PartyDisclosureSave, session: SessionDep
) -> Disclosures:
    disclosures.save_party_disclosure(session, engagement_id, data)
    session.commit()
    return disclosures.read_disclosures(session, engagement_id)
