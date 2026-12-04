"""API routes. Every route lives under /api."""

from __future__ import annotations

from fastapi import APIRouter

from oak_receivables.api import (
    ageing,
    audit_sections,
    checks,
    confirmations,
    disclosures,
    engagements,
    health,
    paper,
)

router = APIRouter(prefix="/api")
router.include_router(health.router)
router.include_router(engagements.router)
router.include_router(ageing.router)
router.include_router(checks.router)
router.include_router(confirmations.router)
router.include_router(disclosures.router)
router.include_router(audit_sections.router)
router.include_router(paper.router)
