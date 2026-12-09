# -*- coding: utf-8 -*-
"""v14.2: change_pct from yfinance and the live market regime on MarketContext.

Hermetic: yfinance is a MagicMock and the VIX/SPY fetch is patched.
"""

from unittest.mock import MagicMock, patch

import pytest

from augur.datasources.yfinance_provider import YFinanceProvider
from augur.personas.base import MarketContext


def _yf(info):
    ticker = MagicMock()
    ticker.info = info
    ticker.history.return_value = MagicMock(empty=True)
    ticker.funds_data = None
    yf = MagicMock()
    yf.Ticker.return_value = ticker
    return yf


class TestChangePct:
    def test_equity_change_pct_is_a_fraction_from_previous_close(self):
        info = {"symbol": "AAPL", "currentPrice": 101.5, "regularMarketPreviousClose": 100.0}
        fields = YFinanceProvider(yf_loader=lambda: _yf(info)).fetch("AAPL")
        assert fields["change_pct"] == pytest.approx(0.015)

    def test_fund_gets_change_pct_too(self):
        info = {"symbol": "SPY", "quoteType": "ETF", "regularMarketPrice": 594.0,
                "previousClose": 600.0}
        fields = YFinanceProvider(yf_loader=lambda: _yf(info)).fetch("SPY")
        assert fields["asset_type"] == "etf"
        assert fields["change_pct"] == pytest.approx(-0.01)

    def test_missing_previous_close_is_zero_not_garbage(self):
        info = {"symbol": "AAPL", "currentPrice": 100.0}
        fields = YFinanceProvider(yf_loader=lambda: _yf(info)).fetch("AAPL")
        assert fields["change_pct"] == 0.0

    def test_vendor_percent_field_is_ignored(self):
        # regularMarketChangePercent is a percent in yfinance 1.x; never used.
        info = {"symbol": "AAPL", "currentPrice": 102.0, "previousClose": 100.0,
                "regularMarketChangePercent": 2.0}
        fields = YFinanceProvider(yf_loader=lambda: _yf(info)).fetch("AAPL")
        assert fields["change_pct"] == pytest.approx(0.02)


_LIVE = {"vix": 17.4, "trend": "bull", "regime": "BULL_LOW_VOL", "regime_raw": "BULL_LOW_VOL"}


class TestObservedMacro:
    def test_skip_env_means_unknown(self, monkeypatch):
        from augur.consensus import macro_features as mf
        monkeypatch.setenv("AUGUR_SKIP_MACRO_FETCH", "1")
        assert mf.observed_macro_features() is None

    def test_fallback_defaults_are_not_observations(self, monkeypatch):
        from augur.consensus import macro_features as mf
        monkeypatch.delenv("AUGUR_SKIP_MACRO_FETCH", raising=False)
        mf.clear_macro_cache()
        with patch.object(mf, "_macro_from_market", return_value=dict(mf._DEFAULT_MACRO)):
            assert mf.observed_macro_features() is None
        mf.clear_macro_cache()

    def test_live_snapshot_is_cached_once(self, monkeypatch):
        from augur.consensus import macro_features as mf
        monkeypatch.delenv("AUGUR_SKIP_MACRO_FETCH", raising=False)
        mf.clear_macro_cache()
        with patch.object(mf, "_macro_from_market", return_value=dict(_LIVE)) as m:
            assert mf.observed_macro_features()["vix"] == 17.4
            mf.observed_macro_features()
            mf.fetch_macro_features()  # the consensus engine's call shares it
        assert m.call_count == 1
        mf.clear_macro_cache()


class TestAttachMarketRegime:
    def _ctx(self):
        ctx = MarketContext(ticker="AAPL", price=100.0)
        setattr(ctx, "data_source", "yfinance")
        return ctx

    def test_live_regime_reaches_context(self):
        from augur import data
        ctx = self._ctx()
        with patch("augur.consensus.macro_features.observed_macro_features",
                   return_value=dict(_LIVE)):
            data._attach_market_regime(ctx)
        assert ctx.vix == 17.4
        assert ctx.market_regime == "BULL_LOW_VOL"
        assert ctx.market_trend == "bull"
        assert ctx.field_availability["vix"] == "live"

    def test_offline_leaves_unknown_and_marks_missing(self):
        from augur import data
        ctx = self._ctx()  # conftest sets AUGUR_SKIP_MACRO_FETCH=1
        data._attach_market_regime(ctx)
        assert ctx.vix is None and ctx.market_regime == "" and ctx.market_trend == ""
        assert ctx.field_availability["vix"] == "missing"
        assert ctx.field_availability["market_regime"] == "missing"

    def test_fetch_error_never_raises(self):
        from augur import data
        ctx = self._ctx()
        with patch("augur.consensus.macro_features.observed_macro_features",
                   side_effect=RuntimeError("boom")):
            data._attach_market_regime(ctx)
        assert ctx.vix is None

    def test_empty_context_is_left_alone(self):
        from augur import data
        ctx = MarketContext(ticker="NOPE")
        setattr(ctx, "data_source", "none")
        with patch("augur.consensus.macro_features.observed_macro_features",
                   return_value=dict(_LIVE)) as m:
            data._attach_market_regime(ctx)
        m.assert_not_called()
        assert ctx.vix is None

    def test_fetch_market_context_attaches_regime(self):
        from augur import data

        class _P:
            name = "fake"

            def fetch(self, ticker):
                return {"price": 100.0, "change_pct": 0.01}

        data.clear_cache()
        with patch.object(data, "_get_providers", return_value=[_P()]), \
             patch.object(data, "_overlay_edgar_fundamentals"), \
             patch("augur.consensus.macro_features.observed_macro_features",
                   return_value=dict(_LIVE)):
            ctx = data.fetch_market_context("ZZZT", force_refresh=True)
        data.clear_cache()
        assert ctx.vix == 17.4 and ctx.market_regime == "BULL_LOW_VOL"
        assert ctx.change_pct == 0.01


def test_no_builtin_persona_reads_the_regime_fields():
    """Adding VIX / regime to the context changes no persona score: none reads
    them yet. Same context with and without the fields scores identically."""
    from augur.registry import _BUILTIN_AGENTS
    import importlib

    base = dict(ticker="AAPL", price=210.0, pe=30.0, roe=0.4, gross_margins=0.45,
                revenue_growth=0.08, rsi=55.0, sma50=200.0, sma200=190.0,
                price_vs_52w_high=-6.0, volume=1e6, change_pct=0.01)
    for aid, (mod, cls) in sorted(_BUILTIN_AGENTS.items()):
        agent = getattr(importlib.import_module(mod), cls)()
        a = agent.analyze(MarketContext(**base))
        b = agent.analyze(MarketContext(**base, vix=35.0, market_regime="BEAR_HIGH_VOL",
                                        market_trend="bear"))
        assert (a.score, a.signal, a.confidence) == (b.score, b.signal, b.confidence), aid
