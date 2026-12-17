# -*- coding: utf-8 -*-
"""v15 time machine core (augur.timemachine + the engine's as_of mode).

Hermetic: price rows are synthetic (business days, one 1:4 split, one
dividend), SEC companyfacts are a hand-built dict, macro is stubbed.
"""

import os
from datetime import date, timedelta
from unittest.mock import MagicMock, patch

import pytest

from augur import timemachine as tm
from augur.consensus import edgar_fundamentals as ef
from augur.personas.base import AgentResponse, MarketContext, SignalType

# conftest stubs fetch_edgar_fundamentals to "insufficient" for every test;
# these tests run the real one against a fake client (captured at import).
_REAL_FETCH_EDGAR = ef.fetch_edgar_fundamentals


# ---------------------------------------------------------------------------
# fixtures
# ---------------------------------------------------------------------------

def _bdays(start: str, n: int):
    d = date.fromisoformat(start)
    out = []
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d.isoformat())
        d += timedelta(days=1)
    return out


def make_rows(start="2022-01-03", n=900, split_on=None, split_ratio=4.0,
              div_on=None, div=2.0, base=100.0):
    """yfinance-shaped rows (``auto_adjust=False``): ``close`` is split-adjusted,
    ``adj_close`` also dividend-adjusted; ``traded`` is the real traded close
    (returned separately for assertions)."""
    days = _bdays(start, n)
    traded = []
    for i, _ in enumerate(days):
        p = base * (1.0 + 0.0006 * i) * (1.0 + 0.05 * ((i % 40) - 20) / 20.0)
        traded.append(p)
    if split_on:
        k = days.index(split_on)
        traded = [p if i < k else p / split_ratio for i, p in enumerate(traded)]
    rows = []
    for i, d in enumerate(days):
        split_div = split_ratio if (split_on and d < split_on) else 1.0
        close = traded[i] / split_div
        # yfinance volumes are split-adjusted like the closes.
        rows.append({"date": d, "open": close * 0.995, "high": close * 1.01,
                     "low": close * 0.99, "close": close, "adj_close": close,
                     "volume": 1_000_000.0 * split_div,
                     "split": split_ratio if d == split_on else 0.0})
    if div_on:
        k = days.index(div_on)
        f = 1.0 - div / rows[k - 1]["close"]
        for r in rows[:k]:
            r["adj_close"] = r["close"] * f
    return rows, dict(zip(days, traded))


def series_from(rows, instrument="EQUITY", currency="USD"):
    return tm.PriceSeries(bars=tm.prepare_bars(rows), instrument_type=instrument,
                          currency=currency)


def _rec(val, end, filed, start=None, form="10-K", fp="FY"):
    r = {"val": val, "end": end, "filed": filed, "form": form, "fp": fp}
    if start:
        r["start"] = start
    return r


def make_facts(shares_tag="CommonStockSharesOutstanding", shares=1e9, eps=5.0):
    """Two fiscal years (FY2022 filed 2023-02-15, FY2023 filed 2024-02-15)."""
    def dur(v22, v23):
        return [_rec(v22, "2022-12-31", "2023-02-15", start="2022-01-01"),
                _rec(v23, "2023-12-31", "2024-02-15", start="2023-01-01")]

    def inst(v22, v23):
        return [_rec(v22, "2022-12-31", "2023-02-15"), _rec(v23, "2023-12-31", "2024-02-15")]

    gaap = {
        "NetIncomeLoss": {"units": {"USD": dur(4e9, 5e9)}},
        "Revenues": {"units": {"USD": dur(20e9, 25e9)}},
        "GrossProfit": {"units": {"USD": dur(10e9, 13e9)}},
        "OperatingIncomeLoss": {"units": {"USD": dur(6e9, 7e9)}},
        "EarningsPerShareDiluted": {"units": {"USD/shares": dur(eps * 0.8, eps)}},
        "StockholdersEquity": {"units": {"USD": inst(20e9, 25e9)}},
        "Assets": {"units": {"USD": inst(50e9, 60e9)}},
        "Liabilities": {"units": {"USD": inst(30e9, 35e9)}},
        shares_tag: {"units": {"shares": inst(shares, shares)}},
    }
    return {"facts": {"us-gaap": gaap}}


class _FakeClient:
    def __init__(self, facts):
        self.facts = facts
        self._ticker_to_cik = None

    def get_company_facts(self, ticker):
        return self.facts

    def _load_ticker_map(self):
        return {"XYZ": 1}


