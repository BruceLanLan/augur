# -*- coding: utf-8 -*-
"""v15.0.1 (ROADMAP item 53): an index is worded as an index (not a fund)
in the engine, CLI and MCP; MCP accepts asset_type="crypto"; the backtest
page states the classification basis; manual dashboard input is labelled
manual, not demo."""

from pathlib import Path

from augur.consensus.engine import ConsensusEngine
from augur.consensus_display import display_signal, withheld_position_text
from augur.personas.base import AgentResponse, MarketContext, SignalType

ROOT = Path(__file__).resolve().parents[1]


def _resp(aid, score=6.0, abstain=False):
    r = AgentResponse(agent_id=aid, agent_name=aid, signal=SignalType.NEUTRAL, confidence=0.6,
                      score=score, reasoning="", coverage_confidence=1.0)
    if abstain:
        r.metadata = {"not_applicable": True, "reason": "fund"}
    return r


def test_index_consensus_reasoning_says_index():
    ctx = MarketContext(ticker="^GSPC", asset_type="index", lang="en",
                        price=5000.0, rsi=55.0, volatility_20d=0.15, volume=1e9)
    results = {a: _resp(a) for a in ("dalio", "marks", "soros", "arps")}
    results["buffett"] = _resp("buffett", abstain=True)
    c = ConsensusEngine().compute(results, ticker="^GSPC", context=ctx,
                                  regime_features={"vix": 18.0, "regime": "SIDEWAYS"})
    assert c.reasoning.startswith("Index consensus")
    assert c.metadata["fund_basis"]["asset_class"] == "index"
    assert "etf_findings" not in c.metadata


def test_withheld_index_wording():
    ctx = MarketContext(ticker="^GSPC", asset_type="index", lang="en",
                        price=5000.0, rsi=55.0, volatility_20d=0.15, volume=1e9)
    results = {"dalio": _resp("dalio"), "buffett": _resp("buffett", abstain=True)}
    c = ConsensusEngine().compute(results, ticker="^GSPC", context=ctx,
                                  regime_features={"vix": 18.0, "regime": "SIDEWAYS"})
    assert c.metadata["consensus_withheld"] is True
    assert "an index" in c.reasoning
    assert display_signal(c) == "WITHHELD (index)"
    assert withheld_position_text(c) == "n/a (index)"
    fund = {"consensus_withheld": True, "withheld_code": "fund_too_few_applicable",
            "metadata": {"asset_type": "etf"}}
    assert display_signal(fund) == "WITHHELD (fund)"


def test_mcp_accepts_crypto_asset_type():
    from augur.mcp_server import _validate_asset_type

    assert _validate_asset_type("crypto") is None
    assert _validate_asset_type("index") is None
    assert _validate_asset_type("bond").startswith("Error")


def test_backtest_page_states_classification_basis():
    html = (ROOT / "src" / "dashboard" / "templates" / "backtest.html").read_text(encoding="utf-8")
    js = (ROOT / "src" / "dashboard" / "static" / "js" / "i18n.js").read_text(encoding="utf-8")
    assert "_t('backtest-classification')" in html
    assert js.count('"backtest-classification":') >= 2  # zh + en
    assert "not as of the replayed dates" in js


def test_manual_input_provenance_is_manual():
    from dashboard.routes.analysis import _build_api_provenance

    assert _build_api_provenance("XYZ", "manual")["data_source"] == "manual"
    assert _build_api_provenance("XYZ", "yfinance")["data_source"] == "live"


def test_non_company_kind_prefers_the_engine_class():
    """The engine's fund_basis.asset_class wins over metadata.asset_type, so
    the CLI/bots and MCP name the same class (index / crypto / fund)."""
    from types import SimpleNamespace

    from augur.consensus_display import _non_company_kind
    obj = SimpleNamespace(metadata={"asset_type": "equity", "fund_basis": {"asset_class": "index"}})
    assert _non_company_kind(obj) == "index"
    assert _non_company_kind({"metadata": {"asset_type": "equity",
                                           "fund_basis": {"asset_class": "crypto"}}}) == "crypto"
    assert _non_company_kind({"metadata": {"asset_type": "etf"}}) == "fund"
    import inspect

    import augur.cli_commands.monitor as monitor
    import augur.cli_commands.workflow as workflow
    assert '"n/a (fund)"' not in inspect.getsource(workflow)
    assert 'position_str, alloc_str = "n/a (fund)"' not in inspect.getsource(monitor)
