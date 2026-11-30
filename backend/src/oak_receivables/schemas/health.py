from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


class Health(BaseModel):
    status: Literal["ok"]
    module: str
    version: str
    # "connected" means the database answered. It does not check that the tables are current.
    database: Literal["not_configured", "connected", "unreachable"]