@pytest.fixture(autouse=True)
def _clean(monkeypatch):
    tm.clear_caches()
    monkeypatch.setenv("AUGUR_SKIP_MACRO_FETCH", "1")
    yield
    tm.clear_caches()


def _use_facts(monkeypatch, facts):
    """Real fetch_edgar_fundamentals on a fake EDGAR client serving ``facts``."""
    client = _FakeClient(facts)
    monkeypatch.setattr(ef, "_get_client", lambda: client)
    monkeypatch.setattr(ef, "fetch_edgar_fundamentals", _REAL_FETCH_EDGAR)
    return client


@pytest.fixture
def edgar(monkeypatch):
    return _use_facts(monkeypatch, make_facts())


def _patch_downloads(monkeypatch, rows_by_ticker, meta_by_ticker=None, profile=None):
    meta_by_ticker = meta_by_ticker or {}

    def fake_download(ticker, start, end):
        if ticker not in rows_by_ticker:
            return [], {}
        return rows_by_ticker[ticker], meta_by_ticker.get(
            ticker, {"instrumentType": "EQUITY", "currency": "USD"})

    monkeypatch.setattr(tm, "_download_bars", fake_download)
    monkeypatch.setattr(tm, "_fetch_profile", lambda t: dict(
        profile or {"sector": "Technology", "industry": "Software", "quote_type": "EQUITY"}))


# ---------------------------------------------------------------------------
# pure helpers
# ---------------------------------------------------------------------------

def test_add_months_clamps_to_month_end():
    assert tm.add_months(date(2024, 1, 31), 1) == date(2024, 2, 29)
    assert tm.add_months(date(2023, 11, 30), 3) == date(2024, 2, 29)
    assert tm.add_months(date(2024, 6, 3), 12) == date(2025, 6, 3)


def test_benchmark_choice():
    assert tm.benchmark_for("AAPL") == "SPY"
    assert tm.benchmark_for("600519.SS") == "510300.SS"
    assert tm.benchmark_for("000001.SZ") == "510300.SS"
    assert tm.benchmark_for("0700.HK") == "2800.HK"
    assert tm.benchmark_for("SPY") == "SPY"


def test_prepare_bars_unsplits_traded_close_and_adjusts_dividends():
    rows, traded = make_rows(split_on="2023-06-01", div_on="2023-03-01")
    bars = tm.prepare_bars(rows)
    by_date = {b["date"]: b for b in bars}
    for d in ("2022-06-01", "2023-02-28", "2023-05-31", "2023-06-01", "2024-01-02"):
        assert by_date[d]["traded_close"] == pytest.approx(traded[d])
    # Before the dividend the adjusted close sits below the split-adjusted one.
    pre = by_date["2023-02-28"]
    assert pre["close"] < pre["split_close"]
    post = by_date["2023-03-01"]
    assert post["close"] == pytest.approx(post["split_close"])


def test_price_traded_is_unadjusted(edgar):
    rows, traded = make_rows(split_on="2024-03-01", div_on="2023-09-01")
    asof = tm.build_context_as_of("XYZ", "2023-06-01", series=series_from(rows),
                                  sec=tm.SecStatus("ok", edgar.facts))
    assert asof.price_traded == pytest.approx(traded["2023-06-01"])
    assert asof.ctx.price == pytest.approx(traded["2023-06-01"])


def test_rebased_technicals_keep_adjusted_ratios(edgar):
    from augur.backtest import _technicals_as_of
    rows, _ = make_rows(div_on="2023-09-01")
    series = series_from(rows)
    asof = tm.build_context_as_of("XYZ", "2023-06-01", series=series,
                                  sec=tm.SecStatus("ok", edgar.facts))
    adj = _technicals_as_of(series.bars, asof.idx)
    # Same RSI, and price / SMA20 is the ratio of the adjusted series.
    assert asof.ctx.rsi == pytest.approx(adj["rsi"])
    assert asof.ctx.price / asof.ctx.sma20 == pytest.approx(
        series.bars[asof.idx]["close"] / adj["sma20"])


def _numeric_ctx(ctx):
    from dataclasses import fields
    out = {}
    for f in fields(ctx):
        v = getattr(ctx, f.name)
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            out[f.name] = v
    return out


