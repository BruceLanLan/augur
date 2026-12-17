# -*- coding: utf-8 -*-
"""v14.5 stream A: when data can't be fetched, augur says so.

- an empty/failed context yields a WITHHELD consensus (withheld_code
  "no_data"), no prediction is recorded, the CLI exits with
  NO_DATA_EXIT_CODE, fetch prints n/a, and the APIs/MCP say so;
- bare A-share / HK codes are normalised to Yahoo symbols;
- consensus aggregation does not depend on result order.

Every test is hermetic: the provider chain is replaced by one that fails.
"""

import json
import random
from unittest.mock import MagicMock, patch

import pytest
from click.testing import CliRunner

import augur.data as augur_data
from augur.cli import main as cli_main
from augur.cli_helpers import NO_DATA_EXIT_CODE
from augur.consensus.engine import ConsensusEngine
from augur.consensus_display import (
    WITHHELD_CODE_FUND, WITHHELD_CODE_NO_DATA, consensus_record, consensus_withheld,
    context_has_no_data, display_signal, withheld_code,
)
from augur.personas.base import AgentResponse, MarketContext, SignalType


class _Boom:
    name = "boom"

    def fetch(self, ticker):
        raise RuntimeError("simulated outage")


@pytest.fixture
def outage(monkeypatch):
    """Every data provider fails; the fetch cache starts and ends empty."""
    monkeypatch.setattr(augur_data, "_get_providers", lambda: [_Boom()])
    augur_data.clear_cache()
    yield
    augur_data.clear_cache()


def _empty_ctx(source="none", **kw):
    ctx = MarketContext(ticker="ZZZZQX", **kw)
    ctx.data_source = source
    ctx.data_error = "all providers failed"
    return ctx


def _resp(aid, signal, score, conf=0.6, findings=None):
    return AgentResponse(agent_id=aid, agent_name=aid.title(), signal=signal,
                         confidence=conf, score=score, reasoning="r",
                         key_findings=findings or [f"{aid} finding"], risks=[f"{aid} risk"])


def _results():
    return {
        "buffett": _resp("buffett", SignalType.BULLISH, 6.8),
        "graham": _resp("graham", SignalType.NEUTRAL, 5.25),
        "lynch": _resp("lynch", SignalType.BULLISH, 7.15),
        "marks": _resp("marks", SignalType.BEARISH, 3.35),
        "soros": _resp("soros", SignalType.NEUTRAL, 5.45),
        "thiel": _resp("thiel", SignalType.BULLISH, 6.05),
        "dalio": _resp("dalio", SignalType.NEUTRAL, 4.95),
    }


# ---------------------------------------------------------------- engine


@pytest.mark.parametrize("source", ["none", "error"])
def test_engine_withholds_on_empty_context(source):
    with patch("augur.registry._get_learning_engine") as get_le, \
            patch("augur.registry._check_and_record_outcomes") as sweep:
        le = MagicMock()
        get_le.return_value = le
        cons = ConsensusEngine().compute(_results(), ticker="ZZZZQX", context=_empty_ctx(source))
    assert consensus_withheld(cons)
    assert withheld_code(cons) == WITHHELD_CODE_NO_DATA
    assert cons.confidence == 0.0
    assert cons.key_findings == [] and cons.risks == []
    assert cons.metadata["position_pct"] == 0.0
    assert cons.metadata["data_source"] == source
    assert cons.metadata["withheld_reason"]  # localized text, not the code
    assert display_signal(cons) == "WITHHELD (no data)"
    le.record_prediction.assert_not_called()
    sweep.assert_called_once()  # old outcomes still resolve


def test_engine_untagged_context_with_a_metric_is_still_analysed():
    """Manual / test contexts carry no data_source tag: analysed as given as
    long as one number is real. A blank one (v14.5.2) is withheld: see
    tests/test_surfaces_no_data_v1452.py."""
    ctx = MarketContext(ticker="ZZZZQX", pe=20.0)
    assert not context_has_no_data(ctx)
    cons = ConsensusEngine().compute(_results(), ticker="", context=ctx)
    assert not consensus_withheld(cons)
    blank = ConsensusEngine().compute(_results(), ticker="", context=MarketContext(ticker="ZZZZQX"))
    assert withheld_code(blank) == WITHHELD_CODE_NO_DATA


