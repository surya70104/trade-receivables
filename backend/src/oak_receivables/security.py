"""Protection needed while there is no sign-in (sign-in is planned for Stage 7).

The app is meant to run on this computer only. Without these checks, a web page open in the
same browser could still send data to it:

* only requests addressed to this computer's own names are answered;
* a change sent by a web page from anywhere else is refused.

These are not a replacement for sign-in. Use only made-up or fully anonymised data.
"""

from __future__ import annotations

from urllib.parse import urlsplit

LOCAL_HOSTS = ("127.0.0.1", "localhost")
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})


def is_foreign_change(method: str, origin: str | None) -> bool:
    """True for a data-changing request that a browser says came from another site. Programs
    that are not browsers send no Origin header."""
    if method.upper() in SAFE_METHODS or origin is None:
        return False
    try:
        host = urlsplit(origin).hostname
    except ValueError:
        return True
    return host not in LOCAL_HOSTS
