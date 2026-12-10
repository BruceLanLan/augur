# -*- coding: utf-8 -*-
"""v14.2: replayed contexts carry the 52-week range and the 200-day average.

Live contexts get ``price_vs_52w_high`` / ``price_vs_52w_low`` / ``sma200``
from the vendor; replays compute equivalents from the bars up to the replayed
day. Hermetic: fetch_history / EDGAR / the agent registry are patched.
"""

import math
import random
from pathlib import Path
from unittest.mock import patch

import pytest

from augur.backtest import (
    LONG_WINDOW_52W,
    LONG_WINDOW_SMA200,
    TECHNICALS_WINDOW,
    Backtester,
    _long_window_fields,
    _record_to_market_context,
    _REPLAY_RECORD_FIELDS,
    fetch_ticker_replay_records,
)
from augur.personas.base import AgentResponse, SignalType



@pytest.fixture(autouse=True)
def _equity_asset_type(monkeypatch):
    """v14.3: run_live_backtest detects the asset type once (network);
    these replays are equities."""
    import augur.backtest as _bt
    monkeypatch.setattr(_bt, "_replay_asset_type", lambda ticker: "equity")



def _prices(n: int, seed: int = 7):
    r = random.Random(seed)
    c = 100.0
    out = []
    for i in range(n):
        c *= math.exp(r.gauss(0.0004, 0.015))
        out.append({"date": f"D{i:05d}", "open": c, "high": c * 1.01,
                    "low": c * 0.99, "close": c, "volume": 1000})
    return out


class _SpyAgent:
    agent_id = "spy"

    def __init__(self):
        self.contexts = []

    def analyze(self, ctx):
        self.contexts.append(ctx)
        return AgentResponse(agent_id="spy", agent_name="Spy", signal=SignalType.NEUTRAL,
                             confidence=0.5, score=5.0, reasoning="")


def _tmp_bt(tmp_path: Path) -> Backtester:
    bt = Backtester()
    bt.RECORDS_DIR = tmp_path
    bt.RECORDS_FILE = tmp_path / "records.jsonl"
    return bt


class TestLongWindowFields:
    def test_values_match_hand_computation(self):
        prices = _prices(300)
        i = 280
        out = _long_window_fields(prices, i)
        window = prices[i - LONG_WINDOW_52W + 1:i + 1]
        hi = max(b["high"] for b in window)
        lo = min(b["low"] for b in window)
        close = prices[i]["close"]
        assert out["price_vs_52w_high"] == pytest.approx((close / hi - 1) * 100)
        assert out["price_vs_52w_low"] == pytest.approx((close / lo - 1) * 100)
        sma = sum(b["close"] for b in prices[i - 199:i + 1]) / 200
        assert out["sma200"] == pytest.approx(sma)
        # percent, like the provider: at or below the high, at or above the low
        assert out["price_vs_52w_high"] <= 0 <= out["price_vs_52w_low"]

    def test_no_look_ahead(self):
        prices = _prices(300)
        before = _long_window_fields(prices, 260)
        spiked = [dict(b) for b in prices]
        for b in spiked[261:]:
            b["high"] = b["close"] = b["low"] = 10_000.0
        assert _long_window_fields(spiked, 260) == before

    def test_short_history_omits_fields_instead_of_zero(self):
        prices = _prices(250)
        assert _long_window_fields(prices, LONG_WINDOW_SMA200 - 2) == {}
        out = _long_window_fields(prices, LONG_WINDOW_SMA200 - 1)
        assert set(out) == {"sma200"}
        out = _long_window_fields(_prices(260), LONG_WINDOW_52W - 1)
        assert set(out) == {"sma200", "price_vs_52w_high", "price_vs_52w_low"}

    def test_close_stands_in_for_missing_high_low(self):
        prices = [{"date": f"D{i}", "close": 100.0 + i} for i in range(LONG_WINDOW_52W)]
        out = _long_window_fields(prices, LONG_WINDOW_52W - 1)
        assert out["price_vs_52w_high"] == pytest.approx(0.0)
        assert out["price_vs_52w_low"] == pytest.approx((351.0 / 100.0 - 1) * 100)

    def test_fields_are_replayable(self):
        for k in ("price_vs_52w_high", "price_vs_52w_low", "sma200"):
            assert k in _REPLAY_RECORD_FIELDS


