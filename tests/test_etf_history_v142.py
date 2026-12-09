# -*- coding: utf-8 -*-
"""v14.2: ETF premium/discount history (A-share) and trailing returns (yfinance funds).

All network responses are recorded live (see ``_source`` in the fixture).
510050 paid a 0.052 CNY dividend (ex 2026-12-02) inside the window, which is
what makes the adjusted-vs-raw close question observable.
"""
import json
from pathlib import Path
from unittest.mock import MagicMock

import pandas as pd
import pytest

from augur.datasources import cn_fund_nav_history as hs
from augur.datasources import yfinance_provider as yp
from augur.datasources.fund_profile import (
    fetch_fund_performance,
    last_event_date,
    parse_fund_performance,
    premium_history_stats,
)
from augur.etf import ETF_PROFILE_KEYS, assess_etf, etf_overview_lines

FIX = json.loads((Path(__file__).parent / "fixtures" / "etf_history_v142.json").read_text(encoding="utf-8"))
RAW = [tuple(x) for x in FIX["closes_510050_raw"]]
ADJ = [tuple(x) for x in FIX["closes_510050_adjusted"]]


@pytest.fixture
def data_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("AUGUR_DATA_DIR", str(tmp_path))
    return tmp_path


@pytest.fixture
def served(monkeypatch):
    """Serve the recorded pages; returns the list of requested params."""
    calls = []

    def fake(params):
        calls.append(dict(params))
        return FIX["lsjz_510050_pages"][params["pageIndex"] - 1]

    monkeypatch.setattr(hs, "_http_get_json", fake)
    return calls


def _rows():
    return [r for page in FIX["lsjz_510050_pages"] for r in hs.parse_lsjz_page(page)]


# ---------------- Eastmoney parser / fetcher ----------------


def test_parse_page_reads_dated_navs_and_distribution_flag():
    rows = hs.parse_lsjz_page(FIX["lsjz_510050_pages"][0])
    assert len(rows) == 20
    assert rows[0] == {"date": "2026-12-08", "nav": 2.8893, "event": False, "split": False}
    assert [r["date"] for r in rows if r["event"]] == ["2026-12-02"]


@pytest.mark.parametrize("payload", [
    FIX["lsjz_no_referer"],          # real error body: "Data" is a string
    {}, None, "not json", {"Data": {"LSJZList": "x"}},
    {"Data": {"LSJZList": [{"FSRQ": "bad", "DWJZ": "1"}, {"FSRQ": "2026-01-02", "DWJZ": ""}]}},
])
def test_parse_page_is_defensive(payload):
    assert hs.parse_lsjz_page(payload) == []


def test_fetch_paginates_sorts_and_caches(data_dir, served):
    rows = hs.fetch_cn_nav_history("510050.SS")
    assert [c["pageIndex"] for c in served] == [1, 2, 3]
    assert all(c["pageSize"] == 20 and c["fundCode"] == "510050" for c in served)
    assert len(rows) == 60
    assert rows[0]["date"] < rows[-1]["date"] == "2026-12-08"
    assert (data_dir / "fund_nav_cache" / "510050.json").exists()

    served.clear()
    assert hs.fetch_cn_nav_history("510050.SS") == rows
    assert served == [], "a fresh cache must not hit the network"


def test_fetch_falls_back_to_stale_cache_offline(data_dir, served, monkeypatch):
    rows = hs.fetch_cn_nav_history("510050.SS")
    monkeypatch.setattr(hs, "CACHE_TTL_SECONDS", -1)  # everything is stale

    def down(params):
        raise OSError("network down")

    monkeypatch.setattr(hs, "_http_get_json", down)
    assert hs.fetch_cn_nav_history("510050.SS") == rows


def test_fetch_without_cache_or_network_is_empty(data_dir, monkeypatch):
    monkeypatch.setattr(hs, "_http_get_json", lambda p: (_ for _ in ()).throw(OSError("down")))
    assert hs.fetch_cn_nav_history("510050.SS") == []
    assert hs.fetch_cn_nav_history("SPY") == []
    assert hs.fetch_cn_nav_history("600519.SS") == []


# ---------------- premium history ----------------


def test_raw_closes_give_a_flat_premium_series():
    stats = premium_history_stats(_rows(), RAW)
    # yfinance has no 2026-12-08 bar for 510050, so 59 of 60 NAV dates line up
    # at most; the window starts with the 3-month history.
    assert 50 <= stats["premium_hist_days"] <= 60
    assert stats["premium_hist_days_above"] == 0
    assert abs(stats["premium_hist_mean_pct"]) < 0.3
    assert stats["premium_hist_max_abs_pct"] < 1.0
    assert stats["premium_hist_start"] < stats["premium_hist_end"]


