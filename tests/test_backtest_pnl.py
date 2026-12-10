# -*- coding: utf-8 -*-
"""v14.3: P&L simulation of replayed backtest signals (known answers)."""

import math

import pytest

from augur.backtest import _replay_asset_type as _REAL_REPLAY_ASSET_TYPE
from augur.backtest_pnl import (
    PnLConfig,
    compute_metrics,
    consensus_signals,
    run_pnl,
    simulate,
)


def _dates(n):
    return [f"2024-01-{i + 1:02d}" if i < 31 else f"2024-02-{i - 30:02d}" for i in range(n)]


def _bars(closes, opens=None):
    ds = _dates(len(closes))
    return [{"date": d, "close": c, "open": (opens[i] if opens else None)}
            for i, (d, c) in enumerate(zip(ds, closes))]


def _all(sig, bars, upto=None):
    return {b["date"]: sig for b in bars[: upto if upto is not None else len(bars)]}


@pytest.fixture(autouse=True)
def _equity_asset_type(monkeypatch):
    import augur.backtest as _bt
    monkeypatch.setattr(_bt, "_replay_asset_type", lambda ticker: "equity")


# ---------------------------------------------------------------- known answers

def test_constant_uptrend_always_long_compounds_exactly():
    closes = [100 * 1.01 ** i for i in range(11)]
    bars = _bars(closes)
    sim = simulate(_all("bullish", bars, 10), bars, PnLConfig(cost_bps=0))
    assert sim["fill"] == "next_close"
    # Signal at close 0 executes at close 1 -> earns bars 2..10 = 9 days.
    assert sim["days"][-1]["equity"] == pytest.approx(1.01 ** 9)
    m = compute_metrics(sim["start_date"], sim["days"])
    assert m["max_drawdown"] == 0.0
    assert m["max_drawdown_trough_date"] is None


def test_known_drawdown_with_dates():
    closes = [100, 110, 120, 90, 100, 130]
    opens = [100, 110, 120, 90, 100, 130]
    bars = _bars(closes, opens)
    sim = simulate(_all("bullish", bars, 5), bars, PnLConfig(cost_bps=0))
    assert sim["fill"] == "next_open"
    m = compute_metrics(sim["start_date"], sim["days"])
    # Long from open of bar 1 (110): equity tracks close/110 from then on.
    assert m["total_return"] == pytest.approx(130 / 110 - 1)
    assert m["max_drawdown"] == pytest.approx(90 / 120 - 1)
    ds = _dates(6)
    assert m["max_drawdown_peak_date"] == ds[2]
    assert m["max_drawdown_trough_date"] == ds[3]
    assert m["max_drawdown_recovery_date"] == ds[5]


def test_alternating_signals_with_costs():
    # Flat prices: the only P&L is cost. Long/flat alternating -> a trade
    # every day, turnover 1 each, 10 bps per unit.
    closes = [100.0] * 7
    bars = _bars(closes, [100.0] * 7)
    sigs = {b["date"]: ("bullish" if i % 2 == 0 else "neutral") for i, b in enumerate(bars[:6])}
    sim = simulate(sigs, bars, PnLConfig(cost_bps=10))
    assert sim["trades"] == 6
    assert sim["turnover"] == 6
    assert sim["days"][-1]["equity"] == pytest.approx((1 - 0.001) ** 6)


def test_flip_long_to_short_is_turnover_two():
    bars = _bars([100.0] * 4, [100.0] * 4)
    sigs = {bars[0]["date"]: "bullish", bars[1]["date"]: "bearish", bars[2]["date"]: "bearish"}
    sim = simulate(sigs, bars, PnLConfig(cost_bps=10, bearish="short"))
    assert sim["trades"] == 2
    assert sim["turnover"] == 3  # 0->1, 1->-1
    assert sim["days"][-1]["equity"] == pytest.approx((1 - 0.001) * (1 - 0.002))


def test_short_profits_when_price_falls_and_flat_default_does_not():
    closes = [100, 100, 90, 81]
    bars = _bars(closes, closes)
    sigs = _all("bearish", bars, 3)
    short = simulate(sigs, bars, PnLConfig(cost_bps=0, bearish="short"))
    flat = simulate(sigs, bars, PnLConfig(cost_bps=0))
    # Short from open of bar 1 (100): +10% then +10%.
    assert short["days"][-1]["equity"] == pytest.approx(1.1 * 1.1)
    assert flat["days"][-1]["equity"] == 1.0


