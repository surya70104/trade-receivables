"""Errors the services raise, and how the API reports them."""

from __future__ import annotations

from dataclasses import asdict

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, OperationalError

from oak_receivables.services.workbook import FileRefused


class NotFound(Exception):
    status = 404


class Conflict(Exception):
    status = 409


class DatabaseNotConfigured(Exception):
    status = 503


class BadRequest(Exception):
    status = 400


class AiUnavailable(Exception):
    """The AI draft could not be made. Nothing was saved."""

    status = 502


def _plain(status: int, message: str) -> JSONResponse:
    return JSONResponse({"detail": message}, status_code=status)


def install_error_handlers(app: FastAPI) -> None:
    async def known(_: Request, error: Exception) -> JSONResponse:
        return _plain(getattr(error, "status", 400), str(error))

    for kind in (NotFound, Conflict, DatabaseNotConfigured, BadRequest, AiUnavailable):
        app.add_exception_handler(kind, known)

    async def refused_file(_: Request, error: Exception) -> JSONResponse:
        if not isinstance(error, FileRefused):
            raise error
        return JSONResponse(
            {
                "detail": "The file was refused. Nothing was saved.",
                "problem_count": error.total,
                "problems": [asdict(p) for p in error.problems],
            },
            status_code=422,
        )

    app.add_exception_handler(FileRefused, refused_file)

    # The database's own messages can quote names and values, so they are not passed on.
    async def rule_broken(_: Request, __: Exception) -> JSONResponse:
        return _plain(409, "The database refused the change because it breaks a data rule.")

    async def unavailable(_: Request, __: Exception) -> JSONResponse:
        return _plain(503, "The database cannot be reached.")

    app.add_exception_handler(IntegrityError, rule_broken)
    app.add_exception_handler(OperationalError, unavailable)
