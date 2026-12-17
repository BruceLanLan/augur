# -*- coding: utf-8 -*-
"""v14.5.2: replayed SEC valuation ratios across stock splits.

SEC per-share and share-count figures are on the share basis of their
filing date; the replay used to divide a split- and dividend-adjusted price
by them, so NVDA's market cap as of 2025-01-15 came out 334B instead of
~3.3T. Fixture values are the real EDGAR / Yahoo figures (see
docs/SPLIT_ADJUSTED_FUNDAMENTALS.md). Hermetic: client, split history and
unadjusted closes are patched.
"""

from __future__ import annotations

from datetime import date, timedelta
from unittest.mock import patch

import pytest

from augur.consensus import edgar_fundamentals as ef

_REAL_FETCH = ef.fetch_edgar_fundamentals
_REAL_SPLITS = ef.fetch_split_history


@pytest.fixture(autouse=True)
def _real_fetch(disable_edgar_overlay_by_default, no_split_history_by_default, monkeypatch):
    monkeypatch.setattr(ef, "fetch_edgar_fundamentals", _REAL_FETCH)
    ef.reset_edgar_client()
    yield
    ef.reset_edgar_client()


def _rec(end, val, filed, start=None):
    r = {"end": end, "val": val, "filed": filed, "form": "10-K", "fp": "FY",
         "accn": "0000000000-00-000000", "fy": 2024}
    if start:
        r["start"] = start
    return r


def _facts(concepts):
    return {"cik": 1, "entityName": "TEST CO",
            "facts": {"us-gaap": {t: {"units": {"USD": rs}} for t, rs in concepts.items()}}}


def _client(facts):
    return patch.multiple(ef.EdgarClient, get_cik=lambda self, t: 1,
                          get_company_facts=lambda self, t: facts)


def _splits(monkeypatch, splits):
    monkeypatch.setattr(ef, "fetch_split_history", lambda ticker: list(splits))


# NVDA FY2024 (ended 2024-01-28) as filed 2024-02-21, before the 10:1 split
# of 2024-06-10; the 10-K filed 2025-02-26 restates the EPS to 1.19.
NVDA_SPLITS = [("2021-07-20", 4.0), ("2024-06-10", 10.0)]


def _nvda_facts(restated_eps=1.19):
    s = "2023-01-30"
    return _facts({
        "NetIncomeLoss": [_rec("2024-01-28", 29760e6, "2024-02-21", start=s),
                          _rec("2024-01-28", 29760e6, "2025-02-26", start=s)],
        # Restated record listed first: list order must not decide.
        "EarningsPerShareDiluted": [_rec("2024-01-28", restated_eps, "2025-02-26", start=s),
                                    _rec("2024-01-28", 11.93, "2024-02-21", start=s)],
        "StockholdersEquity": [_rec("2024-01-28", 42978e6, "2024-02-21")],
        "CommonStockSharesOutstanding": [_rec("2024-01-28", 24643e6, "2025-02-26"),
                                         _rec("2024-01-28", 2464e6, "2024-02-21")],
    })


