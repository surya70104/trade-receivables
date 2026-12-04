"""Planning and completion sections (DEC-45)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter

from oak_receivables.api.deps import SessionDep
from oak_receivables.schemas.audit_sections import SectionList, SectionSave
from oak_receivables.services import audit_sections

router = APIRouter()
BASE = "/engagements/{engagement_id}/audit-sections"


@router.get(BASE)
def get_sections(engagement_id: uuid.UUID, session: SessionDep) -> SectionList:
    return audit_sections.read_sections(session, engagement_id)


@router.post(BASE + "/{key}", status_code=201)
def save_section(
    engagement_id: uuid.UUID, key: str, data: SectionSave, session: SessionDep
) -> SectionList:
    audit_sections.save_section(session, engagement_id, key, data)
    session.commit()
    return audit_sections.read_sections(session, engagement_id)
