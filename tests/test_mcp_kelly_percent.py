# -*- coding: utf-8 -*-
"""#17: MCP showed the half-Kelly size as 1750% instead of 17.5%.

The engine stores ``position_sizing.position_pct`` as a percent number (0-20,
half-Kelly capped at 20%); ``augur_committee`` formatted it with ``{:.0%}``.
A real engine consensus is rendered through the MCP tools. Hermetic.
"""

import re
from unittest.mock import patch

import pytest

from augur.personas.base import AgentResponse, MarketContext, SignalType
from tests.test_etf_output import _call_tool, _FakeLearning


def _bullish_responses():
    from augur.registry import AgentRegistry

    out = {}
    for agent in AgentRegistry().get_all()[:5]:
        out[agent.agent_id] = AgentResponse(
            agent_id=agent.agent_id, agent_name=agent.agent_id,
            signal=SignalType.BULLISH, confidence=0.8, score=8.5,
            reasoning="test", key_findings=["strong"], risks=["none"],
        )
    return out


def _ctx(ticker="AAPL", *a, **kw):
    ctx = MarketContext(ticker="AAPL", price=200.0, pe=25.0, roe=0.3,
                        gross_margins=0.45, market_cap=3000.0, fcf=100.0,
                        sector="Technology")
    ctx.data_source = "yfinance"
    return ctx


@pytest.fixture
def bullish_committee():
    le = _FakeLearning()
    responses = _bullish_responses()
    with patch("augur.registry._get_learning_engine", return_value=le), \
         patch("augur.registry._check_and_record_outcomes", return_value=None), \
         patch("augur.data.fetch_market_context", side_effect=_ctx), \
         patch("augur.registry.DecisionCoordinator.analyze_with_all", return_value=responses), \
         patch.dict("os.environ", {"AUGUR_SKIP_MACRO_FETCH": "1"}):
        yield responses


def test_engine_position_pct_is_percent_number(bullish_committee):
    from augur.registry import AgentRegistry, DecisionCoordinator

    coord = DecisionCoordinator(AgentRegistry())
    consensus = coord.get_consensus(bullish_committee, ticker="AAPL", context=_ctx())
    pct = consensus.metadata["position_sizing"]["position_pct"]
    # Percent number in (1, 20], not a 0-1 fraction.
    assert 1.0 < pct <= 20.0


def test_mcp_committee_kelly_shows_percent(bullish_committee):
    from augur.registry import AgentRegistry, DecisionCoordinator

    expected = DecisionCoordinator(AgentRegistry()).get_consensus(
        bullish_committee, ticker="AAPL", context=_ctx()
    ).metadata["position_sizing"]["position_pct"]

    text = _call_tool("augur_committee", {"ticker": "AAPL", "question": "Buy?"})
    m = re.search(r"Position Size: ([0-9.]+)%", text)
    assert m, text
    shown = float(m.group(1))
    assert 0.0 < shown <= 20.0
    assert shown == pytest.approx(expected, abs=0.05)


def test_mcp_consensus_kelly_shows_percent(bullish_committee):
    text = _call_tool("augur_consensus", {"ticker": "AAPL"})
    m = re.search(r"Position Size: ([0-9.]+)%", text)
    assert m, text
    assert 0.0 < float(m.group(1)) <= 20.0
