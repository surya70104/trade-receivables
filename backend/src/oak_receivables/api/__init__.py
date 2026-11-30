"""API routes. Every route lives under /api."""

from __future__ import annotations

from fastapi import APIRouter

from oak_receivables.api import health

router = APIRouter(prefix="/api")
router.include_router(health.router)
