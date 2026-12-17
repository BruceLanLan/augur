# -*- coding: utf-8 -*-
"""Dayu read short_interest (shortPercentOfFloat, a fraction: 0.30 = 30%)
against percent thresholds (> 30 / > 15), so the rule never fired."""

import pytest

from augur.personas.base import MarketContext
from augur.personas.dayu import DayuAgent


@pytest.mark.parametrize("short, penalty", [
    (0.0, 0.0), (0.10, 0.0), (0.20, -1.0), (0.35, -2.0),
])
def test_dayu_short_interest_thresholds_are_fractions(short, penalty):
    agent = DayuAgent()
    ctx = MarketContext(ticker="X")
    base = agent._score_risk_capital(ctx)
    got = agent._score_risk_capital(MarketContext(ticker="X", short_interest=short))
    assert got - base == pytest.approx(penalty)
