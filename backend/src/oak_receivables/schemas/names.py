"""Types shared by request schemas."""

from __future__ import annotations

from typing import Annotated

from pydantic import StringConstraints

# Who did something, as typed. No sign-in, so the app cannot check it.
RecorderName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]
