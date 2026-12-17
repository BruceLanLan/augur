# -*- coding: utf-8 -*-
"""
augur - Multi-agent investment analysis system

Provides 18 investor persona agents with consensus decision making.
"""

__version__ = "15.1.0"

import importlib
from typing import Any

# Resolved lazily (PEP 562) so that importing ``augur`` imports no
# submodule: a package __init__ that imports its submodules lets two threads
# importing ``augur.x`` and ``augur.x.y`` for the first time take the module
# locks in opposite orders (CPython _DeadlockError). See augur.personas.
_EXPORTS = {
    "BaseAgent": "personas.base",
    "MarketContext": "personas.base",
    "AgentResponse": "personas.base",
    "SignalType": "personas.base",
    "DebateMessage": "personas.base",
    "AgentRegistry": "registry",
    "DecisionCoordinator": "registry",
    "DebateProtocol": "registry",
}

__all__ = list(_EXPORTS)


def __getattr__(name: str) -> Any:
    module = _EXPORTS.get(name)
    if module is not None:
        value = getattr(importlib.import_module(f"{__name__}.{module}"), name)
        globals()[name] = value
        return value
    try:
        return importlib.import_module(f"{__name__}.{name}")
    except ModuleNotFoundError as exc:
        if exc.name != f"{__name__}.{name}":
            raise
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list:
    return sorted(set(globals()) | set(_EXPORTS))
