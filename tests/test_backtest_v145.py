# -*- coding: utf-8 -*-
"""v14.5 backtest correctness and presentation fixes (stream D)."""

import math

import pytest

from augur.backtest import Backtester, generate_sample_data
from augur.backtest_pnl import (
    MARKET_PERIODS_PER_YEAR,
    PnLConfig,
    market_for,
    periods_per_year_for,
)


@pytest.fixture(autouse=True)
def _equity_asset_type(monkeypatch):
    import augur.backtest as _bt
    monkeypatch.setattr(_bt, "_replay_asset_type", lambda ticker: "equity")


def _tmp_bt(tmp_path):
    bt = Backtester()
    bt.RECORDS_DIR = tmp_path
    bt.RECORDS_FILE = tmp_path / "records.jsonl"
    return bt


# ---------------------------------------------------------------- item 6

class TestMarketAnnualisation:
    @pytest.mark.parametrize("ticker,market,ppy", [
        ("AAPL", "us", 252), ("BRK-B", "us", 252), ("SPY", "us", 252),
        ("510300.SS", "cn", 242), ("000858.sz", "cn", 242), ("430047.BJ", "cn", 242),
        ("2800.HK", "hk", 247), ("0700.hk", "hk", 247),
    ])
    def test_market_constants(self, ticker, market, ppy):
        assert market_for(ticker) == market
        assert periods_per_year_for(ticker) == ppy
        assert MARKET_PERIODS_PER_YEAR[market] == ppy

    def test_bare_config_stays_252(self):
        assert PnLConfig().periods_per_year == 252

    def _run(self, tmp_path, ticker, cfg=None):
        hist, fwd = generate_sample_data("AAPL", 120)
        return _tmp_bt(tmp_path).run_backtest(ticker, hist, fwd, data_source="demo",
                                              pnl_config=cfg).pnl

    def test_us_default_is_byte_identical_to_explicit_252(self, tmp_path):
        default = self._run(tmp_path, "AAPL")
        explicit = self._run(tmp_path, "AAPL", PnLConfig())
        assert default == explicit
        assert default["config"]["periods_per_year"] == 252

    @pytest.mark.parametrize("ticker,ppy", [("2800.HK", 247), ("510300.SS", 242)])
    def test_non_us_scales_sharpe_vol_and_annual_return(self, tmp_path, ticker, ppy):
        base = self._run(tmp_path, ticker, PnLConfig(rule="mean_score"))
        local = self._run(tmp_path, ticker, PnLConfig(rule="mean_score",
                                                      periods_per_year=periods_per_year_for(ticker)))
        assert self._run(tmp_path, ticker)["config"]["periods_per_year"] == ppy
        assert local["config"]["periods_per_year"] == ppy
        s0, s1 = base["strategy"], local["strategy"]
        assert s0["sharpe_ratio"] is not None
        scale = math.sqrt(ppy / 252)
        assert s1["sharpe_ratio"] == pytest.approx(s0["sharpe_ratio"] * scale, rel=1e-4)
        assert s1["volatility"] == pytest.approx(s0["volatility"] * scale, rel=1e-4)
        n = local["n_bars"]
        growth = 1 + s0["total_return"]
        assert s1["annualized_return"] == pytest.approx(growth ** (ppy / n) - 1, rel=1e-4)
        # Total return and drawdown do not depend on annualisation.
        assert s1["total_return"] == s0["total_return"]
        assert s1["max_drawdown"] == s0["max_drawdown"]

    def test_cli_states_non_us_annualisation(self):
        from augur.cli_commands.backtest import format_pnl

        pnl = {"status": "ok", "config": {"periods_per_year": 247, "bearish": "flat"},
               "rule": "majority", "fill": "next_close", "start_date": "2026-01-02",
               "end_date": "2026-03-02", "n_bars": 40,
               "strategy": {"total_return": 0.0, "annualized_return": 0.0, "volatility": 0.0,
                            "sharpe_ratio": None, "max_drawdown": 0.0, "exposure": 0.0},
               "benchmark": {"total_return": 0.0, "annualized_return": 0.0, "volatility": 0.0,
                             "sharpe_ratio": None, "max_drawdown": 0.0, "exposure": 1.0}}
        assert "247" in format_pnl(pnl, lang="en")
        pnl["config"]["periods_per_year"] = 252
        assert "252" not in format_pnl(pnl, lang="en")


# ---------------------------------------------------------------- item 1

def _live_prices(n):
    out = []
    for i in range(n):
        c = 100.0 * (1.002 ** i) * (1.0 + 0.01 * ((i * 7) % 5 - 2))
        out.append({"date": f"D{i:04d}", "open": round(c * 0.995, 4), "high": c * 1.01,
                    "low": c * 0.99, "close": round(c, 4), "volume": 1000})
    return out


def _live(tmp_path, days, n_prices, edgar=None):
    from unittest.mock import patch

    prices = _live_prices(n_prices)
    bt = _tmp_bt(tmp_path)
    with patch("augur.data.fetch_history", return_value=prices), \
         patch("augur.consensus.edgar_fundamentals.fetch_edgar_fundamentals",
               side_effect=edgar or (lambda t, d, price=None: {"pe": 15.0, "roe": 0.2})):
        res = bt.run_live_backtest("T", days=days)
    return prices, res, bt


