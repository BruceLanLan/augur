# -*- coding: utf-8 -*-
"""v15.0.1 (ROADMAP item 48).

* classify_industry: a utility is a utility whatever its fuel ("Utilities -
  Regulated Gas" was energy) and "Electrical Equipment" is industrials, not a
  utility.
* RiskManager's position-size multiplier was computed and then lost: the
  veto ran before sizing, which overwrote metadata["position_sizing"]. It
  now scales the position.
"""

import pytest

from augur.consensus.engine import ConsensusEngine
from augur.consensus.industry_matrix import classify_industry
from augur.personas.base import AgentResponse, MarketContext, SignalType


@pytest.mark.parametrize("sector,industry,expected", [
    ("Utilities", "Utilities - Regulated Gas", "utilities"),
    ("", "Utilities - Regulated Gas", "utilities"),
    ("Utilities", "Utilities - Renewable", "utilities"),
    ("Utilities", "Utilities - Regulated Electric", "utilities"),
    ("", "Electric Utilities", "utilities"),
    ("Industrials", "Electrical Equipment & Parts", "industrials"),
    ("", "Electrical Equipment & Parts", "industrials"),
    ("Energy", "Oil & Gas E&P", "energy"),
    ("", "Oil & Gas Midstream", "energy"),
    ("Energy", "Solar", "energy"),
])
def test_classify_utilities_and_electrical(sector, industry, expected):
    assert classify_industry(sector, industry, "XYZ")[0] == expected


def _bullish():
    return {a: AgentResponse(agent_id=a, agent_name=a, signal=SignalType.BULLISH, confidence=0.8,
                             score=7.5, reasoning="", coverage_confidence=1.0)
            for a in ("buffett", "graham", "munger", "lynch")}


def _position(vix, beta=1.0):
    ctx = MarketContext(ticker="XYZ", beta_1y=beta, sector="Technology", price=100.0)
    c = ConsensusEngine().compute(_bullish(), ticker="XYZ", context=ctx,
                                  regime_features={"vix": vix, "regime": "SIDEWAYS"})
    return c.metadata["position_sizing"]


def test_risk_multiplier_scales_position():
    calm = _position(18.0)
    elevated = _position(32.0)
    stressed = _position(40.0, beta=1.8)
    assert calm["position_pct"] > 0 and "risk_multiplier" not in calm
    assert elevated["risk_multiplier"] == pytest.approx(0.75)
    assert elevated["position_pct"] == pytest.approx(round(calm["position_pct"] * 0.75, 1))
    assert elevated["risk_note"] == "Elevated VIX"
    assert stressed["risk_multiplier"] == pytest.approx(0.5)
    assert stressed["position_pct"] == pytest.approx(round(calm["position_pct"] * 0.5, 1))
