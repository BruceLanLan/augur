# -*- coding: utf-8 -*-
"""v15.0.1: manual metrics get the REST API's validation on the CLI and MCP;
NaN / inf counts as missing; a few crash fixes on odd inputs."""

import math

import pytest
from click.testing import CliRunner


@pytest.mark.parametrize("args", [
    ["--pe", "nan"], ["--pe", "inf"], ["--price", "-5"], ["--pe", "-3"], ["--roe", "nan"],
])
@pytest.mark.parametrize("cmd", ["analyze", "consensus"])
def test_cli_rejects_bad_manual_metrics(cmd, args, monkeypatch):
    from augur.cli import main
    import augur.cli_commands.analysis as an
    monkeypatch.setattr(an, "_auto_fetch_context", lambda t: pytest.fail("must not fetch"))
    res = CliRunner().invoke(main, [cmd, "ZZFAKE", *args])
    assert res.exit_code == 1
    assert "Invalid metric" in res.output
    assert "Signal" not in res.output


def test_cli_negative_growth_still_allowed(monkeypatch):
    from augur.cli import main
    res = CliRunner().invoke(main, ["analyze", "ZZFAKE", "--pe", "15", "--revenue-growth", "-0.2",
                                    "--persona", "buffett"])
    assert res.exit_code == 0, res.output


def _call_tool(name, args):
    import asyncio
    pytest.importorskip("mcp")
    from augur.mcp_server import create_server
    out = asyncio.run(create_server().call_tool(name, args))
    if isinstance(out, tuple):
        out = out[0]
    out = getattr(out, "content", out)
    return "\n".join(getattr(c, "text", str(c)) for c in out)


@pytest.mark.parametrize("tool", ["augur_analyze", "augur_consensus", "augur_debate",
                                  "augur_committee"])
@pytest.mark.parametrize("metrics", [{"pe": float("nan")}, {"price": -1.0},
                                     {"pe": float("inf")}])
def test_mcp_rejects_bad_manual_metrics(tool, metrics, monkeypatch):
    import augur.context_builder as cb
    monkeypatch.setattr(cb, "fetch_or_no_data", lambda *a, **k: pytest.fail("must not fetch"))
    extra = {"question": "q"} if tool == "augur_committee" else {}
    out = _call_tool(tool, {"ticker": "ZZFAKE", **metrics, **extra})
    assert out.startswith("Error: Invalid metric"), out


def test_context_is_blank_treats_nan_inf_as_missing():
    from augur.consensus_display import context_is_blank
    from augur.personas.base import MarketContext
    assert context_is_blank(MarketContext(ticker="X", pe=float("nan")))
    assert context_is_blank(MarketContext(ticker="X", price=float("inf")))
    assert not context_is_blank(MarketContext(ticker="X", pe=12.0))


def test_mcp_manual_context_ownership_unknown_and_asset_type_from_ticker():
    from augur.mcp_server import _build_context
    ctx = _build_context("^GSPC", price=4000.0)
    assert ctx.asset_type == "index"
    ctx = _build_context("BTC-USD", price=60000.0)
    assert ctx.asset_type == "crypto"
    ctx = _build_context("AAPL", pe=30.0)
    assert ctx.asset_type == "equity"
    assert ctx.institutional_ownership is None and ctx.insider_ownership is None
    ctx = _build_context("AAPL", pe=30.0, institutional_ownership=60.0, asset_type="etf")
    assert ctx.institutional_ownership == 60.0 and ctx.asset_type == "etf"


def test_consensus_all_bullish_with_pe_none_does_not_crash():
    from augur.consensus.engine import ConsensusEngine  # noqa: F401
    from augur.personas.base import AgentResponse, MarketContext, SignalType
    from augur.registry import AgentRegistry, DecisionCoordinator
    ctx = MarketContext(ticker="AAPL", price=100.0, roe=0.3)
    ctx.pe = None
    results = {aid: AgentResponse(agent_id=aid, agent_name=aid, signal=SignalType.BULLISH,
                                  confidence=0.8, score=8.0, reasoning="x")
               for aid in ("buffett", "munger", "graham")}
    c = DecisionCoordinator(AgentRegistry()).get_consensus(results, ticker="AAPL", context=ctx)
    assert c is not None


def test_cathie_wood_huge_growth_does_not_overflow():
    from augur.personas.base import MarketContext
    from augur.personas.cathie_wood import CathieWoodAgent
    ctx = MarketContext(ticker="TSLA", price=100.0, revenue_growth=1e100, sector="Technology",
                        pe=50.0)
    r = CathieWoodAgent().analyze(ctx)
    assert math.isfinite(r.score)


@pytest.mark.parametrize("metrics, msg", [
    ({"pe": 10, "rsi": float("nan")}, "rsi must be a finite number"),
    ({"pe": 10, "rsi": 140.0}, "rsi must be between 0 and 100"),
    ({"pe": 10, "volume": -5.0}, "volume must not be negative"),
    ({"pe": 10, "volatility_20d": float("inf")}, "volatility_20d must be a finite number"),
])
def test_mcp_metrics_error_checks_technical_inputs(metrics, msg):
    from augur.mcp_server import _metrics_error
    assert _metrics_error(metrics) == f"Error: Invalid metric: {msg}"
    assert _metrics_error({"pe": 10, "rsi": 50, "volume": 0}) is None