def test_build_context_has_no_lookahead(edgar):
    """Anything after D (later prices, a later dividend, a later split, which
    rewrite yfinance's adjusted / split-adjusted history before D) leaves the
    context of D unchanged."""
    rows, _ = make_rows()
    a = tm.build_context_as_of("XYZ", "2023-06-01", series=series_from(rows),
                               sec=tm.SecStatus("ok", edgar.facts))
    later, _ = make_rows(split_on="2024-03-01", split_ratio=4.0, div_on="2023-09-01", div=3.0)
    for r in later:
        if r["date"] > "2024-06-01":
            for k in ("open", "high", "low", "close", "adj_close"):
                r[k] = r[k] * 3.7
    b = tm.build_context_as_of("XYZ", "2023-06-01", series=series_from(later),
                               sec=tm.SecStatus("ok", edgar.facts))
    na, nb = _numeric_ctx(a.ctx), _numeric_ctx(b.ctx)
    assert na.keys() == nb.keys()
    for k in na:
        assert na[k] == pytest.approx(nb[k], rel=1e-9, abs=1e-9), k
    assert a.ctx.volume == pytest.approx(1_000_000.0)
    assert b.ctx.volume == pytest.approx(1_000_000.0)


def test_requested_weekend_uses_last_bar_before():
    rows, _ = make_rows()
    asof = tm.build_context_as_of("0700.HK", "2023-06-04", series=series_from(rows))
    assert asof.requested_date == "2023-06-04"
    assert asof.as_of == "2023-06-02"


def test_outcomes_calendar_horizons_and_pending():
    rows, _ = make_rows(start="2023-01-02", n=400)
    bars = tm.prepare_bars(rows)
    last = bars[-1]["date"]
    idx = tm.index_on_or_before(bars, "2023-09-29")  # a Friday
    today = date.fromisoformat(last) + timedelta(days=1)
    oc = tm.outcomes(bars, idx, bars, "SPY", today=today)
    h1 = oc["horizons"]["1m"]
    # 2023-10-29 is a Sunday: the bar used is the Friday before.
    assert h1["target_date"] == "2023-10-29"
    assert h1["bar_date"] == "2023-10-27"
    assert h1["return"] == pytest.approx(bars[tm.index_on_or_before(bars, "2023-10-27")]["close"]
                                         / bars[idx]["close"] - 1)
    assert h1["excess"] == pytest.approx(0.0)
    assert "2024-09-29" > last
    assert oc["horizons"]["12m"] == {"status": "pending", "available_on": "2024-09-29"}


def test_outcomes_history_that_stopped_is_not_pending():
    rows, _ = make_rows(start="2023-01-02", n=400)
    bars = tm.prepare_bars(rows)
    idx = tm.index_on_or_before(bars, "2023-09-29")
    oc = tm.outcomes(bars, idx, bars, "SPY", today=date(2026, 1, 5))
    assert oc["horizons"]["12m"] == {"status": "no_data", "last_bar": bars[-1]["date"]}
    oc = tm.outcomes(bars, idx, bars, "SPY", today=date(2024, 9, 1))
    assert oc["horizons"]["12m"]["status"] == "pending"


def test_outcomes_benchmark_unavailable_is_flagged():
    rows, _ = make_rows(n=400)
    bars = tm.prepare_bars(rows)
    oc = tm.outcomes(bars, 10, [], "SPY")
    assert oc["benchmark_unavailable"] is True
    assert oc["horizons"]["1m"]["benchmark"] is None and oc["horizons"]["1m"]["excess"] is None


def test_load_series_retries_an_empty_answer(monkeypatch):
    rows, _ = make_rows(n=50)
    calls = []

    def flaky(ticker, start, end):
        calls.append(ticker)
        return (rows if len(calls) > 1 else []), {"instrumentType": "EQUITY"}

    monkeypatch.setattr(tm, "_download_bars", flaky)
    assert len(tm.load_series("XYZ", "2022-01-01").bars) == 50
    assert len(calls) == 2


def test_outcomes_self_benchmark_has_no_excess():
    rows, _ = make_rows(n=400)
    bars = tm.prepare_bars(rows)
    oc = tm.outcomes(bars, 10, bars, "SPY", self_benchmark=True)
    assert oc["benchmark"] is None
    assert oc["horizons"]["1m"]["excess"] is None


# ---------------------------------------------------------------------------
# coverage
# ---------------------------------------------------------------------------