def test_overnight_gap_goes_to_old_position():
    # Bar 1 gaps up overnight (100 -> 120 open) then closes at 120.
    # Signal at bar 0 close is bullish: the new long starts at the bar-1 open,
    # so the gap must NOT be earned.
    bars = _bars([100, 120], [100, 120])
    sim = simulate({bars[0]["date"]: "bullish"}, bars, PnLConfig(cost_bps=0))
    assert sim["fill"] == "next_open"
    assert sim["days"][-1]["equity"] == pytest.approx(1.0)
    # Already long coming into the gap -> it is earned.
    bars = _bars([100, 100, 120], [100, 100, 120])
    sim = simulate({bars[0]["date"]: "bullish", bars[1]["date"]: "neutral"}, bars, PnLConfig(cost_bps=0))
    assert sim["days"][-1]["equity"] == pytest.approx(1.2)


def test_missing_open_falls_back_to_next_close():
    bars = _bars([100, 110, 121], [100, 0, 121])  # a 0 open is "missing"
    sim = simulate(_all("bullish", bars, 2), bars, PnLConfig(cost_bps=0))
    assert sim["fill"] == "next_close"
    assert sim["days"][-1]["equity"] == pytest.approx(1.1)


def test_days_without_signal_carry_position():
    bars = _bars([100, 100, 110, 121], [100, 100, 110, 121])
    sim = simulate({bars[0]["date"]: "bullish"}, bars, PnLConfig(cost_bps=0))
    # Only the first bar has a signal; window ends one bar after it.
    assert len(sim["days"]) == 1
    sigs = {bars[0]["date"]: "bullish", bars[2]["date"]: "bullish"}
    sim = simulate(sigs, bars, PnLConfig(cost_bps=0))
    assert sim["carried_days"] == 1
    assert sim["days"][-1]["equity"] == pytest.approx(1.21)


# ---------------------------------------------------------------- no lookahead

def test_future_prices_do_not_change_trade_on_day_t():
    closes = [100, 101, 99, 102, 104, 103, 107]
    bars = _bars(closes, closes)
    sigs = {b["date"]: s for b, s in zip(bars, ["bullish", "neutral", "bullish", "bearish", "bullish", "neutral"])}
    base = simulate(sigs, bars, PnLConfig(cost_bps=5))
    shocked = [dict(b) for b in bars]
    for b in shocked[4:]:
        b["close"] *= 3
        b["open"] *= 0.5
    alt = simulate(sigs, shocked, PnLConfig(cost_bps=5))
    for a, b in list(zip(base["days"], alt["days"]))[:3]:  # bars 1..3
        assert a["position"] == b["position"]
        assert a["equity"] == pytest.approx(b["equity"])


def test_signal_on_day_t_is_not_applied_on_day_t():
    bars = _bars([100, 100, 150], [100, 100, 100])
    # Bullish only on the bar where the price jumps: no gain on that bar.
    sigs = {bars[0]["date"]: "neutral", bars[1]["date"]: "neutral", bars[2]["date"]: "bullish"}
    sim = simulate(sigs, bars, PnLConfig(cost_bps=0))
    assert sim["days"][-1]["equity"] == 1.0


# ---------------------------------------------------------------- benchmark

def test_benchmark_equals_always_long_zero_cost_from_raw_prices():
    closes = [50, 52, 51, 55, 53, 58, 60, 57, 61]
    opens = [50, 51, 52, 54, 54, 57, 59, 58, 60]
    bars = _bars(closes, opens)
    records = [{"date": b["date"], "agent_id": "a", "signal": "bullish"} for b in bars[:-1]]
    out = run_pnl(records, bars, PnLConfig(cost_bps=0))
    expected = closes[-1] / opens[1] - 1  # bought at the first next-bar open
    assert out["strategy"]["total_return"] == pytest.approx(expected, abs=1e-6)
    assert out["benchmark"]["total_return"] == pytest.approx(expected, abs=1e-6)
    assert out["excess_return"] == pytest.approx(0, abs=1e-9)


