# -*- coding: utf-8 -*-
"""Keep secrets (bot tokens, webhook URLs, API keys) out of GET responses.

v15.1. Settings endpoints return a secret as a status object instead of its
value::

    {"set": true, "last4": "x9Qa"}   # last4 only for values of 16+ chars

and the matching write endpoints keep the stored secret when the field is
omitted, blank, ``null`` or such a status object (so a page can send back
what it read). ``{"set": false}`` clears it. The dashboard-wide
``/api/config`` keeps its older ``"***" + last 4`` mask; a write that sends
that mask back also keeps the stored value.
"""

from __future__ import annotations

import copy
import re
from typing import Any

# Key names that hold credentials. Webhook URLs carry their token in the
# path, so they count too. Everything below a secret key that holds a
# mapping (``datasource_keys: {finnhub: ...}``, ``webhook: {url: ...}``)
# is secret as well.
_SECRET_KEY = re.compile(
    r"(token|secret|password|passwd|webhook|apikey|(^|_)(api_|access_|private_)?keys?$|^dsn$)",
    re.I,
)


# Counters that only look like credentials (``defaults.max_tokens``).
_NOT_SECRET_KEY = re.compile(r"(^|_)(max|min|num)_?tokens?$|tokens?_(limit|count|budget)$", re.I)


def is_secret_key(key: Any) -> bool:
    return (isinstance(key, str) and bool(_SECRET_KEY.search(key))
            and not _NOT_SECRET_KEY.search(key))


def _secretish(value: Any) -> bool:
    """Only strings (and unset values) hold credentials; numbers and flags
    under a secret-looking key are shown as they are."""
    return value is None or isinstance(value, str)


def secret_status(value: Any) -> dict:
    """``{"set": bool}`` plus ``last4`` for a long string value."""
    out: dict = {"set": bool(value)}
    if isinstance(value, str) and len(value) >= 16:
        out["last4"] = value[-4:]
    return out


def redact(obj: Any, all_secret: bool = False) -> Any:
    """Deep copy of ``obj`` with every secret value replaced by its status."""
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            secret = all_secret or is_secret_key(k)
            if isinstance(v, (dict, list)):
                out[k] = redact(v, secret)
            else:
                out[k] = secret_status(v) if secret and _secretish(v) else v
        return out
    if isinstance(obj, list):
        return [redact(v, all_secret) if isinstance(v, (dict, list))
                else (secret_status(v) if all_secret and _secretish(v) else v) for v in obj]
    return obj


def _legacy_mask_value(v: Any) -> Any:
    if isinstance(v, str) and v:
        return "***" + v[-4:] if len(v) >= 16 else "***"
    return v


def mask_legacy(obj: Any, all_secret: bool = False) -> Any:
    """``/api/config`` style: ``"***" + last 4`` (``"***"`` for short values)."""
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            secret = all_secret or is_secret_key(k)
            if isinstance(v, (dict, list)):
                out[k] = mask_legacy(v, secret)
            else:
                out[k] = _legacy_mask_value(v) if secret else v
        return out
    if isinstance(obj, list):
        return [mask_legacy(v, all_secret) if isinstance(v, (dict, list))
                else (_legacy_mask_value(v) if all_secret else v) for v in obj]
    return obj


def _is_placeholder(value: Any) -> bool:
    """A value that means "keep what is stored"."""
    if value is None:
        return True
    if isinstance(value, str):
        return not value.strip() or value.startswith("***")
    if isinstance(value, dict):
        return value.get("set") is True and set(value) <= {"set", "last4"}
    return False


def _is_clear(value: Any) -> bool:
    return isinstance(value, dict) and value.get("set") is False and set(value) <= {"set", "last4"}


def merge_settings(existing: Any, incoming: Any, all_secret: bool = False) -> Any:
    """Merge ``incoming`` into ``existing`` (recursively for dicts).

    Keys missing from ``incoming`` keep their stored value; a secret field
    whose incoming value is a placeholder keeps the stored secret;
    ``{"set": false}`` removes it.
    """
    if not isinstance(incoming, dict):
        return copy.deepcopy(incoming)
    out = copy.deepcopy(existing) if isinstance(existing, dict) else {}
    for k, v in incoming.items():
        secret = all_secret or is_secret_key(k)
        if secret and _is_clear(v):
            out.pop(k, None)
        elif secret and _is_placeholder(v):
            continue  # keep the stored secret (or stay unset)
        elif isinstance(v, dict):
            out[k] = merge_settings(out.get(k), v, secret)
        else:
            out[k] = copy.deepcopy(v)
    return out


def restore_secrets(existing: Any, incoming: Any, all_secret: bool = False) -> Any:
    """Replace semantics, except that secret placeholders in ``incoming``
    take the stored value (``{"set": false}`` drops the key)."""
    if not isinstance(incoming, dict):
        return copy.deepcopy(incoming)
    old = existing if isinstance(existing, dict) else {}
    out = {}
    for k, v in incoming.items():
        secret = all_secret or is_secret_key(k)
        if secret and _is_clear(v):
            continue
        if secret and _is_placeholder(v):
            if k in old:
                out[k] = copy.deepcopy(old[k])
            continue
        out[k] = restore_secrets(old.get(k), v, secret) if isinstance(v, dict) else copy.deepcopy(v)
    return out