def test_non_sec_equity_makes_no_sec_call(monkeypatch):
    # v15.1: an A-share / HK company takes the technical half panel (see
    # tests/test_timemachine_cn_hk.py); still no SEC, profile or regime call.
    rows, _ = make_rows()
    _patch_downloads(monkeypatch, {"0700.HK": rows, "2800.HK": rows},
                     {"0700.HK": {"instrumentType": "EQUITY", "currency": "HKD"},
                      "2800.HK": {"instrumentType": "ETF", "currency": "HKD"}})
    monkeypatch.setattr(tm, "_sec_status", MagicMock(side_effect=AssertionError("SEC called")))
    monkeypatch.setattr(tm, "_fetch_profile", MagicMock(side_effect=AssertionError("profile")))
    monkeypatch.setattr(tm, "_macro", MagicMock(side_effect=AssertionError("regime")))
    r = tm.timemachine("0700.HK", "2023-06-01", lang="en")
    assert r["coverage"] == tm.COVERAGE_TECH_HALF
    assert r["consensus"] is not None
    assert r["price_traded"] is not None
    assert r["outcomes"]["benchmark"] == "2800.HK"
    assert tm.exit_code(r) == 0


def test_sec_status_tells_not_filer_from_fetch_failed(monkeypatch):
    client = _FakeClient(make_facts())
    monkeypatch.setattr("augur.consensus.edgar_fundamentals._get_client", lambda: client)
    assert tm._sec_status("XYZ").status == "ok"
    assert tm._sec_status("TSM").status == "not_filer"
    client.facts = None
    assert tm._sec_status("XYZ").status == "fetch_failed"
    client._load_ticker_map = lambda: {}
    assert tm._sec_status("XYZ").status == "fetch_failed"
    assert tm._sec_status("0700.HK").status == "non_sec"


def test_no_10k_yet_is_withheld(edgar):
    rows, _ = make_rows()
    asof = tm.build_context_as_of("XYZ", "2022-12-01", series=series_from(rows),
                                  sec=tm.SecStatus("ok", edgar.facts))
    assert asof.coverage == tm.COVERAGE_NO_PIT
    assert asof.ctx is None


def test_fetch_failed_and_no_data(monkeypatch):
    rows, _ = make_rows()
    asof = tm.build_context_as_of("XYZ", "2023-06-01", series=series_from(rows),
                                  sec=tm.SecStatus("fetch_failed"))
    assert asof.coverage == tm.COVERAGE_FETCH_FAILED
    asof = tm.build_context_as_of("XYZ", "2021-06-01", series=series_from(rows))
    assert asof.coverage == tm.COVERAGE_NO_DATA
    asof = tm.build_context_as_of("XYZ", "2023-06-01", series=tm.PriceSeries(error="fetch_failed"))
    assert asof.coverage == tm.COVERAGE_FETCH_FAILED

    _patch_downloads(monkeypatch, {})
    r = tm.timemachine("NOPE", "2023-06-01")
    assert r["coverage"] == tm.COVERAGE_NO_DATA and tm.exit_code(r) == 3
    assert r["personas"] == {} and r["outcomes"] is None


def test_full_panel_passes_traded_close_to_sec(edgar, monkeypatch):
    rows, traded = make_rows(div_on="2023-03-01")
    seen = {}
    real = _REAL_FETCH_EDGAR

    def spy(ticker, as_of_date, price=None):
        seen["price"] = price
        return real(ticker, as_of_date, price=price)

    monkeypatch.setattr(ef, "fetch_edgar_fundamentals", spy)
    asof = tm.build_context_as_of("XYZ", "2023-02-28", series=series_from(rows),
                                  sec=tm.SecStatus("ok", edgar.facts),
                                  profile={"sector": "Technology", "industry": "Software"})
    assert seen["price"] == pytest.approx(traded["2023-02-28"])
    assert asof.coverage == tm.COVERAGE_FULL
    assert asof.sec_filing == {"period_end": "2022-12-31", "filed": "2023-02-15", "form": "10-K"}
    fa = asof.field_availability
    assert fa["pe"] == "available" and fa["fcf"] == "missing"
    assert fa["sector"] == "current_profile"
    assert fa["institutional_ownership"] == "missing"
    assert asof.ctx.pe == pytest.approx(traded["2023-02-28"] / 4.0)
    assert asof.ctx.institutional_ownership is None