def test_same_signals_different_prices_give_different_returns():
    # Guard against metrics derived from hit rate / signals alone.
    recs = lambda bars: [{"date": b["date"], "agent_id": "a", "signal": "bullish"} for b in bars[:-1]]  # noqa: E731
    b1 = _bars([100, 101, 102, 103], [100, 101, 102, 103])
    b2 = _bars([100, 105, 110, 120], [100, 105, 110, 120])
    r1 = run_pnl(recs(b1), b1, PnLConfig(cost_bps=0))
    r2 = run_pnl(recs(b2), b2, PnLConfig(cost_bps=0))
    assert r1["strategy"]["total_return"] != r2["strategy"]["total_return"]


# ---------------------------------------------------------------- metrics

def test_sharpe_and_volatility_definitions():
    days = [{"date": f"d{i}", "position": 1, "ret": r, "equity": 0}
            for i, r in enumerate([0.01, -0.005, 0.02, 0.0])]
    eq = 1.0
    for d in days:
        eq *= 1 + d["ret"]
        d["equity"] = eq
    m = compute_metrics("d", days, PnLConfig(risk_free=0.0))
    rets = [0.01, -0.005, 0.02, 0.0]
    mu = sum(rets) / 4
    sd = math.sqrt(sum((r - mu) ** 2 for r in rets) / 3)  # ddof=1
    assert m["volatility"] == pytest.approx(sd * math.sqrt(252))
    assert m["sharpe_ratio"] == pytest.approx(mu / sd * math.sqrt(252))
    assert m["annualized_return"] == pytest.approx(eq ** (252 / 4) - 1)
    assert m["exposure"] == 1.0


def test_always_flat_has_null_sharpe_with_reason():
    bars = _bars([100, 105, 110], [100, 105, 110])
    sim = simulate(_all("neutral", bars, 2), bars)
    m = compute_metrics(sim["start_date"], sim["days"])
    assert m["sharpe_ratio"] is None and "sharpe_note" in m
    assert m["exposure"] == 0.0 and m["total_return"] == 0.0


def test_low_sample_flag_and_no_signal_state():
    bars = _bars([100 + i for i in range(10)], [100 + i for i in range(10)])
    recs = [{"date": b["date"], "agent_id": "a", "signal": "bullish"} for b in bars[:-1]]
    out = run_pnl(recs, bars)
    assert out["status"] == "ok" and out["low_sample"] is True and out["n_bars"] == 9
    assert any("low sample" in w for w in out["warnings"])
    none = run_pnl([], bars)
    assert none["status"] == "no_signals" and none["strategy"] is None
    assert none["benchmark"]["total_return"] == pytest.approx(109 / 101 - 1, abs=1e-6)


def test_consensus_vote_ties_go_neutral_and_errors_ignored():
    recs = [
        {"date": "d1", "agent_id": "a", "signal": "bullish"},
        {"date": "d1", "agent_id": "b", "signal": "bearish"},
        {"date": "d1", "agent_id": "c", "signal": "error"},
        {"date": "d2", "agent_id": "a", "signal": "bullish"},
        {"date": "d2", "agent_id": "b", "signal": "bullish"},
        {"date": "d2", "agent_id": "c", "signal": "neutral"},
    ]
    assert consensus_signals(recs) == {"d1": "neutral", "d2": "bullish"}


def test_config_validation():
    with pytest.raises(ValueError):
        PnLConfig(bearish="sideways")
    with pytest.raises(ValueError):
        PnLConfig(cost_bps=-1)


def test_demo_run_is_labelled_synthetic(tmp_path, monkeypatch):
    from augur.backtest import Backtester, generate_sample_data

    monkeypatch.setattr(Backtester, "RECORDS_DIR", tmp_path)
    monkeypatch.setattr(Backtester, "RECORDS_FILE", tmp_path / "records.jsonl")
    hist, fwd = generate_sample_data("AAPL", 80)
    res = Backtester().run_backtest("AAPL", hist, fwd, data_source="demo")
    assert res.pnl["synthetic"] is True and res.pnl["data_source"] == "demo"
    assert res.pnl["status"] == "ok"
    assert res.pnl["n_bars"] == 79
    assert res.to_dict()["pnl"] is res.pnl
    # Re-run with other settings without replaying the agents.
    short = res.simulate_pnl(PnLConfig(bearish="short", cost_bps=0))
    assert short["config"]["bearish"] == "short"


# ---------------------------------------------------------------- live path (hermetic)