def test_adjusted_closes_fake_a_persistent_discount_unless_cut_after_the_dividend():
    naive = premium_history_stats(_rows(), ADJ)
    assert naive["premium_hist_days_above"] > 40, "the dividend adjustment shows up as a ~1.8% discount"
    assert assess_etf(naive, lang="en"), "which would be flagged - hence raw closes"

    cut = last_event_date(pd.DataFrame(
        {"Close": [c for _, c in ADJ],
         "Dividends": [dict(map(tuple, FIX["dividends_510050"])).get(d, 0.0) for d, _ in ADJ]},
        index=pd.DatetimeIndex([pd.Timestamp(d) for d, _ in ADJ])))
    assert cut == "2026-12-02"
    safe = premium_history_stats(_rows(), ADJ, after=cut)
    assert safe["premium_hist_start"] > cut
    assert safe["premium_hist_days_above"] == 0


def test_premium_history_needs_overlapping_dates():
    assert premium_history_stats(_rows(), []) == {}
    assert premium_history_stats([], RAW) == {}
    assert premium_history_stats([{"date": "2026-12-03", "nav": 2.0}], [("2026-12-03", 2.05)]) == {
        "premium_hist_days": 1, "premium_hist_start": "2026-12-03", "premium_hist_end": "2026-12-03",
        "premium_hist_mean_pct": pytest.approx(2.5), "premium_hist_max_abs_pct": pytest.approx(2.5),
        "premium_hist_days_above": 1,
    }


# ---------------- assess_etf / CLI block ----------------


def _hist(days, above, mean=1.4):
    return {"premium_hist_days": days, "premium_hist_days_above": above,
            "premium_hist_mean_pct": mean, "premium_hist_max_abs_pct": 2.0,
            "premium_hist_start": "2026-09-09", "premium_hist_end": "2026-12-07"}


def test_persistent_premium_is_flagged_only_with_enough_history():
    en = assess_etf(_hist(58, 40), lang="en")
    assert en == ["Persistent premium: |premium| > 1% on 40 of 58 sessions (2026-09-09..2026-12-07, mean +1.40%)"]
    assert assess_etf(_hist(58, 40, mean=-1.2))[0].startswith("持续折价")
    assert assess_etf(_hist(58, 28), lang="en") == []    # under half the sessions
    assert assess_etf(_hist(15, 15), lang="en") == []    # too little history


def test_new_keys_are_part_of_the_contract():
    for key in ("premium_hist_days", "premium_hist_mean_pct", "premium_hist_max_abs_pct",
                "premium_hist_days_above", "return_ytd_pct", "return_1y_pct",
                "return_3y_ann_pct", "return_5y_ann_pct", "returns_as_of"):
        assert key in ETF_PROFILE_KEYS


def _ctx(etf, currency="CNY"):
    ctx = MagicMock()
    ctx.etf, ctx.currency, ctx.company_name = etf, currency, ""
    return ctx


def test_overview_lines_show_history_and_returns():
    lines = etf_overview_lines(_ctx({**_hist(58, 0, mean=-0.05), "premium_hist_max_abs_pct": 0.54}))
    row = next(ln for ln in lines if ln.strip().startswith("Premium 58d"))
    assert "mean -0.05%" in row and "max |0.54|%" in row and "0 days > 1%" in row

    perf = parse_fund_performance(FIX["spy_fund_performance"])
    lines = etf_overview_lines(_ctx(perf, "USD"))
    row = next(ln for ln in lines if ln.strip().startswith("Total return"))
    assert row.split("Total return")[1].strip() == (
        "YTD +6.6%, 1y +6.3%, 3y ann. +17.7%, 5y ann. +10.5% (as of 2026-12-07)")
    assert not any("Premium " in ln and "d " in ln for ln in lines)


# ---------------- yfinance fundPerformance ----------------


def test_fund_performance_uses_only_the_overview_block():
    out = parse_fund_performance(FIX["spy_fund_performance"])
    assert out == {
        "return_ytd_pct": pytest.approx(6.57837),
        "return_1y_pct": pytest.approx(6.3028306),
        "return_3y_ann_pct": pytest.approx(17.73037),
        "return_5y_ann_pct": pytest.approx(10.4909204),
        "returns_as_of": "2026-12-07",
    }
    # trailingReturns.ytd (8.33%) disagrees with the price history and is ignored
    assert FIX["spy_fund_performance"]["trailingReturns"]["ytd"] * 100 != pytest.approx(out["return_ytd_pct"])


@pytest.mark.parametrize("module", [None, {}, {"performanceOverview": {"ytdReturnPct": 0.1}},
                                    {"performanceOverview": {"asOfDate": "x", "ytdReturnPct": 0.1}}])
def test_fund_performance_without_as_of_date_is_dropped(module):
    assert parse_fund_performance(module) == {}