class TestSplitContinuity:
    def test_nvda_market_cap_and_pe_continuous_across_split(self, monkeypatch):
        _splits(monkeypatch, NVDA_SPLITS)
        with _client(_nvda_facts()):
            before = ef.fetch_edgar_fundamentals("NVDA", "2024-06-07", price=1208.88)
            after = ef.fetch_edgar_fundamentals("NVDA", "2024-06-10", price=121.79)
        assert before["market_cap"] == pytest.approx(1208.88 * 2464e6 / 1e9)
        assert after["market_cap"] == pytest.approx(121.79 * 24640e6 / 1e9)
        assert before["pe"] == pytest.approx(1208.88 / 11.93)
        assert after["pe"] == pytest.approx(121.79 / 1.193)
        # Ratios move with the (split-adjusted) price, not by 10x.
        price_ratio = 121.79 * 10 / 1208.88
        for k in ("market_cap", "pe", "pb"):
            assert after[k] / before[k] == pytest.approx(price_ratio), k

    def test_replay_prices_end_to_end(self, monkeypatch):
        """Adjusted bars -> traded prices -> continuous ratios."""
        _splits(monkeypatch, NVDA_SPLITS)
        monkeypatch.setattr(ef, "_fetch_unadjusted_closes_remote",
                            lambda t, p: {"2024-06-07": 120.888, "2024-06-10": 121.79})
        bars = [{"date": "2024-06-07", "close": 120.352}, {"date": "2024-06-10", "close": 121.25}]
        traded = ef.traded_prices("NVDA", bars, "2y")
        assert traded["2024-06-07"] == pytest.approx(1208.88)
        assert traded["2024-06-10"] == pytest.approx(121.79)
        with _client(_nvda_facts()):
            b = ef.fetch_edgar_fundamentals("NVDA", "2024-06-07", price=traded["2024-06-07"])
            a = ef.fetch_edgar_fundamentals("NVDA", "2024-06-10", price=traded["2024-06-10"])
        assert a["market_cap"] / b["market_cap"] == pytest.approx(121.79 / 120.888)
        assert a["market_cap"] == pytest.approx(3001.0, rel=1e-3)

    def test_no_look_ahead_to_restated_value(self, monkeypatch):
        """The 2025 restatement (made distinguishable here) is not public
        on 2024-06-10; the 2024 figure converted by the split is used."""
        _splits(monkeypatch, NVDA_SPLITS)
        with _client(_nvda_facts(restated_eps=2.50)):
            r = ef.fetch_edgar_fundamentals("NVDA", "2024-06-10", price=121.79)
        assert r["pe"] == pytest.approx(121.79 / 1.193)

    def test_restated_value_used_once_public(self, monkeypatch):
        """Same period read after the restating filing: its value is on the
        post-split basis already and is not divided again."""
        _splits(monkeypatch, NVDA_SPLITS)
        with _client(_nvda_facts(restated_eps=2.50)):
            r = ef.fetch_edgar_fundamentals("NVDA", "2025-03-01", price=120.0)
        assert r["pe"] == pytest.approx(120.0 / 2.50)
        assert r["market_cap"] == pytest.approx(120.0 * 24643e6 / 1e9)


# WMT: fiscal year ended 2024-01-31, 3:1 split 2024-02-26, 10-K filed
# 2024-03-15 already reports post-split diluted EPS (1.91). FY2023's 10-K
# (filed 2023-03-17) reported 4.27 pre-split.
def _wmt_facts():
    return _facts({
        "NetIncomeLoss": [_rec("2023-01-31", 11680e6, "2023-03-17", start="2022-02-01"),
                          _rec("2024-01-31", 15511e6, "2024-03-15", start="2023-02-01")],
        "EarningsPerShareDiluted": [_rec("2023-01-31", 4.27, "2023-03-17", start="2022-02-01"),
                                    _rec("2024-01-31", 1.91, "2024-03-15", start="2023-02-01")],
    })


class TestFilingDateBoundary:
    def test_split_before_filing_is_not_applied_again(self, monkeypatch):
        _splits(monkeypatch, [("2024-02-26", 3.0)])
        with _client(_wmt_facts()):
            r = ef.fetch_edgar_fundamentals("WMT", "2024-03-15", price=60.68)
        assert r["pe"] == pytest.approx(60.68 / 1.91)

    def test_split_after_filing_is_applied(self, monkeypatch):
        _splits(monkeypatch, [("2024-02-26", 3.0)])
        with _client(_wmt_facts()):
            pre = ef.fetch_edgar_fundamentals("WMT", "2024-02-23", price=175.56)
            post = ef.fetch_edgar_fundamentals("WMT", "2024-02-26", price=59.60)
        assert pre["pe"] == pytest.approx(175.56 / 4.27)
        assert post["pe"] == pytest.approx(59.60 / (4.27 / 3))

    def test_split_after_price_date_is_not_applied(self, monkeypatch):
        """The price is the one traded that day: later splits are irrelevant."""
        _splits(monkeypatch, [("2024-02-26", 3.0)])
        with _client(_wmt_facts()):
            r = ef.fetch_edgar_fundamentals("WMT", "2023-06-01", price=150.0)
        assert r["pe"] == pytest.approx(150.0 / 4.27)

    def test_reverse_split(self, monkeypatch):
        """GE 1:8 on 2021-08-02; FY2020 10-K (filed 2021-02-12) EPS 0.58,
        restated to 4.63 in the 10-K filed 2022-02-11."""
        _splits(monkeypatch, [("2021-08-02", 0.125)])
        facts = _facts({
            "NetIncomeLoss": [_rec("2020-12-31", 5704e6, "2021-02-12", start="2020-01-01")],
            "EarningsPerShareDiluted": [_rec("2020-12-31", 0.58, "2021-02-12", start="2020-01-01")],
            "CommonStockSharesOutstanding": [_rec("2020-12-31", 8770e6, "2021-02-12")],
        })
        with _client(facts):
            r = ef.fetch_edgar_fundamentals("GE", "2022-01-03", price=96.24)
        assert r["pe"] == pytest.approx(96.24 / (0.58 * 8))
        assert r["market_cap"] == pytest.approx(96.24 * 8770e6 / 8 / 1e9)