def _live_prices(n):
    out = []
    for i in range(n):
        c = 100.0 * (1.002 ** i)
        out.append({"date": f"D{i:04d}", "open": round(c * 0.995, 4), "high": c * 1.01,
                    "low": c * 0.99, "close": round(c, 4), "volume": 1000})
    return out


def _tmp_bt(tmp_path, monkeypatch):
    from augur.backtest import Backtester

    monkeypatch.setattr(Backtester, "RECORDS_DIR", tmp_path)
    monkeypatch.setattr(Backtester, "RECORDS_FILE", tmp_path / "records.jsonl")
    return Backtester()


def test_live_path_uses_real_bars_and_carries_dropped_days(tmp_path, monkeypatch):
    from unittest.mock import patch

    days = 30
    prices = _live_prices(days + 60 + 260)
    # v14.5: the P&L trades the latest ``days`` signals (ending on the bar
    # before the latest one) and runs to the latest bar; the IC window still
    # ends 60 bars before the latest bar.
    pnl_start = len(prices) - 1 - days
    ic_start = len(prices) - (days + 60)
    dropped = {prices[pnl_start + k]["date"] for k in (5, 6, 12)}

    def fake_edgar(ticker, date_str, price=None):
        return {"insufficient": True} if date_str in dropped else {"pe": 15.0, "roe": 0.2}

    bt = _tmp_bt(tmp_path, monkeypatch)
    with patch("augur.data.fetch_history", return_value=prices), \
         patch("augur.consensus.edgar_fundamentals.fetch_edgar_fundamentals", side_effect=fake_edgar):
        res = bt.run_live_backtest("T", days=days)
    p = res.pnl
    assert p["status"] == "ok" and p["data_source"] == "live" and p["synthetic"] is False
    assert p["fill"] == "next_open"
    assert p["start_date"] == prices[pnl_start]["date"]
    # Window ends on the latest bar, which executes the last signal.
    assert p["end_date"] == prices[-1]["date"]
    assert p["n_bars"] == days
    assert p["withheld_days"] < days  # the fund personas do read technicals
    assert p["carried_days"] == 3
    bench = prices[-1]["close"] / prices[pnl_start + 1]["open"] - 1
    assert p["benchmark"]["total_return"] == pytest.approx(bench, abs=1e-6)
    assert p["low_sample"] is True
    assert p["ic_window"] == {"start_date": prices[ic_start]["date"],
                              "end_date": prices[ic_start + days - 1]["date"], "n_days": days}


def test_live_path_without_any_signal_reports_benchmark_only(tmp_path, monkeypatch):
    from unittest.mock import patch

    days = 20
    prices = _live_prices(days + 60 + 260)
    bt = _tmp_bt(tmp_path, monkeypatch)
    with patch("augur.data.fetch_history", return_value=prices), \
         patch("augur.consensus.edgar_fundamentals.fetch_edgar_fundamentals",
               return_value={"insufficient": True}):
        res = bt.run_live_backtest("T", days=days)
    p = res.pnl
    assert res.records == []
    assert p["status"] == "no_signals" and p["strategy"] is None
    start = len(prices) - 1 - days
    bench = prices[-1]["close"] / prices[start + 1]["open"] - 1
    assert p["benchmark"]["total_return"] == pytest.approx(bench, abs=1e-6)
    assert p["benchmark"]["end_date"] == prices[-1]["date"]
    assert p["benchmark"]["n_bars"] == days


# ---------------------------------------------------------------- CLI / UI text

def test_cli_demo_prints_table_with_flags(tmp_path, monkeypatch):
    from click.testing import CliRunner

    from augur.backtest import Backtester
    from augur.cli import main

    monkeypatch.setattr(Backtester, "RECORDS_DIR", tmp_path)
    monkeypatch.setattr(Backtester, "RECORDS_FILE", tmp_path / "records.jsonl")
    out = CliRunner().invoke(main, ["--lang", "en", "backtest", "AAPL", "--demo", "--days", "30",
                                    "--agents"])
    assert out.exit_code == 0, out.output
    text = out.output
    assert "Buy & hold" in text and "Max drawdown" in text
    assert "demo data: synthetic" in text
    assert "low sample" in text
    import re
    # The whole English run is CJK-free, the IC summary above the table included.
    assert "backtest report" in text and "Average hit rate" in text
    assert not re.search(r"[一-鿿]", text)

    zh = CliRunner().invoke(main, ["--lang", "zh", "backtest", "AAPL", "--demo", "--days", "30"])
    assert zh.exit_code == 0, zh.output
    assert "历史回测报告" in zh.output and "平均命中率" in zh.output

    js = CliRunner().invoke(main, ["backtest", "AAPL", "--demo", "--json", "--cost-bps", "0"])
    assert js.exit_code == 0, js.output
    import json
    payload = json.loads(js.output)
    assert payload["pnl"]["config"]["cost_bps"] == 0 and payload["data_source"] == "demo"


