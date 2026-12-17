# -*- coding: utf-8 -*-
"""CORS settings shared by the dashboard and the REST API.

Since v15.0.1 the default allows only local browser origins
(``http(s)://localhost``, ``127.0.0.1`` or ``[::1]`` on any port). Same-origin
use (the dashboard calling its own API) needs no CORS at all. Before v15.0.1
the default was ``*``, which let any web page read the unauthenticated local
server's responses (portfolio, notification settings, ...).

``AUGUR_CORS_ORIGINS`` (comma-separated) replaces the default; ``*`` must be
set explicitly. Set but empty (``AUGUR_CORS_ORIGINS=""``) means no
cross-origin access at all, not even from other local ports (v15.1); only
the server's own origin works. ``AUGUR_CORS_ALLOW_ORIGINS`` is a deprecated
fallback, read with the same rules only while ``AUGUR_CORS_ORIGINS`` is unset.
"""

import logging
import os
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)
_warned_deprecated = False

LOCAL_ORIGIN_REGEX = r"^https?://(localhost|127\.0\.0\.1|\[::1\])(:\d{1,5})?$"


def cors_settings() -> Dict[str, Any]:
    """Keyword arguments for ``CORSMiddleware``: ``allow_origins``,
    ``allow_origin_regex`` and ``allow_credentials``."""
    raw = _configured_origins()
    if raw is None:  # neither variable set: local origins only
        return {"allow_origins": [], "allow_origin_regex": LOCAL_ORIGIN_REGEX,
                "allow_credentials": False}
    origins: List[str] = [o.strip() for o in raw.split(",") if o.strip()]
    if not origins:  # set but empty: no cross-origin access
        return {"allow_origins": [], "allow_origin_regex": None,
                "allow_credentials": False}
    # browsers reject credentialed requests to a wildcard origin
    return {"allow_origins": origins, "allow_origin_regex": None,
            "allow_credentials": "*" not in origins}


def _configured_origins() -> Optional[str]:
    """The configured origin list, or None when neither variable is set."""
    global _warned_deprecated
    if "AUGUR_CORS_ORIGINS" in os.environ:
        return os.environ["AUGUR_CORS_ORIGINS"]
    if "AUGUR_CORS_ALLOW_ORIGINS" in os.environ:
        if not _warned_deprecated:
            _warned_deprecated = True
            logger.warning("AUGUR_CORS_ALLOW_ORIGINS is deprecated; use AUGUR_CORS_ORIGINS")
        return os.environ["AUGUR_CORS_ALLOW_ORIGINS"]
    return None


_UNSAFE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


def _origin_allowed(origin: str, settings: Dict[str, Any]) -> bool:
    import re

    allowed = settings.get("allow_origins") or []
    if "*" in allowed or origin in allowed:
        return True
    regex = settings.get("allow_origin_regex")
    return bool(regex and re.fullmatch(regex, origin))


def foreign_origin(headers: Any) -> bool:
    """True when the request carries a browser ``Origin`` that is neither
    the server's own origin (``Host`` / ``X-Forwarded-Host``) nor an allowed
    CORS origin. ``Origin: null`` is foreign; no ``Origin`` is not (curl,
    scripts, MCP clients)."""
    origin = (headers.get("origin") or "").strip()
    if not origin:
        return False
    if origin == "null":
        return True
    from urllib.parse import urlsplit

    netloc = urlsplit(origin).netloc.lower()
    hosts = {(headers.get("host") or "").lower()}
    # Behind a reverse proxy that rewrites Host, the browser's host arrives
    # here as X-Forwarded-Host (a page on another site cannot set it on a
    # request that skips the CORS preflight, nor on a WebSocket handshake).
    hosts.update(h.strip().lower() for h in (headers.get("x-forwarded-host") or "").split(","))
    hosts.discard("")
    if netloc and netloc in hosts:
        return False  # same origin
    return not _origin_allowed(origin, cors_settings())


def cross_site_write_refused(method: str, headers: Any) -> bool:
    """True for a browser request that would change state from another site.

    CORS only stops a page from *reading* the answer: a ``text/plain`` POST
    is a "simple request" that the browser sends without a preflight, so a
    page on any site could still write to the unauthenticated local server
    (settings, webhooks, personas). Refused (v15.0.1): an unsafe method whose
    ``Origin`` is foreign (``foreign_origin``), or whose ``Sec-Fetch-Site``
    is ``cross-site`` when no ``Origin`` is sent. Requests without these
    headers (curl, scripts, MCP clients) are not browser requests and pass.
    """
    if method.upper() not in _UNSAFE_METHODS:
        return False
    if not (headers.get("origin") or "").strip():
        return (headers.get("sec-fetch-site") or "").lower() == "cross-site"
    return foreign_origin(headers)


def websocket_origin_refused(headers: Any) -> bool:
    """True for a WebSocket handshake from a foreign page (v15.1).

    Browsers always send ``Origin`` on a WebSocket handshake and CORS does
    not apply to it, so without this check any web page could open the local
    server's ``/ws/*`` endpoints and read what they push.
    """
    return foreign_origin(headers)
