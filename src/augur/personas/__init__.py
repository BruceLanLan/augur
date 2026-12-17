# -*- coding: utf-8 -*-
"""
augur.personas - Agent persona system package

Provides:
  - Type definitions: SignalType, AgentResponse, MarketContext, DebateMessage
  - Base class: BaseAgent
  - 18 concrete agents

The exports are resolved lazily (PEP 562, same as ``augur.consensus``):
importing the package no longer imports its submodules. With eager
submodule imports in ``__init__``, a thread importing ``augur.personas``
while another imported ``augur.personas.base`` directly took the two module
locks in opposite orders and CPython raised ``_DeadlockError`` (seen in the
time machine's worker threads).
"""

import importlib
from typing import Any

_EXPORTS = {
    # Types and base class
    "SignalType": "base",
    "AgentResponse": "base",
    "MarketContext": "base",
    "DebateMessage": "base",
    "BaseAgent": "base",
    # Concrete agents
    "BuffettAgent": "buffett",
    "GrahamAgent": "graham",
    "LynchAgent": "lynch",
    "DalioAgent": "dalio",
    "MungerAgent": "munger",
    "SorosAgent": "soros",
    "MarksAgent": "marks",
    "CathieWoodAgent": "cathie_wood",
    "FisherAgent": "fisher",
    "ArpsAgent": "arps",
    "AschenbrennerAgent": "aschenbrenner",
    "DayuAgent": "dayu",
    "ThielAgent": "thiel",
    "DuanYongpingAgent": "duan_yongping",
    "ZhangLeiAgent": "zhang_lei",
    "LiLuAgent": "li_lu",
    "DanBinAgent": "dan_bin",
    "SerenityAgent": "serenity",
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
