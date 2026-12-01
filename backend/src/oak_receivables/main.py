"""FastAPI application factory.

Run from backend\\ with:
    uvicorn oak_receivables.main:create_app --factory --port 8020
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from oak_receivables import __version__
from oak_receivables.api import router
from oak_receivables.config import Settings
from oak_receivables.db import make_engine
from oak_receivables.errors import install_error_handlers
from oak_receivables.limits import LimitRequestSize
from oak_receivables.security import LOCAL_HOSTS, is_foreign_change


def create_app(settings: Settings | None = None) -> FastAPI:
    # The built-in API pages load scripts from an outside website, so they are off.
    app = FastAPI(
        title="OAK Audit - Trade Receivables",
        version=__version__,
        docs_url=None,
        redoc_url=None,
    )
    resolved = settings if settings is not None else Settings()
    app.state.settings = resolved
    # No connection is opened here; the first request that needs the database opens one.
    app.state.engine = make_engine(resolved.database_url) if resolved.database_url else None
    install_error_handlers(app)
    app.include_router(router)
    # Added first, so the checks below run before any of a request is read.
    app.add_middleware(LimitRequestSize)
    # "testserver" is the name the automated tests use.
    hosts = [*LOCAL_HOSTS, "testserver"]
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=hosts)

    @app.middleware("http")
    async def security_headers(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        response: Response
        if is_foreign_change(request.method, request.headers.get("origin")):
            response = JSONResponse(
                {"detail": "Requests from other websites are refused."}, status_code=403
            )
        else:
            response = await call_next(request)
        # Audit data must not be cached on the way, or have its file type guessed by a browser.
        response.headers.setdefault("Cache-Control", "no-store")
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        return response

    return app