def test_withheld_code_defaults_to_fund_for_old_records():
    old = {"signal": "neutral", "score": 5.0, "confidence": 0.0,
           "metadata": {"consensus_withheld": True, "withheld_reason": "only 1 apply"}}
    assert withheld_code(old) == WITHHELD_CODE_FUND
    assert display_signal(old) == "WITHHELD (fund)"
    assert withheld_code({"signal": "bullish", "score": 7.0}) == ""


def test_consensus_record_keeps_code():
    cons = ConsensusEngine().compute(_results(), ticker="", context=_empty_ctx())
    rec = consensus_record(cons)
    assert rec["consensus_withheld"] is True
    assert rec["withheld_code"] == WITHHELD_CODE_NO_DATA


# ---------------------------------------------------------------- determinism


def test_consensus_independent_of_result_order():
    corr = {"correlation_matrix": {
        "buffett": {"graham": 0.9, "lynch": 0.8}, "graham": {"buffett": 0.9},
        "lynch": {"buffett": 0.8, "thiel": 0.85}, "thiel": {"lynch": 0.85},
    }}

    def fake_feedback(name):
        return corr if name == "agent_correlation.json" else {}

    base = _results()
    outs = []
    rng = random.Random(7)
    with patch("augur.consensus.paths.load_feedback_json", side_effect=fake_feedback):
        for _ in range(12):
            items = list(base.items())
            rng.shuffle(items)
            cons = ConsensusEngine().compute(dict(items), ticker="",
                                                 context=MarketContext(ticker="X", pe=20.0))
            outs.append(cons)
    first = outs[0]
    for c in outs[1:]:
        assert c.score == first.score  # bit-identical, not just approx
        assert c.confidence == first.confidence
        assert c.signal == first.signal
        assert c.key_findings == first.key_findings
        assert c.metadata["weighting"]["agent_weights"] == first.metadata["weighting"]["agent_weights"]


def test_cli_name_lists_sorted(monkeypatch):
    """`augur analyze` lists agents by id whatever order they completed in."""
    from augur.registry import DecisionCoordinator

    shuffled = dict(reversed(list(_results().items())))
    monkeypatch.setattr(DecisionCoordinator, "analyze_with_all", lambda self, ctx, **kw: shuffled)
    res = CliRunner().invoke(cli_main, ["analyze", "AAPL", "--pe", "20", "--roe", "0.2"])
    assert res.exit_code == 0, res.output
    line = next(ln for ln in res.output.splitlines() if "BULLISH (" in ln)
    assert line.split(": ", 1)[1] == "buffett, lynch, thiel"


# ---------------------------------------------------------------- CLI


def test_cli_consensus_no_data_exits_withheld(outage):
    res = CliRunner().invoke(cli_main, ["consensus", "ZZZZQX"])
    assert res.exit_code == NO_DATA_EXIT_CODE
    assert "WITHHELD (no data)" in res.output
    assert "NEUTRAL" not in res.output and "Key Findings" not in res.output


def test_cli_consensus_json_no_data(outage):
    res = CliRunner().invoke(cli_main, ["--lang", "en", "consensus", "ZZZZQX", "--json"])
    assert res.exit_code == NO_DATA_EXIT_CODE
    payload = json.loads(res.stdout)
    assert payload["consensus_withheld"] is True
    assert payload["withheld_code"] == "no_data"
    assert payload["data_source"] == "none"
    assert payload["consensus"]["metadata"]["consensus_withheld"] is True
    assert "no market data available" in res.stderr


@pytest.mark.parametrize("cmd", [["analyze", "ZZZZQX"], ["report", "SPY"],
                                 ["analyze", "ZZZZQX", "--persona", "buffett"]])
def test_cli_analyze_report_no_data_exit(outage, cmd):
    res = CliRunner().invoke(cli_main, ["--lang", "en"] + cmd)
    assert res.exit_code == NO_DATA_EXIT_CODE, res.output
    assert "no market data available" in res.output
    assert "Masters Consensus" not in res.output and "/10" not in res.output


def test_cli_fetch_no_data_shows_na(outage):
    res = CliRunner().invoke(cli_main, ["fetch", "ZZZZQX"])
    assert res.exit_code == NO_DATA_EXIT_CODE
    assert "RSI                n/a" in res.output
    assert "50.0" not in res.output and "0.0000" not in res.output


