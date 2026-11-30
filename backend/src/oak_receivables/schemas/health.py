from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


class Health(BaseModel):
    status: Literal["ok"]
    module: str
    version: str
    # True means a database URL is set. It does not mean the database can be reached.
    database_configured: bool