def test_partial_panel_when_key_field_missing(monkeypatch):
    facts = make_facts()
    del facts["facts"]["us-gaap"]["GrossProfit"]
    _use_facts(monkeypatch, facts)
    rows, _ = make_rows()
    asof = tm.build_context_as_of("XYZ", "2023-06-01", series=series_from(rows),
                                  sec=tm.SecStatus("ok", facts))
    assert asof.coverage == tm.COVERAGE_PARTIAL
    assert asof.missing_key_fields == ["gross_margins"]
    assert asof.field_availability["gross_margins"] == "missing"
    # 0 stays in the context (None would crash the personas).
    assert asof.ctx.gross_margins == 0
    personas, _ = tm.run_as_of(asof, regime_features={"vix": 15.0, "regime": "BULL_LOW_VOL"})
    readers = [a for a, p in personas.items() if "gross_margins" in p["fields_missing"]]
    assert readers, "personas reading gross margins list it as missing"
    assert all(personas[a]["reading_incomplete"] for a in readers)
    assert "Partial panel: missing gross_margins" == tm.coverage_label(
        asof.coverage, "en", asof.missing_key_fields)


def test_fund_as_of_uses_fund_rule(monkeypatch):
    from augur.etf import FUND_APPLICABLE_PERSONAS
    rows, _ = make_rows()
    asof = tm.build_context_as_of("SPY", "2023-06-01", series=series_from(rows, "ETF"))
    assert asof.coverage == tm.COVERAGE_FUND
    personas, consensus = tm.run_as_of(asof, regime_features={"vix": 15.0, "regime": "SIDEWAYS"})
    applicable = sorted(a for a, p in personas.items() if p["applicable"])
    assert applicable == sorted(FUND_APPLICABLE_PERSONAS)
    assert all(p["score"] is None for a, p in personas.items() if not p["applicable"])
    assert "position_sizing" not in consensus.metadata


# ---------------------------------------------------------------------------
# end to end + side effects
# ---------------------------------------------------------------------------

def _run_full(monkeypatch, edgar, **kw):
    rows, _ = make_rows()
    spy_rows, _ = make_rows(base=400.0)
    _patch_downloads(monkeypatch, {"XYZ": rows, "SPY": spy_rows},
                     {"XYZ": {"instrumentType": "EQUITY", "currency": "USD"},
                      "SPY": {"instrumentType": "ETF", "currency": "USD"}})
    return tm.timemachine("XYZ", "2023-06-01", **kw)


def test_json_schema_v1(monkeypatch, edgar):
    r = _run_full(monkeypatch, edgar, compare="2024-06-03", lang="en")
    for key in ("schema", "augur_version", "ticker", "requested_date", "as_of", "coverage",
                "coverage_label", "price_traded", "price_basis", "currency", "rules_note",
                "sec_filing", "field_availability", "consensus", "personas", "outcomes",
                "compare"):
        assert key in r, key
    assert r["schema"] == "augur.timemachine/1"
    assert r["rules_note"] == "today's rules applied to the data known on as_of"
    assert r["coverage"] == "full"
    cons = r["consensus"]
    assert set(cons) >= {"signal", "score", "confidence", "withheld", "withheld_reason", "regime"}
    assert cons["weights_basis"] == "default"
    # Macro skipped -> the fallback regime is not presented as observed.
    assert cons["regime"] is None
    assert 0.0 <= cons["confidence"] <= 1.0
    h = r["outcomes"]["horizons"]["1m"]
    assert abs(h["return"]) < 1.0  # a fraction, not a percent
    assert r["outcomes"]["benchmark"] == "SPY"
    p = r["personas"]["buffett"]
    assert set(p) >= {"signal", "score", "applicable", "fields_missing"}
    assert r["compare"]["as_of"] == "2024-06-03" and r["compare"]["kind"] == "date"
    assert "hit" not in str(r).lower().replace("white", "")
    assert "win_rate" not in r and "ic" not in r


def test_compare_flips_and_today_default(monkeypatch, edgar):
    r = _run_full(monkeypatch, edgar, lang="en")
    cmp_ = r["compare"]
    assert cmp_["kind"] == "today_pit"
    rows, _ = make_rows()
    assert cmp_["as_of"] == rows[-1]["date"]
    for f in cmp_["flips"]:
        assert r["personas"][f["agent"]]["signal"] == f["from"]
        assert cmp_["personas"][f["agent"]]["signal"] == f["to"]
    for aid, d in cmp_["score_delta"].items():
        assert d == pytest.approx(cmp_["personas"][aid]["score"] - r["personas"][aid]["score"])