class TestPnlRunsToLatestBar:
    @pytest.mark.parametrize("days", [30, 120])
    def test_ic_window_unchanged_and_pnl_to_latest_bar(self, tmp_path, days):
        prices, res, bt = _live(tmp_path, days, days + 60 + 300)
        ic_start = len(prices) - (days + 60)
        ic_dates = [b["date"] for b in prices[ic_start:ic_start + days]]
        # IC window: the same ``days`` bars as v14.4 (complete 60d forward).
        assert res.dates == ic_dates
        assert {r.date for r in res.records} == set(ic_dates)
        assert all(r.actual_return_60d is not None for r in res.records)
        # P&L window: the latest ``days`` signals, executed through the latest bar.
        p = res.pnl
        assert p["end_date"] == prices[-1]["date"]
        assert p["start_date"] == prices[len(prices) - 1 - days]["date"]
        assert p["n_bars"] == days
        assert p["ic_window"] == {"start_date": ic_dates[0], "end_date": ic_dates[-1],
                                  "n_days": days}
        assert res.to_dict()["ic_window"] == p["ic_window"]
        # Tail readings (no 20d forward return yet) trade but are never scored.
        tail = [r for r in res.pnl_records if r.date > ic_dates[-1]]
        assert tail and {r.date for r in tail} >= {prices[-2]["date"]}
        assert not any(r.date > ic_dates[-1] for r in res.records)
        pnl_dates = {r.date for r in res.pnl_records}
        assert pnl_dates == {b["date"] for b in prices[len(prices) - 1 - days:-1]}

    def test_only_scored_records_are_persisted(self, tmp_path):
        import json

        _, res, bt = _live(tmp_path, 30, 400)
        lines = bt.RECORDS_FILE.read_text().strip().splitlines()
        assert len(lines) == len(res.records)
        assert all(json.loads(x)["actual_return_20d"] is not None for x in lines)
        assert len(res.pnl_records) > 0

    def test_ics_do_not_see_tail_readings(self, tmp_path):
        _, res, bt = _live(tmp_path, 30, 400)
        assert [a.to_dict() for a in bt._calculate_ics(res.records)] == \
            [a.to_dict() for a in res.agent_ics]
        n_agents = len(res.agent_ics)
        assert all(a.total_predictions == len(res.dates) for a in res.agent_ics) and n_agents

    def test_sec_probe_uses_last_pnl_day(self, tmp_path):
        seen = []

        def edgar(t, d, price=None):
            seen.append(d)
            return {"insufficient": True}

        prices, res, _ = _live(tmp_path, 30, 400, edgar)
        assert seen == [prices[-2]["date"]]
        assert res.pnl["status"] == "no_signals"
        assert res.pnl["benchmark"]["end_date"] == prices[-1]["date"]

    def test_direct_run_backtest_keeps_legacy_pnl(self, tmp_path):
        hist, fwd = generate_sample_data("AAPL", 80)
        res = _tmp_bt(tmp_path).run_backtest("AAPL", hist, fwd, data_source="demo")
        assert res.pnl_records is None
        assert "ic_window" not in res.pnl


# ---------------------------------------------------------------- item 8

def _cli_lines(text):
    from augur.cli_commands.backtest import _width
    return [(_width(line), line) for line in text.splitlines()]