class TestSpinOffPseudoSplits:
    def test_spin_off_does_not_rescale_share_count(self, monkeypatch):
        """Yahoo lists GE Vernova's spin-off as a 1.253 "split"; GE's share
        count did not change."""
        _splits(monkeypatch, [("2024-04-02", 1.253)])
        facts = _facts({
            "NetIncomeLoss": [_rec("2023-12-31", 9481e6, "2024-02-02", start="2023-01-01")],
            "EarningsPerShareDiluted": [_rec("2023-12-31", 8.36, "2024-02-02", start="2023-01-01")],
            "CommonStockSharesOutstanding": [_rec("2023-12-31", 1088e6, "2024-02-02")],
        })
        with _client(facts):
            r = ef.fetch_edgar_fundamentals("GE", "2024-12-16", price=165.79)
        assert r["market_cap"] == pytest.approx(165.79 * 1088e6 / 1e9)
        assert r["pe"] == pytest.approx(165.79 / 8.36)

    def test_traded_price_undoes_spin_off_rescaling(self, monkeypatch):
        _splits(monkeypatch, [("2023-01-04", 1.281), ("2024-04-02", 1.253)])
        monkeypatch.setattr(ef, "_fetch_unadjusted_closes_remote",
                            lambda t, p: {"2023-01-03": 52.944, "2024-04-02": 136.47})
        out = ef.traded_prices("GE", [{"date": "2023-01-03", "close": 51.9},
                                      {"date": "2024-04-02", "close": 134.2}], "5y")
        assert out["2023-01-03"] == pytest.approx(52.944 * 1.281 * 1.253)
        assert out["2024-04-02"] == pytest.approx(136.47)

    @pytest.mark.parametrize("ratio,real", [
        (2.0, True), (3.0, True), (10.0, True), (20.0, True), (50.0, True),
        (1.5, True), (1.25, True), (4 / 3, True), (0.125, True), (0.05, True),
        (1.281, False), (1.253, False), (1.054, False), (1.048, False),
        (1.061, False), (0.9535, False), (1.011, False), (1.0, False), (0.0, False),
    ])
    def test_is_share_split(self, ratio, real):
        assert ef._is_share_split(ratio) is real


class TestUnknownSplitHistory:
    def test_valuation_fields_left_out(self, monkeypatch):
        monkeypatch.setattr(ef, "fetch_split_history", lambda ticker: None)
        with _client(_nvda_facts()):
            r = ef.fetch_edgar_fundamentals("NVDA", "2024-06-10", price=121.79)
        assert r["pe"] == 0.0 and r["pb"] == 0.0 and r["market_cap"] == 0.0
        assert r["roe"] == pytest.approx(29760 / 42978)

    def test_traded_prices_empty(self, monkeypatch):
        monkeypatch.setattr(ef, "fetch_split_history", lambda ticker: None)
        assert ef.traded_prices("NVDA", [{"date": "2024-06-10", "close": 121.25}], "1y") == {}

    def test_unadjusted_lookup_failure_falls_back_to_bar_close(self, monkeypatch):
        _splits(monkeypatch, NVDA_SPLITS)
        out = ef.traded_prices("NVDA", [{"date": "2024-06-07", "close": 120.352}], "1y")
        assert out["2024-06-07"] == pytest.approx(1203.52)


class TestSplitHistoryCache:
    def test_cached_and_failure_cached(self, monkeypatch, tmp_path):
        monkeypatch.setattr(ef, "fetch_split_history", _REAL_SPLITS)
        monkeypatch.setattr(ef, "_get_client", lambda: ef.EdgarClient(cache_dir=tmp_path))
        calls = []

        def remote(t):
            calls.append(t)
            return [("2024-06-10", 10.0)] if t == "NVDA" else None

        monkeypatch.setattr(ef, "_fetch_split_history_remote", remote)
        assert ef.fetch_split_history("nvda") == [("2024-06-10", 10.0)]
        assert ef.fetch_split_history("NVDA") == [("2024-06-10", 10.0)]
        assert ef.fetch_split_history("XYZ") is None
        assert ef.fetch_split_history("XYZ") is None
        assert calls == ["NVDA", "XYZ"]
        # Disk cache survives the in-process cache.
        ef.reset_split_caches()
        assert ef.fetch_split_history("NVDA") == [("2024-06-10", 10.0)]
        assert calls == ["NVDA", "XYZ"]