def test_compare_days_unit():
    base = {"personas": {"a": {"signal": "bullish", "score": 7.0, "applicable": True},
                         "b": {"signal": "neutral", "score": 5.0, "applicable": True},
                         "c": {"signal": "neutral", "score": None, "applicable": False}}}
    other = {"personas": {"a": {"signal": "neutral", "score": 5.5, "applicable": True},
                          "b": {"signal": "neutral", "score": 5.25, "applicable": True},
                          "c": {"signal": "bullish", "score": 8.0, "applicable": True}}}
    out = tm.compare_days(base, other)
    assert out["flips"] == [{"agent": "a", "from": "bullish", "to": "neutral"}]
    assert out["score_delta"] == {"a": pytest.approx(-1.5), "b": pytest.approx(0.25)}


def _snapshot(root):
    snap = {}
    for dirpath, _, files in os.walk(root):
        for f in files:
            p = os.path.join(dirpath, f)
            st = os.stat(p)
            snap[p] = (st.st_size, st.st_mtime_ns)
    return snap


def test_as_of_mode_no_side_effects(monkeypatch, edgar):
    from augur.data_dir import get_data_dir
    root = str(get_data_dir())
    before = _snapshot(root)
    sentiment = MagicMock(side_effect=AssertionError("sentiment called"))
    fetch_ctx = MagicMock(side_effect=AssertionError("live fetch called"))
    learning = MagicMock(side_effect=AssertionError("learning engine called"))
    outcomes_chk = MagicMock(side_effect=AssertionError("outcomes resolved"))
    with patch("augur.registry._get_sentiment_analyzer", sentiment), \
         patch("augur.data.fetch_market_context", fetch_ctx), \
         patch("augur.registry._get_learning_engine", learning), \
         patch("augur.registry._check_and_record_outcomes", outcomes_chk):
        r = _run_full(monkeypatch, edgar, lang="en")
        # A fund (empty sector) must not reach the live sector lookup either.
        rows, _ = make_rows()
        asof = tm.build_context_as_of("SPY", "2023-06-01", series=series_from(rows, "ETF"))
        tm.run_as_of(asof, regime_features={"vix": 15.0, "regime": "SIDEWAYS"})
    assert r["consensus"] and not r["consensus"]["withheld"]
    for m in (sentiment, fetch_ctx, learning, outcomes_chk):
        m.assert_not_called()
    assert _snapshot(root) == before


# ---------------------------------------------------------------------------
# engine as_of mode
# ---------------------------------------------------------------------------

def _responses(n=6, signal=SignalType.BULLISH, score=8.0):
    from augur.registry import AgentRegistry
    out = {}
    for agent in AgentRegistry().get_all()[:n]:
        out[agent.agent_id] = AgentResponse(agent_id=agent.agent_id, agent_name=agent.agent_id,
                                            signal=signal, confidence=0.8, score=score,
                                            reasoning="t")
    return out


def test_engine_as_of_requires_date():
    from augur.consensus.engine import ConsensusEngine
    with pytest.raises(ValueError):
        ConsensusEngine().compute(_responses(), ticker="XYZ", context=MarketContext(ticker="XYZ"),
                                  as_of=True)


def test_engine_as_of_skips_live_paths(monkeypatch):
    from augur.consensus.engine import ConsensusEngine
    fetch_ctx = MagicMock(side_effect=AssertionError("live sector fetch"))
    sentiment = MagicMock(side_effect=AssertionError("sentiment"))
    learning = MagicMock(side_effect=AssertionError("learning"))
    macro = MagicMock(side_effect=AssertionError("macro fetched despite regime_features"))
    ctx = MarketContext(ticker="XYZ", price=10.0, pe=12.0, sma20=9.0)  # no sector
    with patch("augur.data.fetch_market_context", fetch_ctx), \
         patch("augur.registry._get_sentiment_analyzer", sentiment), \
         patch("augur.registry._get_learning_engine", learning), \
         patch("augur.consensus.weighting.fetch_macro_features", macro), \
         patch.dict(os.environ, {"AUGUR_FORCE_LEARNED": "1", "AUGUR_FORCE_RIC": "1"}):
        res = ConsensusEngine().compute(_responses(), ticker="XYZ", date_str="2023-06-01",
                                        context=ctx, as_of=True,
                                        regime_features={"vix": 14.0, "regime": "BULL_LOW_VOL"})
    for m in (fetch_ctx, sentiment, learning, macro):
        m.assert_not_called()
    assert "position_sizing" not in res.metadata and "position_pct" not in res.metadata
    assert res.metadata["as_of"]["weights_basis"] == "default"
    assert res.metadata["learning_record"] is False
    assert res.metadata["weighting"]["regime"] == "BULL_LOW_VOL"