class TestCliWidth:
    @pytest.mark.parametrize("lang", ["zh", "en"])
    @pytest.mark.parametrize("rule", ["majority", "mean_score", "net_vote", "agreement"])
    @pytest.mark.parametrize("asset", ["equity", "etf"])
    def test_pnl_text_fits_80_columns(self, tmp_path, lang, rule, asset):
        from augur.cli_commands.backtest import format_pnl

        hist, fwd = generate_sample_data("AAPL", 40)
        res = _tmp_bt(tmp_path).run_backtest(
            "2800.HK", hist, fwd, data_source="demo", asset_type=asset,
            pnl_config=PnLConfig(rule=rule, bearish="short", periods_per_year=247))
        pnl = dict(res.pnl)
        pnl["sec_entity"] = "EXXON MOBIL CORP (CIK 34088), predecessor of EXXON MOBIL CORP (CIK 2075543)"
        pnl["ic_window"] = {"start_date": "2025-04-02", "end_date": "2026-09-16", "n_days": 365}
        assert pnl["low_sample"] and pnl["status"] == "ok"
        text = format_pnl(pnl, show_agents=True, lang=lang)
        too_wide = [x for x in _cli_lines(text) if x[0] > 80]
        assert not too_wide, too_wide
        assert "2025-04-02" in text  # the IC window is stated

    @pytest.mark.parametrize("lang", ["zh", "en"])
    def test_no_signals_text_fits_80_columns(self, lang):
        from augur.backtest_pnl import run_pnl
        from augur.cli_commands.backtest import format_pnl

        bars = [{"date": f"2026-01-{d:02d}", "close": 100 + d, "open": 100 + d} for d in range(1, 30)]
        pnl = run_pnl([], bars, PnLConfig(), no_signal_reason="no_sec_annual_report")
        text = format_pnl(pnl, lang=lang)
        assert not [x for x in _cli_lines(text) if x[0] > 80]
        assert "2026-01-29" in text  # benchmark window stated

    @pytest.mark.parametrize("lang", ["zh", "en"])
    def test_ic_summary_labels_and_width(self, tmp_path, lang):
        from augur.backtest import format_ic_summary

        hist, fwd = generate_sample_data("AAPL", 40)
        res = _tmp_bt(tmp_path).run_backtest("AAPL", hist, fwd, data_source="demo")
        text = format_ic_summary(res.agent_ics, res.consensus_ic, "AAPL", lang)
        assert not [x for x in _cli_lines(text) if x[0] > 80]
        assert "Agent" not in text and "TOP" not in text and "BOTTOM" not in text
        key = "IC 20d" if lang == "zh" else "20d IC"
        assert sum(key in ln for ln in text.splitlines()) == 2  # top and bottom say "by IC"
        if lang == "zh":
            assert "大师总数" in text

    def test_bottom_three_are_lowest_ic(self, tmp_path):
        hist, fwd = generate_sample_data("AAPL", 40)
        res = _tmp_bt(tmp_path).run_backtest("AAPL", hist, fwd, data_source="demo")
        ics = [a.ic_20d for a in res.agent_ics]
        assert ics == sorted(ics, reverse=True)

    @pytest.mark.parametrize("lang", ["zh", "en"])
    def test_demo_cli_fits_80_columns(self, tmp_path, monkeypatch, lang):
        from click.testing import CliRunner

        from augur.cli_commands.backtest import backtest_cmd

        monkeypatch.setenv("AUGUR_LANG", lang)
        out = CliRunner().invoke(backtest_cmd, ["2800.HK", "--demo", "--days", "90",
                                                "--rule", "mean_score", "--agents"]).output
        assert "IC" in out
        assert not [x for x in _cli_lines(out) if x[0] > 80]


def test_wrap_breaks_cjk_and_ascii():
    from augur.cli_commands.backtest import _width, _wrap

    zh = "回测" * 60
    en = " ".join(["word"] * 40)
    for text in (zh, en, "x" * 200):
        out = _wrap(text)
        assert all(_width(ln) <= 80 for ln in out.splitlines())
        assert out.replace("\n", "").replace(" ", "") == text.replace(" ", "")


# ---------------------------------------------------------------- items 2-4 (dashboard)

class TestDashboardRoute:
    @pytest.fixture
    def client(self):
        from fastapi.testclient import TestClient

        from dashboard.app import app
        return TestClient(app)

    def _get(self, client, tmp_path, url):
        from unittest.mock import patch

        prices, res, _ = _live(tmp_path, 120, 500)
        with patch("augur.backtest.Backtester") as MockBT, \
             patch("augur.optional_deps.is_available", return_value=True):
            MockBT.return_value.run_live_backtest.return_value = res
            data = client.get(url).json()
        return prices, res, data

    def test_timeline_is_latest_50_and_windows_are_stated(self, client, tmp_path):
        prices, res, data = self._get(client, tmp_path,
                                      "/api/backtest/run?ticker=T&days=120&strategy=kelly")
        tl = data["signals_timeline"]
        assert len(tl) == 50
        dates = [x["date"] for x in tl]
        assert dates == sorted(dates, reverse=True)
        # Newest reading = the last signal bar (the one before the latest bar).
        assert dates[0] == prices[-2]["date"]
        assert data["ic_window"]["n_days"] == 120
        assert data["pnl_window"]["end_date"] == prices[-1]["date"]
        assert data["pnl_window"]["n_bars"] == 120

    def test_strategy_param_and_key_are_gone(self, client, tmp_path):
        # v15: removed; an old client's ?strategy= is an unknown query param.
        _, _, a = self._get(client, tmp_path, "/api/backtest/run?ticker=T&days=120&strategy=kelly")
        _, _, b = self._get(client, tmp_path, "/api/backtest/run?ticker=T&days=120")
        assert a["pnl"] == b["pnl"] and a["metrics"] == b["metrics"]
        assert "strategy" not in a

    def test_hit_rate_is_labelled_as_masters_mean(self, client, tmp_path):
        _, res, data = self._get(client, tmp_path, "/api/backtest/run?ticker=T&days=120")
        m = data["metrics"]
        mean = sum(a.hit_rate for a in res.agent_ics) / len(res.agent_ics)
        assert m["avg_master_hit_rate"] == pytest.approx(mean, abs=1e-4)
        assert "win_rate" not in m  # v15: deprecated alias removed


def test_template_has_no_sizing_dropdown_and_honest_hit_rate_label():
    from pathlib import Path

    html = (Path(__file__).resolve().parents[1] / "src" / "dashboard" / "templates"
            / "backtest.html").read_text(encoding="utf-8")
    assert 'id="bt-strategy"' not in html and "bt-strategy" not in html
    assert "strategy=" not in html
    assert 'data-i18n="backtest-metric-hitrate"' in html
    assert "backtest-metric-winrate" not in html
