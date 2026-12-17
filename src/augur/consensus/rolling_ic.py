# -*- coding: utf-8 -*-
"""Rolling IC weight loader."""

from typing import Dict

from augur.consensus.paths import ic_schema_ok, load_feedback_json


def load_rolling_ic_weights() -> Dict[str, float]:
    """Load rolling IC weights from feedback file if present.

    v15: only a file stamped ``"ic_schema": 15`` (IC on ``score - 5``) is
    used; an unstamped file was computed with the old signed-score mapping
    and is ignored (logged once).
    """
    try:
        data = load_feedback_json("rolling_ic.json")
        if not ic_schema_ok(data, "rolling_ic.json"):
            return {}
        weights = data.get("weights", data)
        if isinstance(weights, dict):
            return {k: float(v) for k, v in weights.items() if isinstance(v, (int, float))}
    except Exception:
        pass
    return {}
