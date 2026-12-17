# -*- coding: utf-8 -*-
"""v15.1 release review: time machine rules for non-US listings.

* the US VIX/SPY regime is not used for any non-US listing or index (A-shares
  and Hong Kong had this rule; Tokyo, Frankfurt, ^N225 ... used the US
  regime);
* ^HSI / ^HSCE are benchmarked against the Hong Kong tracker ETFs, not SPY;
* a Hong Kong listing whose instrument type Yahoo did not report is withheld,
  not read as a stock half panel (an HK ETF has no code rule).

Hermetic: synthetic bars, no network.
"""

from unittest.mock import MagicMock

import pytest

from augur import timemachine as tm
from tests.test_timemachine_core import (  # noqa: F401  (_clean is an autouse fixture)
    _clean, _patch_downloads, make_rows,
)

DATE = "2023-06-01"


@pytest.mark.parametrize("ticker,expected", [
    ("AAPL", True), ("SPY", True), ("BRK.B", True), ("BTC-USD", True), ("^GSPC", True),
    ("^VIX", True), ("600519.SS", False), ("0700.HK", False), ("7203.T", False),
    ("SAP.DE", False), ("VOD.L", False), ("SHOP.TO", False), ("^HSI", False),
    ("^N225", False), ("^GDAXI", False),
])
def test_regime_applies_only_to_us_listings(ticker, expected):
    assert tm.regime_applies(ticker) is expected


def test_hk_index_benchmarks():
    assert tm.benchmark_for("^HSI") == "2800.HK"
    assert tm.benchmark_for("^hsce") == "2828.HK"
    assert tm.benchmark_for("^GSPC") == "SPY"
    assert tm.benchmark_for("0700.HK") == "2800.HK"


@pytest.fixture
def no_regime(monkeypatch):
    """Any regime download fails the test."""
    monkeypatch.setattr(tm, "_macro", MagicMock(side_effect=AssertionError("regime")))
    monkeypatch.setattr(tm, "_download_macro_range",
                        MagicMock(side_effect=AssertionError("regime range")))
    monkeypatch.setattr("augur.consensus.weighting.fetch_macro_features",
                        MagicMock(side_effect=AssertionError("engine regime")))
    monkeypatch.setattr(tm, "_sec_status", MagicMock(side_effect=AssertionError("SEC called")))


@pytest.mark.parametrize("ticker,itype", [("1321.T", "ETF"), ("^N225", "INDEX")])
def test_foreign_fund_and_index_read_without_us_regime(monkeypatch, no_regime, ticker, itype):
    rows, _ = make_rows(base=200.0)
    bench, _ = make_rows(base=400.0)
    _patch_downloads(monkeypatch, {ticker: rows, "SPY": bench},
                     {ticker: {"instrumentType": itype, "currency": "JPY"}},
                     profile={"quote_type": itype})
    r = tm.timemachine(ticker, DATE, lang="en")
    assert r["coverage"] == tm.COVERAGE_FUND
    assert r["consensus"]["regime"] is None
    assert r["consensus"]["regime_not_applied"] is True
    text = tm.render_text(r, "en")
    assert "not used (US VIX/SPY does not describe non-US markets" in text


def test_foreign_strip_marks_regime_not_applied(monkeypatch, no_regime):
    rows, _ = make_rows(base=200.0)
    _patch_downloads(monkeypatch, {"1321.T": rows},
                     {"1321.T": {"instrumentType": "ETF", "currency": "JPY"}},
                     profile={"quote_type": "ETF"})
    r = tm.timemachine_strip("1321.T", "2023-01-01", "2023-06-01")
    assert r["regime_not_applied"] is True
    assert r["regime_unavailable"] is False
    assert any(p.get("consensus_signal") for p in r["points"])


def test_hk_listing_with_unknown_type_is_withheld(monkeypatch, no_regime):
    rows, _ = make_rows(base=20.0)
    _patch_downloads(monkeypatch, {"2800.HK": rows, "3033.HK": rows},
                     {"3033.HK": {"currency": "HKD"},  # no instrumentType
                      "2800.HK": {"instrumentType": "ETF", "currency": "HKD"}})
    r = tm.timemachine("3033.HK", DATE, lang="en")
    assert r["coverage"] == tm.COVERAGE_TYPE_UNKNOWN == "withheld_type_unknown"
    assert r["consensus"] is None and not r["personas"]
    assert "instrument type" in r["coverage_label"]
    assert r["outcomes"] is not None  # the price and what happened afterwards stay
    assert tm.exit_code(r) == 0
    zh = tm.timemachine("3033.HK", DATE, lang="zh")
    assert zh["coverage_label"].startswith("不出结论")
    # With the type reported, the same listing is read (fund path).
    ok = tm.timemachine("2800.HK", DATE, lang="en")
    assert ok["coverage"] == tm.COVERAGE_FUND


def test_a_share_without_type_still_half_panel(monkeypatch, no_regime):
    """A-share ETFs are recognised by code, so an A-share listing without a
    reported type is still a company half panel (only HK is ambiguous)."""
    rows, _ = make_rows(base=1500.0)
    etf, _ = make_rows(base=4.0)
    _patch_downloads(monkeypatch, {"600519.SS": rows, "510300.SS": etf},
                     {"600519.SS": {"currency": "CNY"}, "510300.SS": {"currency": "CNY"}})
    assert tm.timemachine("600519.SS", DATE, lang="en")["coverage"] == tm.COVERAGE_TECH_HALF
    assert tm.timemachine("510300.SS", DATE, lang="en")["coverage"] == tm.COVERAGE_FUND


def test_strip_with_benchmark(monkeypatch):
    """v15.1 (PLAN A5): ``--strip`` takes ``--benchmark`` (was ignored)."""
    from click.testing import CliRunner

    from augur.cli import main

    monkeypatch.setenv("AUGUR_SKIP_MACRO_FETCH", "1")
    rows, _ = make_rows(base=100.0)
    bench, _ = make_rows(base=400.0)
    _patch_downloads(monkeypatch, {"AAPL": rows, "QQQ": bench},
                     {"QQQ": {"instrumentType": "ETF", "currency": "USD"}})
    monkeypatch.setattr(tm, "_sec_status", lambda *a, **k: tm.SecStatus("non_sec"))
    r = tm.timemachine_strip("AAPL", "2023-01-02", "2023-04-03", benchmark="qqq")
    assert r["benchmark"] == "QQQ"
    assert [p["date"] for p in r["benchmark_prices"]] == [p["date"] for p in r["prices"]]
    assert r["benchmark_prices"][0]["close"] > 300
    text = tm.render_strip_text(r, "en")
    assert "QQQ close" in text
    plain = tm.timemachine_strip("AAPL", "2023-01-02", "2023-04-03")
    assert "benchmark" not in plain and "benchmark_prices" not in plain
    with pytest.raises(tm.TimeMachineError):
        tm.timemachine_strip("AAPL", "2023-01-02", "2023-04-03", benchmark="<x>")
    res = CliRunner().invoke(main, ["timemachine", "AAPL", "--date", "2023-01-02",
                                    "--compare", "2023-04-03", "--strip", "--benchmark", "QQQ",
                                    "--lang", "en"])
    assert res.exit_code == 0, res.output
    assert "QQQ close" in res.output
