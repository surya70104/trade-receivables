"""FastAPI application factory.

Run from backend\\ with:
    uvicorn oak_receivables.main:create_app --factory --port 8020
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response

from oak_receivables import __version__
from oak_receivables.api import router
from oak_receivables.config import Settings


def create_app(settings: Settings | None = None) -> FastAPI:
    app = FastAPI(title="OAK Audit - Trade Receivables", version=__version__)
    app.state.settings = settings if settings is not None else Settings()
    app.include_router(router)

    @app.middleware("http")
    async def security_headers(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        # Audit data must not be cached on the way, or have its file type guessed by a browser.
        response = await call_next(request)
        response.headers.setdefault("Cache-Control", "no-store")
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        return response

    return app
