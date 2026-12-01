"""Limits on how much can be sent or piled up (stage 8, decision DEC-29)."""

from __future__ import annotations

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

# The largest accepted file is 5 MB; the rest leaves room for the form around it.
MAX_REQUEST_BYTES = 6 * 1024 * 1024

# Records are never deleted, and histories go into the paper, so each has a ceiling.
MAX_CARD_VERSIONS = 100
MAX_CONFIRMATION_ENTRIES = 100
MAX_FLAG_RESPONSES = 100
MAX_TEXT_VERSIONS = 200
MAX_SIGNATURES = 100
MAX_REASONS_PER_YEAR = 100
MAX_VALUE_CHANGES = 500
MAX_EVIDENCE_BYTES_PER_ENGAGEMENT = 200 * 1024 * 1024

TOO_LARGE = "The request is too large. Nothing was saved."


class LimitRequestSize:
    """Refuses a request body over the limit before the app reads it, whether or not the
    request says how long it is. FastAPI would otherwise read any size into memory or onto
    disk before checking it."""

    def __init__(self, app: ASGIApp, limit: int = MAX_REQUEST_BYTES) -> None:
        self.app = app
        self.limit = limit

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        length = dict(scope["headers"]).get(b"content-length", b"")
        if length.isdigit() and int(length) > self.limit:
            await self._refuse(scope, receive, send)
            return
        messages: list[Message] = []
        received = 0
        while True:
            message = await receive()
            messages.append(message)
            if message["type"] != "http.request":
                break
            received += len(message.get("body", b""))
            if received > self.limit:
                await self._refuse(scope, receive, send)
                return
            if not message.get("more_body", False):
                break

        async def replay() -> Message:
            return messages.pop(0) if messages else await receive()

        await self.app(scope, replay, send)

    async def _refuse(self, scope: Scope, receive: Receive, send: Send) -> None:
        response = JSONResponse({"detail": TOO_LARGE}, status_code=413)
        await response(scope, receive, send)