def test_engine_live_path_unchanged_by_default(monkeypatch):
    """Without as_of the engine still sizes a position (regression guard)."""
    from augur.consensus.engine import ConsensusEngine
    le = MagicMock()
    le.has_learned_weights = False
    with patch("augur.registry._get_learning_engine", return_value=le), \
         patch("augur.registry._check_and_record_outcomes", return_value=None):
        res = ConsensusEngine().compute(_responses(), ticker="XYZ",
                                        context=MarketContext(ticker="XYZ", sector="Technology"))
    assert "position_sizing" in res.metadata
    assert "as_of" not in res.metadata


def test_detect_industry_without_live_lookup():
    from augur.consensus.industry_matrix import classify_industry, detect_industry
    with patch("augur.data.fetch_market_context",
               side_effect=AssertionError("live fetch")):
        assert detect_industry("XYZ", MarketContext(ticker="XYZ"), live_lookup=False) == \
            classify_industry("", "", "XYZ")


# ---------------------------------------------------------------------------
# the v14.5.2 SEC fixes (split conversion, filed-on-or-before, dei shares)
# ---------------------------------------------------------------------------


def test_pe_and_market_cap_across_a_split(monkeypatch):
    """10-K (pre-split EPS 10, 1e9 shares) then a 1:10 split before D: the
    ratios must use split-consistent per-share figures."""
    facts = make_facts(shares=1e9, eps=10.0)
    _use_facts(monkeypatch, facts)
    # conftest's autouse no_split_history_by_default reports "no splits";
    # this test needs the split the price rows contain.
    ef.reset_split_caches()
    monkeypatch.setattr(ef, "fetch_split_history", lambda ticker: [("2024-04-01", 10.0)])
    rows, traded = make_rows(split_on="2024-04-01", split_ratio=10.0, base=1000.0)
    asof = tm.build_context_as_of("XYZ", "2024-06-03", series=series_from(rows),
                                  sec=tm.SecStatus("ok", facts))
    price = traded["2024-06-03"]
    assert asof.ctx.pe == pytest.approx(price / 1.0, rel=0.01)
    assert asof.ctx.market_cap == pytest.approx(price * 10e9 / 1e9, rel=0.01)


def test_edgar_value_filed_on_or_before_as_of(monkeypatch):
    """N6: a later filing restating a period must not leak into an earlier D."""
    facts = make_facts()
    shares = facts["facts"]["us-gaap"]["CommonStockSharesOutstanding"]["units"]["shares"]
    # The 2024 10-K re-reports FY2022 shares with a different value; listed
    # first, as SEC's merged lists can be.
    shares.insert(0, _rec(2e9, "2022-12-31", "2024-02-15"))
    _use_facts(monkeypatch, facts)
    out = ef.fetch_edgar_fundamentals("XYZ", "2023-06-01", price=50.0)
    assert out["market_cap"] == pytest.approx(50.0)


def test_shares_prefer_dei_outstanding_over_issued(monkeypatch):
    """N1: CommonStockSharesIssued includes treasury stock."""
    facts = make_facts(shares_tag="CommonStockSharesIssued", shares=4e9)
    facts["facts"]["dei"] = {"EntityCommonStockSharesOutstanding": {"units": {"shares": [
        _rec(2.3e9, "2023-02-28", "2023-02-15")]}}}
    _use_facts(monkeypatch, facts)
    out = ef.fetch_edgar_fundamentals("XYZ", "2023-06-01", price=10.0)
    assert out["market_cap"] == pytest.approx(23.0, rel=0.01)


def test_sec_status_with_real_edgar_client(monkeypatch, tmp_path):
    """The private EDGAR client API the time machine relies on (ticker map,
    companyfacts, _annual_records/_available_periods) still fits together."""
    facts = make_facts()
    client = ef.EdgarClient(cache_dir=tmp_path)

    def fake_get(url):
        if "company_tickers" in url:
            return {"0": {"cik_str": 1, "ticker": "XYZ", "title": "XYZ Corp"}}
        if "companyfacts" in url:
            return facts
        return None

    monkeypatch.setattr(client, "_http_get_json", fake_get)
    monkeypatch.setattr(ef, "_get_client", lambda: client)
    monkeypatch.setattr(ef, "fetch_edgar_fundamentals", _REAL_FETCH_EDGAR)
    assert tm._sec_status("TSM").status == "not_filer"
    st = tm._sec_status("XYZ")
    assert st.status == "ok"
    rows, _ = make_rows()
    asof = tm.build_context_as_of("XYZ", "2023-06-01", series=series_from(rows), sec=st)
    assert asof.coverage == tm.COVERAGE_FULL
    assert asof.sec_filing == {"period_end": "2022-12-31", "filed": "2023-02-15", "form": "10-K"}