def test_cli_fetch_without_history_shows_na_technicals():
    from augur.cli_commands.data import fetch_text_lines

    ctx = MarketContext(ticker="AAPL", price=210.0, pe=30.0)
    ctx.data_source = "stooq"
    text = "\n".join(fetch_text_lines(ctx))
    assert "RSI                n/a" in text and "MACD               n/a" in text
    ctx.sma20, ctx.sma50, ctx.rsi = 200.0, 190.0, 61.0
    text = "\n".join(fetch_text_lines(ctx))
    assert "RSI                61.0" in text


def test_cli_manual_metrics_unaffected(outage):
    res = CliRunner().invoke(cli_main, ["consensus", "AAPL", "--pe", "25", "--roe", "0.3"])
    assert res.exit_code == 0, res.output
    assert "WITHHELD" not in res.output


# ---------------------------------------------------------------- dashboard / API


@pytest.fixture
def client():
    from fastapi.testclient import TestClient
    from dashboard.app import app
    return TestClient(app, raise_server_exceptions=False)


def test_api_analyze_no_data(outage, client):
    data = client.get("/api/analyze/ZZZZQX").json()
    assert data["status"] == "ok"  # shape unchanged
    assert data["data_source"] == "none"
    assert data["consensus_withheld"] is True
    assert data["withheld_code"] == "no_data"
    assert data["withheld_reason"]
    assert "all providers failed" in data["data_error"]
    assert data["consensus"]["metadata"]["consensus_withheld"] is True
    assert data["provenance"]["freshness"] == "unavailable"
    assert data["consensus"]["metadata"]["position_pct"] == 0.0


def test_api_analyze_fetch_raises_is_withheld(client, monkeypatch):
    def _raise(t):
        raise RuntimeError("offline")
    monkeypatch.setattr(augur_data, "fetch_market_context", _raise)
    data = client.get("/api/analyze/ZZZZ").json()
    assert data["data_source"] == "fallback"  # legacy value kept
    assert data["consensus_withheld"] is True and data["withheld_code"] == "no_data"


def test_api_analyze_real_data_not_withheld(client, monkeypatch):
    class _P:
        name = "mock_api"

        def fetch(self, t):
            return {"data_source": "mock_api", "price": 210.0, "pe": 32.0, "roe": 1.5}

    monkeypatch.setattr(augur_data, "_get_providers", lambda: [_P()])
    augur_data.clear_cache()
    data = client.get("/api/analyze/AAPL").json()
    augur_data.clear_cache()
    assert data["data_source"] == "mock_api"
    assert data["consensus_withheld"] is False
    assert "withheld_code" not in data


def test_api_report_no_data(outage, client):
    data = client.get("/api/report/ZZZZQX?lang=en").json()
    assert data["consensus_withheld"] is True and data["withheld_code"] == "no_data"
    assert "No report" in data["report"]
    assert len(data["report"].splitlines()) < 12


def test_api_fetch_no_data(outage, client):
    data = client.get("/api/fetch/ZZZZQX").json()
    assert data["source"] == "none"
    assert data["data_available"] is False
    assert "all providers failed" in data["data_error"]


def test_mcp_no_data_text(outage):
    from augur.mcp_server import _build_context, _no_data_text

    ctx = _build_context("ZZZZQX", lang="en")
    text = _no_data_text(ctx)
    assert text and "WITHHELD (no data)" in text
    assert _no_data_text(MarketContext(ticker="AAPL", pe=20)) is None


def test_mcp_fetch_raises_is_tagged(monkeypatch):
    from augur.mcp_server import _build_context

    def _raise(t):
        raise RuntimeError("offline")
    monkeypatch.setattr(augur_data, "fetch_market_context", _raise)
    assert context_has_no_data(_build_context("AAPL"))
    assert not context_has_no_data(_build_context("AAPL", pe=20))


# ---------------------------------------------------------------- tickers