def test_format_pnl_no_signals_is_localized():
    from augur.cli_commands.backtest import format_pnl

    bars = _bars([100, 101, 102], [100, 101, 102])
    p = run_pnl([], bars)
    zh = format_pnl(p, lang="zh")
    en = format_pnl(p, lang="en")
    assert "未实测" in zh and "买入持有" in zh
    en = " ".join(en.split())  # v14.5: notes are wrapped to 80 columns
    assert "not measured" in en and "Buy-and-hold" in en


def test_new_dashboard_keys_in_all_four_locales():
    import re
    from pathlib import Path

    js = (Path(__file__).resolve().parents[1] / "src" / "dashboard" / "static" / "js"
          / "i18n.js").read_text(encoding="utf-8")
    keys = ["backtest-cost-label", "backtest-bearish-label", "backtest-low-sample",
            "backtest-equity-title", "backtest-equity-rule", "backtest-no-signals",
            "backtest-m-total", "backtest-vs-benchmark",
            "backtest-fill-next_open", "backtest-fill-next_close", "backtest-final-capital",
            "backtest-fund-replay"]
    for key in keys:
        assert len(re.findall(rf'"{key}":', js)) == 4, key


# ---------------------------------------------------------------- change_pct in replay

def test_replay_fills_change_pct_as_fraction_without_lookahead(tmp_path, monkeypatch):
    from unittest.mock import patch

    from augur.backtest import _REPLAY_RECORD_FIELDS, _change_pct_as_of

    assert "change_pct" in _REPLAY_RECORD_FIELDS
    prices = _live_prices(5)
    assert _change_pct_as_of(prices, 0) == {}
    expected = prices[3]["close"] / prices[2]["close"] - 1
    assert _change_pct_as_of(prices, 3)["change_pct"] == pytest.approx(expected)
    shocked = [dict(p) for p in prices]
    shocked[4]["close"] *= 2  # a future bar must not matter
    assert _change_pct_as_of(shocked, 3) == _change_pct_as_of(prices, 3)

    days = 10
    prices = _live_prices(days + 60 + 260)
    bt = _tmp_bt(tmp_path, monkeypatch)
    captured = {}

    def fake_run(ticker, hist, fwd, **_kw):
        captured["hist"] = hist

    with patch("augur.data.fetch_history", return_value=prices), \
         patch("augur.consensus.edgar_fundamentals.fetch_edgar_fundamentals",
               return_value={"pe": 15.0}), \
         patch.object(bt, "run_backtest", side_effect=fake_run):
        bt.run_live_backtest("T", days=days)
    start = len(prices) - (days + 60)
    for k, h in enumerate(captured["hist"]):
        i = start + k
        assert h["change_pct"] == pytest.approx(prices[i]["close"] / prices[i - 1]["close"] - 1)
        assert abs(h["change_pct"]) < 0.05  # a fraction, not percent


def test_replay_context_receives_change_pct(tmp_path, monkeypatch):
    from augur.personas.base import MarketContext

    seen = []
    orig = MarketContext.__init__

    def spy(self, *a, **kw):
        orig(self, *a, **kw)
        seen.append(self.change_pct)

    monkeypatch.setattr(MarketContext, "__init__", spy)
    bt = _tmp_bt(tmp_path, monkeypatch)
    hist = [{"date": f"D{i}", "price": 100.0 + i, "change_pct": 0.0123} for i in range(6)]
    fwd = [{"date": f"D{i}", "return_20d": 0.01} for i in range(6)]
    bt.run_backtest("T", hist, fwd)
    assert seen and all(v == pytest.approx(0.0123) for v in seen)



# ---------------------------------------------------------------- funds / non-filers

