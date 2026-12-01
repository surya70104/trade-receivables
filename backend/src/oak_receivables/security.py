"""Protection needed because there is no sign-in (decision DEC-28).

The app is meant to run on this computer only. Without these checks, a web page open in the
same browser could still send data to it:

* only requests addressed to this computer's own names are answered;
* a change sent by a web page is refused unless it comes from the app's own screen,
  including its port number.

These are not a replacement for sign-in. Use only made-up or fully anonymised data.
"""

from __future__ import annotations

LOCAL_HOSTS = ("127.0.0.1", "localhost")
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
# Where the screen is served (decision DEC-10).
SCREEN_PORT = 3020
APP_ORIGINS = frozenset(f"http://{host}:{SCREEN_PORT}" for host in LOCAL_HOSTS)


def is_foreign_change(method: str, origin: str | None) -> bool:
    """True for a data-changing request that a browser says came from any page but the
    app's own screen. Programs that are not browsers send no Origin header."""
    if method.upper() in SAFE_METHODS or origin is None:
        return False
    return origin not in APP_ORIGINS