@pytest.mark.parametrize("raw,expected", [
    ("600519", "600519.SS"), ("688981", "688981.SS"), ("900901", "900901.SS"),
    ("510300", "510300.SS"), ("560010", "560010.SS"), ("588000", "588000.SS"),
    ("000858", "000858.SZ"), ("300750", "300750.SZ"), ("200002", "200002.SZ"),
    ("159915", "159915.SZ"), ("161725", "161725.SZ"),
    ("830799", "830799"), ("920799", "920799"),  # Beijing: Yahoo has no .BJ
    ("00700.HK", "0700.HK"), ("700.hk", "0700.HK"), ("09988.HK", "9988.HK"),
    ("0700.HK", "0700.HK"), ("80737.HK", "80737.HK"),
    ("AAPL", "AAPL"), ("brk.b", "BRK.B"), ("BTC-USD", "BTC-USD"),
    ("600519.SS", "600519.SS"), ("2330.TW", "2330.TW"), ("7203.T", "7203.T"),
])
def test_normalize_ticker_exchange_suffix(raw, expected):
    assert augur_data._normalize_ticker(raw) == expected


def test_bare_code_fetches_suffixed_symbol(monkeypatch):
    seen = []

    class _P:
        name = "mock"

        def fetch(self, t):
            seen.append(t)
            return {"price": 1500.0, "pe": 25.0}

    monkeypatch.setattr(augur_data, "_get_providers", lambda: [_P()])
    augur_data.clear_cache()
    ctx = augur_data.fetch_market_context("600519")
    augur_data.clear_cache()
    assert seen == ["600519.SS"] and ctx.ticker == "600519.SS"


def test_failed_fetch_is_not_cached(monkeypatch):
    calls = []

    class _Flaky:
        name = "flaky"

        def fetch(self, t):
            calls.append(t)
            if len(calls) == 1:
                raise RuntimeError("blip")
            return {"price": 10.0}

    monkeypatch.setattr(augur_data, "_get_providers", lambda: [_Flaky()])
    augur_data.clear_cache()
    assert context_has_no_data(augur_data.fetch_market_context("AAPL"))
    assert augur_data.fetch_market_context("AAPL").price == 10.0
    augur_data.clear_cache()


# ---------------------------------------------------------------- yfinance-only outage


@pytest.fixture
def yfinance_outage(monkeypatch):
    """yfinance fails, stooq answers with a bare quote (its only fields)."""
    from augur.datasources.stooq_provider import StooqProvider

    csv = ("Symbol,Date,Time,Open,High,Low,Close,Volume\n"
           "SPY.US,2026-12-09,22:00:00,680.1,684.2,679.0,683.5,51234567\n")
    stooq = StooqProvider()
    monkeypatch.setattr(stooq, "_http_get", lambda url: csv)
    monkeypatch.setattr(augur_data, "_get_providers", lambda: [_Boom(), stooq])
    augur_data.clear_cache()
    yield
    augur_data.clear_cache()


def test_price_only_context_is_withheld(yfinance_outage):
    from augur.consensus_display import context_is_price_only

    ctx = augur_data.fetch_market_context("SPY")
    assert ctx.data_source == "stooq" and ctx.price == pytest.approx(683.5)
    assert context_is_price_only(ctx) and not context_has_no_data(ctx)
    cons = ConsensusEngine().compute(_results(), ticker="", context=ctx)
    assert withheld_code(cons) == WITHHELD_CODE_NO_DATA
    assert cons.metadata["data_quality"] == "price_only"


def test_price_only_cli_report_and_consensus(yfinance_outage):
    res = CliRunner().invoke(cli_main, ["--lang", "en", "report", "SPY"])
    assert res.exit_code == NO_DATA_EXIT_CODE
    assert "only a price quote" in res.output
    res = CliRunner().invoke(cli_main, ["consensus", "AAPL"])
    assert res.exit_code == NO_DATA_EXIT_CODE
    assert "WITHHELD (no data)" in res.output


def test_price_only_fetch_shows_price_and_na(yfinance_outage):
    res = CliRunner().invoke(cli_main, ["fetch", "SPY"])
    assert res.exit_code == 0  # a quote is data; it is shown, nothing else is
    assert "683.50" in res.output
    assert "PE                 n/a" in res.output and "RSI                n/a" in res.output


def test_manual_and_real_contexts_are_not_price_only():
    from augur.consensus_display import context_is_price_only

    assert not context_is_price_only(MarketContext(ticker="AAPL", price=200.0))
    manual = MarketContext(ticker="AAPL", price=200.0)
    manual.data_source = "manual"
    assert not context_is_price_only(manual)
    real = MarketContext(ticker="BTC-USD", price=90000.0, sma50=88000.0)
    real.data_source = "yfinance"
    assert not context_is_price_only(real)
