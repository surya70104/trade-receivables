"""Health check: tells the frontend that the backend is running."""

from __future__ import annotations

from fastapi import APIRouter, Request

from oak_receivables import __version__
from oak_receivables.config import Settings
from oak_receivables.schemas.health import Health

router = APIRouter()


@router.get("/health")
def health(request: Request) -> Health:
    settings: Settings = request.app.state.settings
    return Health(
        status="ok",
        module="trade-receivables",
        version=__version__,
        database_configured=settings.database_url is not None,
    )