class TestReplayPaths:
    def test_live_backtest_gets_long_window_without_shifting_days(self, tmp_path):
        days = 10
        prices = _prices(days + 60 + LONG_WINDOW_52W + 30)
        bt = _tmp_bt(tmp_path)
        captured = {}

        def fake_run(ticker, hist, fwd, data_source="unknown", **_kw):
            captured["hist"] = hist

        with patch("augur.data.fetch_history", return_value=prices) as fh, \
             patch("augur.consensus.edgar_fundamentals.fetch_edgar_fundamentals",
                   return_value={"pe": 20.0}), \
             patch.object(bt, "run_backtest", side_effect=fake_run):
            bt.run_live_backtest("T", days=days)

        # 10 days + 60 forward + 251 warm-up bars need more than one year
        assert fh.call_args.kwargs.get("period") == "2y"
        hist = captured["hist"]
        # Same replayed days as before: the `days` bars ending 60 bars before the last
        assert [h["date"] for h in hist] == [p["date"] for p in prices[-(days + 60):-60]]
        idx = len(prices) - (days + 60)
        expected = _long_window_fields(prices, idx)
        assert hist[0]["sma200"] == pytest.approx(expected["sma200"])
        assert hist[0]["price_vs_52w_high"] == pytest.approx(expected["price_vs_52w_high"])
        # technicals still use the 63-bar production window
        from augur.data import calculate_technicals
        tech = calculate_technicals(prices[idx - TECHNICALS_WINDOW + 1:idx + 1])
        assert hist[0]["rsi"] == tech["rsi"]

    def test_run_backtest_puts_fields_on_context(self, tmp_path):
        spy = _SpyAgent()
        day = {"date": "2025-01-02", "price": 100.0, "price_vs_52w_high": -12.5,
               "price_vs_52w_low": 30.0, "sma200": 95.0}
        hist = [dict(day, date=f"2025-01-{d:02d}") for d in range(2, 8)]
        fwd = [{"date": h["date"], "return_5d": 0.0, "return_20d": 0.01, "return_60d": 0.02}
               for h in hist]
        with patch("augur.registry.AgentRegistry.get_all", return_value=[spy]):
            _tmp_bt(tmp_path).run_backtest("T", hist, fwd)
        ctx = spy.contexts[0]
        assert ctx.price_vs_52w_high == -12.5
        assert ctx.price_vs_52w_low == 30.0
        assert ctx.sma200 == 95.0

    def test_replay_records_and_context(self):
        prices = _prices(320)
        start, end = prices[280]["date"], prices[290]["date"]
        with patch("augur.data.fetch_history", return_value=prices), \
             patch("augur.consensus.edgar_fundamentals.fetch_edgar_fundamentals",
                   return_value={"pe": 20.0}):
            recs = fetch_ticker_replay_records("T", start, end)
        assert recs[0]["sma200"] == pytest.approx(_long_window_fields(prices, 280)["sma200"])
        ctx = _record_to_market_context("T", recs[0])
        assert ctx.sma200 == recs[0]["sma200"]
        assert ctx.field_availability["price_vs_52w_high"] == "replay"

    def test_early_replay_record_leaves_fields_unknown(self):
        prices = _prices(150)
        with patch("augur.data.fetch_history", return_value=prices), \
             patch("augur.consensus.edgar_fundamentals.fetch_edgar_fundamentals",
                   return_value={"pe": 20.0}):
            recs = fetch_ticker_replay_records("T", prices[100]["date"], prices[105]["date"])
        assert recs and "sma200" not in recs[0] and "price_vs_52w_high" not in recs[0]
        ctx = _record_to_market_context("T", recs[0])
        assert ctx.sma200 == 0 and "sma200" not in ctx.field_availability