class TestReplayPassesTradedPrice:
    def test_live_backtest_market_cap_continuous(self, tmp_path, monkeypatch):
        import augur.backtest as bt_mod
        from augur.backtest import Backtester

        monkeypatch.setattr(bt_mod, "_replay_asset_type", lambda t: "equity")
        _splits(monkeypatch, NVDA_SPLITS)
        # Adjusted bars: smooth 100 -> 140 path on today's split basis; the
        # unadjusted lookup gives the same closes (no dividends).
        d, bars = date(2023, 3, 1), []
        while d <= date(2024, 10, 31):
            if d.weekday() < 5:
                c = 100.0 + 0.1 * len(bars)
                bars.append({"date": d.isoformat(), "open": c, "high": c * 1.01,
                             "low": c * 0.99, "close": c, "volume": 1000, "change_pct": 0.0})
            d += timedelta(days=1)
        monkeypatch.setattr(ef, "_fetch_unadjusted_closes_remote",
                            lambda t, p: {b["date"]: b["close"] for b in bars})
        bt = Backtester()
        bt.RECORDS_DIR = tmp_path
        bt.RECORDS_FILE = tmp_path / "records.jsonl"
        captured = {}

        def fake_run(ticker, hist, fwd, data_source="unknown", **kw):
            captured["rows"] = hist + kw.get("pnl_only_data", [])

        with _client(_nvda_facts()), \
             patch("augur.data.fetch_history", return_value=bars), \
             patch.object(bt, "run_backtest", side_effect=fake_run):
            bt.run_live_backtest("NVDA", days=150)
        rows = {r["date"]: r for r in captured["rows"]}
        b, a = rows["2024-06-07"], rows["2024-06-10"]
        assert a["market_cap"] / b["market_cap"] == pytest.approx(a["price"] / b["price"])
        assert a["market_cap"] == pytest.approx(a["price"] * 24640e6 / 1e9)
        # Technicals / P&L keep the adjusted bar price.
        assert a["price"] == pytest.approx(next(x["close"] for x in bars if x["date"] == "2024-06-10"))


# ---- shares outstanding: cover page first, never shares issued ----

def _dei(records):
    return {"EntityCommonStockSharesOutstanding": {"units": {"shares": records}}}


def _cover(end, val, filed, form="10-Q"):
    return {"end": end, "val": val, "filed": filed, "form": form, "fp": "Q3", "accn": "x"}


def _ko_facts(dei=None, outstanding=None, diluted=None):
    s = "2024-01-01"
    us = {
        "NetIncomeLoss": [_rec("2024-12-31", 10631e6, "2025-02-20", start=s)],
        "StockholdersEquity": [_rec("2024-12-31", 24856e6, "2025-02-20")],
        # Issued (incl. treasury) -- must never be used.
        "CommonStockSharesIssued": [_rec("2024-12-31", 7040e6, "2025-02-20")],
    }
    if outstanding:
        us["CommonStockSharesOutstanding"] = [_rec("2024-12-31", outstanding, "2025-02-20")]
    if diluted:
        us["WeightedAverageNumberOfDilutedSharesOutstanding"] = [
            _rec("2024-12-31", diluted, "2025-02-20", start=s)]
    f = _facts(us)
    if dei:
        f["facts"]["dei"] = _dei(dei)
    return f


