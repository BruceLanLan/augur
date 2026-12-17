# -*- coding: utf-8 -*-
"""Consensus enhancement modules (industry/regime weighting, calibration).

The names below are resolved lazily (PEP 562): importing the package does
not import its submodules. An ``__init__`` that imports its own submodules
can deadlock when two threads import different submodules for the first
time (thread A runs this ``__init__`` and waits for ``macro_features``;
thread B holds ``macro_features``' import lock and waits for the package):
CPython raises ``_DeadlockError``. ``augur.consensus.<name>`` and
``from augur.consensus import <name>`` work as before.
"""

import importlib
from typing import Any

_EXPORTS = {
    "CalibrationStatus": "calibration",
    "MIN_SAMPLES": "calibration",
    "determine_status": "calibration",
    "classify_industry": "industry_matrix",
    "detect_industry": "industry_matrix",
    "get_agent_weights": "industry_matrix",
    "get_industry_multipliers": "industry_matrix",
    "fetch_macro_features": "macro_features",
    "MIN_SAMPLES_FOR_CALIBRATION": "oos_harness",
    "OOSResult": "oos_harness",
    "evaluate_from_backtest_records": "oos_harness",
    "run_purged_walkforward": "oos_harness",
    "feedback_path": "paths",
    "load_feedback_json": "paths",
    "calibrate_confidence": "probability_calibrator",
    "apply_regime_weights": "regime_weights",
    "detect_regime": "regime_weights",
    "get_regime_multipliers": "regime_weights",
    "ConsensusWeightContext": "weighting",
    "build_consensus_weights": "weighting",
    "load_global_consensus_weights": "weighting",
    "restrict_weights_to_agents": "weighting",
}

__all__ = sorted(_EXPORTS)


def __getattr__(name: str) -> Any:
    module = _EXPORTS.get(name)
    if module is not None:
        return getattr(importlib.import_module(f"{__name__}.{module}"), name)
    try:
        return importlib.import_module(f"{__name__}.{name}")
    except ModuleNotFoundError as exc:
        if exc.name != f"{__name__}.{name}":
            raise
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list:
    return sorted(set(globals()) | set(_EXPORTS))
