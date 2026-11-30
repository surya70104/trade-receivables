"""Shared request helpers."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from oak_receivables.errors import DatabaseNotConfigured


def get_session(request: Request) -> Iterator[Session]:
    """One database session per request. Anything not committed is rolled back."""
    engine = request.app.state.engine
    if engine is None:
        raise DatabaseNotConfigured("The database is not set up.")
    with Session(engine) as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]
