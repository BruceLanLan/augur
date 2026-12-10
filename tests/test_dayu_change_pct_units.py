# -*- coding: utf-8 -*-
"""v14.3: Dayu reads MarketContext.change_pct as a fraction (0.06 = +6%).

Every provider fills change_pct as a fraction (yfinance since v14.2, Alpha
Vantage divides its "1.5%" string by 100, Finnhub / Stooq compute a ratio).
Dayu's momentum thresholds were written in percent (> 2 / 5 / 10 / 20), so on
real data they never fired. Hermetic: providers are fed canned payloads.
"""

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from augur.datasources.yfinance_provider import YFinanceProvider
from augur.personas.base import MarketContext
from augur.personas.dayu import DayuAgent

_ROOT = Path(__file__).resolve().parents[1]


def _yf(info):
    ticker = MagicMock()
    ticker.info = info
    ticker.history.return_value = MagicMock(empty=True)
    ticker.funds_data = None
    yf = MagicMock()
    yf.Ticker.return_value = ticker
    return yf


@pytest.mark.parametrize("chg, bonus", [
    (0.0, 0.0), (0.015, 0.0), (0.021, 1.0), (0.06, 2.0), (0.12, 2.5), (0.25, 3.0),
    (-0.04, 0.0), (-0.06, -1.0), (-0.12, -2.0), (-0.25, -3.0),
])
def test_momentum_thresholds_are_fractions(chg, bonus):
    agent = DayuAgent()
    base = agent._score_momentum_sentiment(MarketContext(ticker="X"))
    got = agent._score_momentum_sentiment(MarketContext(ticker="X", change_pct=chg))
    assert got - base == pytest.approx(bonus)


def test_yfinance_producer_fraction_moves_dayu():
    info = {"symbol": "ZZZ", "currentPrice": 106.0, "regularMarketPreviousClose": 100.0}
    fields = YFinanceProvider(yf_loader=lambda: _yf(info)).fetch("ZZZ")
    assert fields["change_pct"] == pytest.approx(0.06)
    ctx = MarketContext(ticker="ZZZ", change_pct=fields["change_pct"])
    agent = DayuAgent()
    flat = agent._score_momentum_sentiment(MarketContext(ticker="ZZZ"))
    assert agent._score_momentum_sentiment(ctx) == pytest.approx(flat + 2.0)
    result = agent.analyze(ctx)
    assert "+6.0%" in result.reasoning


def test_fetch_market_context_producer_path():
    """Provider chain -> MarketContext keeps the fraction unchanged."""
    from augur import data

    class _P:
        name = "fake"

        def fetch(self, ticker):
            return {"price": 100.0, "change_pct": -0.12}

    data.clear_cache()
    with patch.object(data, "_get_providers", return_value=[_P()]), \
         patch.object(data, "_overlay_edgar_fundamentals"), \
         patch("augur.consensus.macro_features.observed_macro_features", return_value=None):
        ctx = data.fetch_market_context("ZZZU", force_refresh=True)
    data.clear_cache()
    assert ctx.change_pct == -0.12
    agent = DayuAgent()
    flat = agent._score_momentum_sentiment(MarketContext(ticker="ZZZU", rsi=ctx.rsi))
    assert agent._score_momentum_sentiment(ctx) - flat == pytest.approx(-2.0)


def test_manual_bot_input_is_a_fraction():
    """Bot `key=value` input feeds change_pct straight through, unscaled."""
    from augur.bots.wechat_bot import _build_market_context, _parse_metrics
    ctx = _build_market_context("ZZZ", _parse_metrics("change_pct=0.06"))
    assert ctx.change_pct == pytest.approx(0.06)
    agent = DayuAgent()
    flat = agent._score_momentum_sentiment(MarketContext(ticker="ZZZ"))
    assert agent._score_momentum_sentiment(ctx) == pytest.approx(flat + 2.0)


def test_reasoning_and_finding_print_percent():
    ctx = MarketContext(ticker="ZZZ", change_pct=0.25, rsi=65, macd=1.0, macd_signal=0.5)
    result = DayuAgent().analyze(ctx)
    assert "+25.0%" in result.reasoning
    assert any("+25.0%" in f for f in result.key_findings)


def test_yaml_dayu_uses_fraction_thresholds():
    from augur.persona_loader import load_persona_yaml
    agent = load_persona_yaml(str(_ROOT / "personas" / "examples" / "da-yu.yaml"))
    flat = agent.analyze(MarketContext(ticker="ZZZ", volume=1e6)).score
    up = agent.analyze(MarketContext(ticker="ZZZ", volume=1e6, change_pct=0.12)).score
    down = agent.analyze(MarketContext(ticker="ZZZ", volume=1e6, change_pct=-0.12)).score
    assert up > flat > down
    # 0.8% is not momentum in either direction
    small = agent.analyze(MarketContext(ticker="ZZZ", volume=1e6, change_pct=0.008)).score
    assert small == flat
