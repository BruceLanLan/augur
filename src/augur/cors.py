# -*- coding: utf-8 -*-
"""CORS settings shared by the dashboard and the REST API.

Since v15.0.1 the default allows only local browser origins
(``http(s)://localhost``, ``127.0.0.1`` or ``[::1]`` on any port). Same-origin
use (the dashboard calling its own API) needs no CORS at all. Before v15.0.1
the default was ``*``, which let any web page read the unauthenticated local
server's responses (portfolio, notification settings, ...).

``AUGUR_CORS_ORIGINS`` (comma-separated) replaces the default; ``*`` must be
set explicitly. ``AUGUR_CORS_ALLOW_ORIGINS`` is a deprecated fallback.
"""

import os
from typing import Any, Dict, List

LOCAL_ORIGIN_REGEX = r"^https?://(localhost|127\.0\.0\.1|\[::1\])(:\d{1,5})?$"


def cors_settings() -> Dict[str, Any]:
    """Keyword arguments for ``CORSMiddleware``: ``allow_origins``,
    ``allow_origin_regex`` and ``allow_credentials``."""
    raw = os.environ.get("AUGUR_CORS_ORIGINS",
                         os.environ.get("AUGUR_CORS_ALLOW_ORIGINS", "")).strip()
    origins: List[str] = [o.strip() for o in raw.split(",") if o.strip()]
    if not origins:
        return {"allow_origins": [], "allow_origin_regex": LOCAL_ORIGIN_REGEX,
                "allow_credentials": False}
    # browsers reject credentialed requests to a wildcard origin
    return {"allow_origins": origins, "allow_origin_regex": None,
            "allow_credentials": "*" not in origins}


_UNSAFE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


def _origin_allowed(origin: str, settings: Dict[str, Any]) -> bool:
    import re

    allowed = settings.get("allow_origins") or []
    if "*" in allowed or origin in allowed:
        return True
    regex = settings.get("allow_origin_regex")
    return bool(regex and re.fullmatch(regex, origin))


def cross_site_write_refused(method: str, headers: Any) -> bool:
    """True for a browser request that would change state from another site.

    CORS only stops a page from *reading* the answer: a ``text/plain`` POST
    is a "simple request" that the browser sends without a preflight, so a
    page on any site could still write to the unauthenticated local server
    (settings, webhooks, personas). Refused (v15.0.1): an unsafe method whose
    ``Origin`` is neither the server's own origin nor an allowed CORS origin,
    or whose ``Sec-Fetch-Site`` is ``cross-site`` when no ``Origin`` is sent.
    Requests without these headers (curl, scripts, MCP clients) are not
    browser requests and pass.
    """
    if method.upper() not in _UNSAFE_METHODS:
        return False
    origin = (headers.get("origin") or "").strip()
    if not origin:
        return (headers.get("sec-fetch-site") or "").lower() == "cross-site"
    if origin == "null":
        return True
    from urllib.parse import urlsplit

    netloc = urlsplit(origin).netloc.lower()
    hosts = {(headers.get("host") or "").lower()}
    # Behind a reverse proxy that rewrites Host, the browser's host arrives
    # here as X-Forwarded-Host (a page on another site cannot set it on a
    # request that skips the CORS preflight).
    hosts.update(h.strip().lower() for h in (headers.get("x-forwarded-host") or "").split(","))
    if netloc and netloc in hosts:
        return False  # same origin
    return not _origin_allowed(origin, cors_settings())