def test_fetch_fund_performance_degrades_silently():
    class NoData:
        pass

    class Raises:
        class _data:
            @staticmethod
            def get_raw_json(url, params=None):
                raise RuntimeError("HTTP Error 404")

    assert fetch_fund_performance(NoData(), "SPY") == {}
    assert fetch_fund_performance(Raises(), "510300.SS") == {}
    assert fetch_fund_performance(MagicMock(), "SPY") == {}

    class Ok:
        class _data:
            @staticmethod
            def get_raw_json(url, params=None):
                assert params["modules"] == "fundPerformance"
                return {"quoteSummary": {"result": [{"fundPerformance": FIX["spy_fund_performance"]}]}}

    assert fetch_fund_performance(Ok(), "SPY")["returns_as_of"] == "2026-12-07"


# ---------------- provider wiring ----------------


def _frame(bars, dividends=None):
    idx = pd.DatetimeIndex([pd.Timestamp(d) for d, _ in bars])
    df = pd.DataFrame({"Close": [c for _, c in bars]}, index=idx)
    if dividends is not None:
        df["Dividends"] = [dividends.get(d, 0.0) for d, _ in bars]
    return df


def test_provider_uses_unadjusted_closes(monkeypatch):
    monkeypatch.setattr(hs, "fetch_cn_nav_history", lambda t: _rows())
    stock = MagicMock()
    stock.history.side_effect = lambda **kw: _frame(RAW if kw.get("auto_adjust") is False else ADJ)
    etf = {"nav": 2.8893, "source": "yfinance+sina"}
    yp.YFinanceProvider._apply_cn_premium_history("510050.SS", stock, _frame(ADJ), etf)
    assert etf["premium_hist_days_above"] == 0 and etf["premium_hist_days"] > 50
    assert etf["source"] == "yfinance+sina+eastmoney"


def test_provider_cuts_adjusted_closes_after_the_last_distribution(monkeypatch):
    monkeypatch.setattr(hs, "fetch_cn_nav_history", lambda t: _rows())
    stock = MagicMock()
    stock.history.side_effect = RuntimeError("no unadjusted history")
    etf = {"nav": 2.8893}
    hist = _frame(ADJ, dividends={"2026-12-02": 0.052})
    yp.YFinanceProvider._apply_cn_premium_history("510050.SS", stock, hist, etf)
    assert etf["premium_hist_start"] > "2026-12-02"
    assert etf["premium_hist_days_above"] == 0


def test_provider_ignores_sessions_before_a_split(monkeypatch):
    """Yahoo's unadjusted closes are split-adjusted; the NAV before a split is not."""
    navs = [{"date": d, "nav": c * (2 if d <= "2026-11-20" else 1), "event": False, "split": False}
            for d, c in RAW]
    monkeypatch.setattr(hs, "fetch_cn_nav_history", lambda t: navs)
    raw = _frame(RAW)
    raw["Stock Splits"] = [2.0 if d == "2026-11-20" else 0.0 for d, _ in RAW]
    stock = MagicMock()
    stock.history.return_value = raw
    etf = {"nav": 2.8893}
    yp.YFinanceProvider._apply_cn_premium_history("510050.SS", stock, _frame(ADJ), etf)
    assert etf["premium_hist_start"] > "2026-11-20"
    assert etf["premium_hist_days_above"] == 0

    # The same split announced only by Eastmoney ("折算") is honoured too.
    navs = [{**n, "split": n["date"] == "2026-11-20"} for n in navs]
    stock.history.return_value = _frame(RAW)
    etf = {"nav": 2.8893}
    yp.YFinanceProvider._apply_cn_premium_history("510050.SS", stock, _frame(ADJ), etf)
    assert etf["premium_hist_start"] > "2026-11-20"


def test_parse_page_marks_share_conversions_as_splits():
    page = {"Data": {"LSJZList": [{"FSRQ": "2026-11-20", "DWJZ": "1.0", "FHSP": "每份基金份额折算1.5份"}]}}
    assert hs.parse_lsjz_page(page)[0]["split"] is True


def test_provider_without_nav_history_adds_nothing(monkeypatch):
    monkeypatch.setattr(hs, "fetch_cn_nav_history", lambda t: [])
    etf = {"nav": 2.8893, "source": "yfinance+sina"}
    yp.YFinanceProvider._apply_cn_premium_history("510050.SS", MagicMock(), _frame(RAW), etf)
    assert etf == {"nav": 2.8893, "source": "yfinance+sina"}


def test_dashboard_payload_passes_new_keys_through():
    from dashboard.etf_overview import build_etf_overview

    ctx = MagicMock()
    ctx.asset_type, ctx.currency = "etf", "USD"
    ctx.etf = {**_hist(58, 3), **parse_fund_performance(FIX["spy_fund_performance"])}
    ov = build_etf_overview(ctx)
    assert ov["premium_hist_days"] == 58 and ov["premium_hist_start"] == "2026-09-09"
    assert ov["return_ytd_pct"] == pytest.approx(6.57837) and ov["returns_as_of"] == "2026-12-07"
