"""Health check: tells the frontend that the backend is running and whether the database
answers."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Request
from sqlalchemy import Engine

from oak_receivables import __version__
from oak_receivables.db import can_connect
from oak_receivables.schemas.health import Health

router = APIRouter()


@router.get("/health")
def health(request: Request) -> Health:
    engine: Engine | None = request.app.state.engine
    database: Literal["not_configured", "connected", "unreachable"] = "not_configured"
    if engine is not None:
        database = "connected" if can_connect(engine) else "unreachable"
    return Health(
        status="ok",
        module="trade-receivables",
        version=__version__,
        database=database,
    )
