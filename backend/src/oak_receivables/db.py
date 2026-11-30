"""The SQLAlchemy base class that every table will build on.

Tables and database sessions arrive in Stage 3. Nothing here opens a connection.
"""

from __future__ import annotations

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass
