# -*- coding: utf-8 -*-
"""Risk manager — veto layer for consensus (pass-through by default)."""

from dataclasses import dataclass


@dataclass
class RiskVerdict:
    approved: bool = True
    reason: str = ""
    size_multiplier: float = 1.0


class RiskManager:
    """Apply risk checks; reduces position on high beta + bearish VIX.

    The verdict's ``size_multiplier`` is applied by the consensus engine's
    sizing step (``apply_veto`` was removed in v15.1: unused since v15.0.1).
    """

    def evaluate(self, context, consensus, results, regime=None, vix=None) -> RiskVerdict:
        vix = vix or 20.0
        beta = getattr(context, "beta_1y", 1.0) or 1.0
        if vix > 35 and beta > 1.5:
            return RiskVerdict(approved=True, reason="High VIX + high beta", size_multiplier=0.5)
        if vix > 30:
            return RiskVerdict(approved=True, reason="Elevated VIX", size_multiplier=0.75)
        return RiskVerdict(approved=True)