def _wavy_prices(n):
    out = []
    for i in range(n):
        c = 100.0 * (1.0005 ** i) * (1 + 0.08 * math.sin(i / 9.0))
        out.append({"date": f"D{i:04d}", "open": round(c * 0.997, 4), "high": c * 1.01,
                    "low": c * 0.99, "close": round(c, 4), "volume": 1000})
    return out


def test_fund_replay_is_technical_only_with_fund_personas(tmp_path, monkeypatch):
    from unittest.mock import patch

    from augur.etf import FUND_APPLICABLE_PERSONAS

    days = 80
    prices = _wavy_prices(days + 60 + 260)
    bt = _tmp_bt(tmp_path, monkeypatch)

    def no_edgar(*a, **k):
        raise AssertionError("funds must not look up SEC fundamentals")

    with patch("augur.data.fetch_history", return_value=prices), \
         patch("augur.consensus.edgar_fundamentals.fetch_edgar_fundamentals", side_effect=no_edgar):
        res = bt.run_live_backtest("SPY", days=days, asset_type="etf")
    assert res.asset_type == "etf"
    agents = {r.agent_id for r in res.records}
    assert agents and agents <= set(FUND_APPLICABLE_PERSONAS)
    assert all(r.asset_type == "etf" and r.coverage_confidence is not None for r in res.records)
    p = res.pnl
    assert p["status"] == "ok" and p["asset_type"] == "etf"
    assert p["consensus_method"].startswith("fund rule")
    assert {a["agent_id"] for a in p["agents"]} <= set(FUND_APPLICABLE_PERSONAS)
    assert p["n_bars"] == days
    assert p["withheld_days"] < days  # the fund personas do read technicals


def test_fund_consensus_weights_coverage_and_withholds_below_three():
    recs = [
        {"date": "d1", "agent_id": "dalio", "signal": "bullish", "coverage_confidence": 0.4},
        {"date": "d1", "agent_id": "marks", "signal": "bearish", "coverage_confidence": 1.0},
        {"date": "d1", "agent_id": "soros", "signal": "bullish", "coverage_confidence": 0.4},
        {"date": "d2", "agent_id": "dalio", "signal": "bullish", "coverage_confidence": 1.0},
        {"date": "d2", "agent_id": "marks", "signal": "bullish", "coverage_confidence": 1.0},
    ]
    stats = {}
    out = consensus_signals(recs, fund=True, stats=stats)
    assert out == {"d1": "bearish", "d2": "neutral"}  # 1.0 > 0.8; d2 has 2 readings
    assert stats["withheld_days"] == 1
    # Equity rule: equal weight, so d1 is 2 bullish vs 1 bearish.
    assert consensus_signals(recs)["d1"] == "bullish"


def test_non_filer_is_decided_with_one_lookup(tmp_path, monkeypatch):
    from unittest.mock import patch

    from augur.cli_commands.backtest import format_pnl

    days = 50
    prices = _live_prices(days + 60 + 260)
    bt = _tmp_bt(tmp_path, monkeypatch)
    with patch("augur.data.fetch_history", return_value=prices), \
         patch("augur.consensus.edgar_fundamentals.fetch_edgar_fundamentals",
               return_value={"insufficient": True}) as edgar:
        res = bt.run_live_backtest("0700.HK", days=days)
    assert edgar.call_count == 1
    assert res.records == [] and res.no_signal_reason == "no_sec_annual_report"
    p = res.pnl
    assert p["status"] == "no_signals" and p["reason_code"] == "no_sec_annual_report"
    assert p["benchmark"]["n_bars"] == days
    assert "SEC" in format_pnl(p, lang="zh") and "SEC" in format_pnl(p, lang="en")


def test_replay_asset_type_detection(monkeypatch):
    import augur.data as data

    detect = _REAL_REPLAY_ASSET_TYPE
    monkeypatch.setattr(data, "search_ticker", lambda t: [{"symbol": t, "type": "ETF"}])
    assert detect("SPY") == "etf"
    monkeypatch.setattr(data, "search_ticker", lambda t: [{"symbol": t, "type": "EQUITY"}])
    assert detect("AAPL") == "equity"
    assert detect("510300.SS") == "etf"  # A-share code rule

    def boom(t):
        raise RuntimeError("offline")

    monkeypatch.setattr(data, "search_ticker", boom)
    assert detect("510300.SS") == "etf"
    assert detect("AAPL") == "equity"
