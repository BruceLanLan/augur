# -*- coding: utf-8 -*-
"""augur.rounding - the one rounding rule for shown scores (v15.0.1).

``round(2.25, 1)`` and ``f"{2.25:.1f}"`` give 2.2 in Python (an exact tie,
rounded half-to-even) while the dashboard's ``(2.25).toFixed(1)`` gives
2.3; 0.15 (stored as 0.1499...) gives 0.1 in both. Shown scores are read
as the decimal their ``repr`` shows and rounded half-up instead, so
2.25 -> 2.3 and 0.15 -> 0.2. The dashboard's ``augurFixed`` (base.html)
implements the same rule. Dependency-free so that ``augur.i18n`` can use it.
"""

import math
from decimal import ROUND_HALF_UP, Decimal
from typing import Any


def round_half_up(value: Any, digits: int = 1) -> float:
    """``value`` rounded half-up on its shortest decimal form; non-finite
    values are returned unchanged."""
    v = float(value)
    if not math.isfinite(v):
        return v
    return float(Decimal(repr(v)).quantize(Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP))


class ScoreFloat(float):
    """A float whose fixed-point formatting (``{:.1f}``) rounds half-up by
    ``round_half_up``; other format specs behave like ``float``."""

    __slots__ = ()

    def __format__(self, spec: str) -> str:
        if spec.endswith("f") and "." in spec:
            try:
                digits = int(spec[spec.rindex(".") + 1:-1])
            except ValueError:
                return float.__format__(self, spec)
            return float.__format__(round_half_up(float(self), digits), spec)
        return float.__format__(self, spec)