# ---------------------------------------------------------------------------
# a session still trading is not a close
# ---------------------------------------------------------------------------

def _session_meta(day: str, tz: str = "America/New_York", as_timestamps: bool = False):
    from datetime import datetime as _dt
    from zoneinfo import ZoneInfo

    start = _dt.fromisoformat(f"{day}T09:30:00").replace(tzinfo=ZoneInfo(tz))
    end = _dt.fromisoformat(f"{day}T16:00:00").replace(tzinfo=ZoneInfo(tz))
    if as_timestamps:
        import pandas as pd
        regular = {"start": pd.Timestamp(start), "end": pd.Timestamp(end)}
    else:
        regular = {"start": int(start.timestamp()), "end": int(end.timestamp())}
    return {"instrumentType": "EQUITY", "currency": "USD", "exchangeTimezoneName": tz,
            "currentTradingPeriod": {"regular": regular}}, start.timestamp(), end.timestamp()


@pytest.mark.parametrize("as_timestamps", [False, True])
def test_session_in_progress(as_timestamps):
    meta, start, end = _session_meta("2024-06-03", as_timestamps=as_timestamps)
    assert tm.session_in_progress("2024-06-03", meta, now=start + 3600)
    assert not tm.session_in_progress("2024-06-03", meta, now=end + 1)
    assert not tm.session_in_progress("2024-05-31", meta, now=start + 3600)
    assert not tm.session_in_progress("2024-06-03", {}, now=start + 3600)
    # Shanghai: the session day is the local date, not UTC's.
    sh, s0, _ = _session_meta("2026-12-17", tz="Asia/Shanghai", as_timestamps=as_timestamps)
    assert tm.session_in_progress("2026-12-17", sh, now=s0 + 60)


def test_intraday_bar_is_left_out(monkeypatch, edgar):
    rows, traded = make_rows()
    last = rows[-1]["date"]
    meta, start, _ = _session_meta(last)
    spy_rows, _ = make_rows(base=400.0)
    _patch_downloads(monkeypatch, {"XYZ": rows, "SPY": spy_rows},
                     {"XYZ": meta, "SPY": dict(meta, instrumentType="ETF")})
    monkeypatch.setattr(tm, "_now", lambda: start + 3600)
    r = tm.timemachine("XYZ", last, lang="en")
    prev = rows[-2]["date"]
    assert r["intraday_excluded"] == last
    assert r["as_of"] == prev
    assert r["price_traded"] == pytest.approx(traded[prev])
    assert r["compare"]["kind"] == "today_pit"
    assert r["compare"]["as_of"] == prev
    text = tm.render_text(r, "en")
    assert f"The {last} session is still trading" in text
    assert "is not a trading day" not in text


def test_closed_session_is_kept(monkeypatch, edgar):
    rows, _ = make_rows()
    last = rows[-1]["date"]
    meta, _, end = _session_meta(last)
    spy_rows, _ = make_rows(base=400.0)
    _patch_downloads(monkeypatch, {"XYZ": rows, "SPY": spy_rows},
                     {"XYZ": meta, "SPY": dict(meta, instrumentType="ETF")})
    monkeypatch.setattr(tm, "_now", lambda: end + 60)
    r = tm.timemachine("XYZ", "2023-06-01", lang="en")
    assert r["intraday_excluded"] is None
    assert r["compare"]["as_of"] == last


def test_series_cached_mid_session_is_refetched_after_the_close(monkeypatch):
    rows, _ = make_rows(n=60)
    last = rows[-1]["date"]
    meta, start, end = _session_meta(last)
    calls = []

    def fake(ticker, s, e):
        calls.append(ticker)
        return rows, meta

    monkeypatch.setattr(tm, "_download_bars", fake)
    clock = [start + 3600]
    monkeypatch.setattr(tm, "_now", lambda: clock[0])
    first = tm.load_series("XYZ", "2022-01-01")
    assert first.intraday_excluded == last and first.bars[-1]["date"] != last
    assert tm.load_series("XYZ", "2022-01-01") is first          # still trading: cached
    clock[0] = end + 60
    after = tm.load_series("XYZ", "2022-01-01")                   # closed: refetched
    assert len(calls) == 2
    assert after.intraday_excluded == "" and after.bars[-1]["date"] == last