class TestSharesOutstanding:
    def test_cover_page_count_as_of_filing(self):
        dei = [_cover("2025-02-14", 4302e6, "2025-02-20", form="10-K"),
               _cover("2025-04-24", 4304e6, "2025-04-29"),
               _cover("2025-07-21", 4305e6, "2025-07-23")]
        with _client(_ko_facts(dei=dei, outstanding=4302e6)):
            r = ef.fetch_edgar_fundamentals("KO", "2025-05-01", price=70.0)
        assert r["market_cap"] == pytest.approx(70.0 * 4304e6 / 1e9)  # not the July cover
        assert r["pb"] == pytest.approx(70.0 / (24856e6 / 4304e6))

    def test_shares_issued_never_used(self):
        with _client(_ko_facts()):
            r = ef.fetch_edgar_fundamentals("KO", "2025-05-01", price=70.0)
        assert r["market_cap"] == 0.0 and r["pb"] == 0.0

    def test_weighted_diluted_fallback(self):
        with _client(_ko_facts(diluted=4320e6)):
            r = ef.fetch_edgar_fundamentals("KO", "2025-05-01", price=70.0)
        assert r["market_cap"] == pytest.approx(70.0 * 4320e6 / 1e9)

    def test_stale_cover_ignored_for_annual_balance(self):
        dei = [_cover("2024-02-14", 4310e6, "2024-02-20", form="10-K")]
        with _client(_ko_facts(dei=dei, outstanding=4302e6)):
            r = ef.fetch_edgar_fundamentals("KO", "2025-05-01", price=70.0)
        assert r["market_cap"] == pytest.approx(70.0 * 4302e6 / 1e9)

    def test_cover_count_split_converted(self, monkeypatch):
        """NVDA cover 2024-05-22 (filed 2024-05-29): 2.46B, before the 10:1."""
        _splits(monkeypatch, NVDA_SPLITS)
        f = _nvda_facts()
        f["facts"]["dei"] = _dei([_cover("2024-05-22", 2460e6, "2024-05-29")])
        with _client(f):
            r = ef.fetch_edgar_fundamentals("NVDA", "2024-06-10", price=121.79)
        assert r["market_cap"] == pytest.approx(121.79 * 24600e6 / 1e9)


class TestCashFlowAndLiquidity:
    def test_fcf_and_current_ratio(self):
        s = "2024-01-01"
        f = _facts({
            "NetIncomeLoss": [_rec("2024-12-31", 100e6, "2025-02-20", start=s)],
            "NetCashProvidedByUsedInOperatingActivities": [_rec("2024-12-31", 6800e6, "2025-02-20", start=s)],
            "PaymentsToAcquirePropertyPlantAndEquipment": [_rec("2024-12-31", 2060e6, "2025-02-20", start=s)],
            "AssetsCurrent": [_rec("2024-12-31", 25997e6, "2025-02-20")],
            "LiabilitiesCurrent": [_rec("2024-12-31", 25248e6, "2025-02-20")],
        })
        with _client(f):
            r = ef.fetch_edgar_fundamentals("KO", "2025-05-01", price=70.0)
        assert r["fcf"] == pytest.approx(4.74)  # billions, like YFinanceProvider
        assert r["current_ratio"] == pytest.approx(25997 / 25248)

    def test_missing_capex_leaves_fcf_unknown(self):
        s = "2024-01-01"
        f = _facts({
            "NetIncomeLoss": [_rec("2024-12-31", 100e6, "2025-02-20", start=s)],
            "NetCashProvidedByUsedInOperatingActivities": [_rec("2024-12-31", 6800e6, "2025-02-20", start=s)],
        })
        with _client(f):
            r = ef.fetch_edgar_fundamentals("JPM", "2025-05-01", price=70.0)
        assert r["fcf"] == 0.0 and r["current_ratio"] == 0.0


class TestSplitHistoryRemote:
    def _yf(self, monkeypatch, splits, hist_empty):
        import augur.data as data

        class T:
            def __init__(self, t):
                self.splits = splits

            def history(self, period):
                return type("H", (), {"empty": hist_empty})()

        monkeypatch.setattr(data, "_get_yfinance", lambda: type("YF", (), {"Ticker": T}))

    def test_none_is_unknown(self, monkeypatch):
        self._yf(monkeypatch, None, False)
        assert ef._fetch_split_history_remote("ZZZZ") is None

    def test_empty_without_history_is_unknown(self, monkeypatch):
        import pandas as pd
        self._yf(monkeypatch, pd.Series(dtype=float), True)
        assert ef._fetch_split_history_remote("ZZZZ") is None

    def test_empty_with_history_is_no_splits(self, monkeypatch):
        import pandas as pd
        self._yf(monkeypatch, pd.Series(dtype=float), False)
        assert ef._fetch_split_history_remote("MSFT") == []

    def test_series(self, monkeypatch):
        import pandas as pd
        s = pd.Series([10.0], index=pd.DatetimeIndex([pd.Timestamp("2024-06-10")]))
        self._yf(monkeypatch, s, False)
        assert ef._fetch_split_history_remote("NVDA") == [("2024-06-10", 10.0)]
