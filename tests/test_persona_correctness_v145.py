# -*- coding: utf-8 -*-
"""v14.5 persona correctness: a finding / printed value must be implied by
the conditions that produced it (no placeholder defaults shown as data)."""

import math

import pytest

from augur import indicators
from augur.personas.base import MarketContext


def _bars(n):
    closes = [100 + 10 * math.sin(i / 5.0) + i * 0.2 for i in range(n)]
    highs = [c + 1.5 + (i % 3) * 0.5 for i, c in enumerate(closes)]
    lows = [c - 1.0 - (i % 4) * 0.4 for i, c in enumerate(closes)]
    return closes, highs, lows


# ---------------------------------------------------------------- stoch_k

def test_stochastic_k_formula():
    closes = [10, 11, 12, 11, 13]
    highs = [10.5, 11.5, 12.5, 11.5, 13.2]
    lows = [9.5, 10.5, 11.5, 10.0, 12.0]
    # last 3 bars: HH = 13.2, LL = 10.0, C = 13
    assert indicators.stochastic_k(closes, highs, lows, period=3) == pytest.approx(
        100 * (13 - 10.0) / (13.2 - 10.0), abs=0.01)


def test_stochastic_k_missing_cases_are_none():
    closes, highs, lows = _bars(20)
    assert indicators.stochastic_k(closes[:10], highs[:10], lows[:10]) is None  # < 14 bars
    assert indicators.stochastic_k(closes) is None  # close-only
    assert indicators.stochastic_k(closes, [None] * 20, [None] * 20) is None
    flat = [5.0] * 20
    assert indicators.stochastic_k(flat, flat, flat) is None


def test_stoch_k_same_in_live_provider_and_replay():
    import pandas as pd
    from unittest.mock import MagicMock
    from augur.backtest import _technicals_as_of
    from augur.datasources.yfinance_provider import YFinanceProvider

    closes, highs, lows = _bars(63)
    expected = indicators.stochastic_k(closes, highs, lows, period=14)
    assert expected is not None

    ticker = MagicMock()
    ticker.info = {"symbol": "AAPL", "currentPrice": closes[-1], "quoteType": "EQUITY"}
    ticker.history.return_value = pd.DataFrame({"Close": closes, "High": highs, "Low": lows})
    yf = MagicMock()
    yf.Ticker.return_value = ticker
    live = YFinanceProvider(yf_loader=lambda: yf).fetch("AAPL")["stoch_k"]

    prices = [{"date": f"d{i}", "close": c, "high": h, "low": lo}
              for i, (c, h, lo) in enumerate(zip(closes, highs, lows))]
    replay = _technicals_as_of(prices, len(prices) - 1)["stoch_k"]

    assert live == pytest.approx(expected)
    assert replay == pytest.approx(expected)


def test_stoch_k_close_only_provider_is_none():
    import pandas as pd
    from unittest.mock import MagicMock
    from augur.datasources.yfinance_provider import YFinanceProvider
    closes, _, _ = _bars(63)
    ticker = MagicMock()
    ticker.info = {"symbol": "AAPL", "currentPrice": closes[-1], "quoteType": "EQUITY"}
    ticker.history.return_value = pd.DataFrame({"Close": closes})
    yf = MagicMock()
    yf.Ticker.return_value = ticker
    assert YFinanceProvider(yf_loader=lambda: yf).fetch("AAPL")["stoch_k"] is None


def test_market_context_stoch_k_defaults_to_missing():
    assert MarketContext(ticker="X").stoch_k is None


@pytest.mark.parametrize("lang", ["zh", "en"])
def test_dalio_missing_stoch_k_prints_no_number_and_is_not_scored(lang):
    from augur.personas.dalio import DalioAgent
    base = dict(ticker="X", lang=lang, price=100, sma20=95, sma50=90,
                macd=1, macd_signal=0.5, macd_histogram=0.5, rsi=55)
    missing = DalioAgent().analyze(MarketContext(**base))
    assert "Stochastic K: 50.0" not in missing.reasoning
    assert "Stochastic K: N/A" in missing.reasoning
    assert missing.metadata["factors"]["momentum"] == 8  # 5 + 3 (histogram), no stoch

    oversold = DalioAgent().analyze(MarketContext(stoch_k=20.0, **base))
    assert "Stochastic K: 20.0" in oversold.reasoning
    assert oversold.metadata["factors"]["momentum"] == 10


# ---------------------------------------------------------------- ARPS

@pytest.mark.parametrize("lang", ["zh", "en"])
def test_arps_dead_cross_finding_does_not_claim_golden_cross(lang):
    from augur.personas.arps import ArpsAgent
    # dead cross; above both SMAs (+2) and RSI 60 (+1) -> momentum 8
    ctx = MarketContext(ticker="X", lang=lang, price=100, sma20=95, sma50=90,
                        macd=-1, macd_signal=-0.5, macd_histogram=-0.5, rsi=60)
    r = ArpsAgent().analyze(ctx)
    text = " ".join(r.key_findings)
    assert "金叉" not in text and "golden" not in text.lower()
    assert ("50日均线上方" in text) if lang == "zh" else ("50-day average" in text)


@pytest.mark.parametrize("lang", ["zh", "en"])
def test_arps_below_averages_finding_does_not_claim_above(lang):
    from augur.personas.arps import ArpsAgent
    # golden cross (+2) + histogram (+1), price below both SMAs -> momentum 8
    ctx = MarketContext(ticker="0700.HK", lang=lang, price=80, sma20=95, sma50=90,
                        macd=1, macd_signal=0.5, macd_histogram=0.5, rsi=45)
    r = ArpsAgent().analyze(ctx)
    text = " ".join(r.key_findings)
    assert "均线上方" not in text and "above its" not in text


def test_arps_full_claim_keeps_original_text():
    from augur.personas.arps import ArpsAgent
    ctx = MarketContext(ticker="X", lang="en", price=100, sma20=95, sma50=90,
                        macd=1, macd_signal=0.5, macd_histogram=0.5, rsi=60)
    assert ("Strong technical momentum: MACD golden cross with price above its moving averages"
            in ArpsAgent().analyze(ctx).key_findings)


def test_arps_fund_dead_cross_finding_does_not_claim_golden_cross():
    from augur.personas.arps import ArpsAgent
    ctx = MarketContext(ticker="SPY", lang="en", asset_type="etf", price=100,
                        sma20=95, sma50=90, sma200=80, macd=-1, macd_signal=-0.5,
                        macd_histogram=-0.5, rsi=60, volatility_20d=0.15)
    r = ArpsAgent().analyze(ctx)
    text = " ".join(r.key_findings)
    assert "strong technical momentum" in text.lower()
    assert "golden" not in text.lower()


# ---------------------------------------------------------------- Aschenbrenner

def _moutai(lang="en"):
    return MarketContext(ticker="600519.SS", lang=lang, market_cap=250.0, roe=0.33,
                         gross_margins=0.92, operating_margins=0.65, pe=25,
                         revenue_growth=0.15, institutional_ownership=70.0,
                         sector="Consumer Defensive",
                         industry="Beverages - Wineries & Distilleries")


@pytest.mark.parametrize("lang", ["zh", "en"])
def test_aschenbrenner_non_ai_large_cap_takes_low_fit(lang):
    from augur.personas.aschenbrenner import AschenbrennerAgent
    r = AschenbrennerAgent().analyze(_moutai(lang))
    assert r.coverage_confidence == pytest.approx(0.25)
    text = " ".join(r.key_findings)
    assert "AGI" not in text.replace("Aschenbrenner", "")
    assert "AI正在强化" not in text and "AI is reinforcing" not in text
    assert len(r.key_findings) == 1  # just the low-fit note


def test_aschenbrenner_fast_growing_biotech_is_low_fit():
    from augur.personas.aschenbrenner import AschenbrennerAgent, has_ai_sector_evidence
    assert not has_ai_sector_evidence("Healthcare", "Biotechnology")
    ctx = MarketContext(ticker="BIO", lang="en", market_cap=150.0, roe=0.25,
                        revenue_growth=0.60, gross_margins=0.80,
                        sector="Healthcare", industry="Biotechnology")
    r = AschenbrennerAgent().analyze(ctx)
    assert r.coverage_confidence == pytest.approx(0.25)
    assert not any("AI revenue" in f for f in r.key_findings)


def test_aschenbrenner_semiconductor_keeps_agi_findings():
    from augur.personas.aschenbrenner import AschenbrennerAgent
    ctx = MarketContext(ticker="NVDA", lang="en", market_cap=3000.0, roe=0.9,
                        revenue_growth=1.2, gross_margins=0.75, operating_margins=0.6,
                        pe=55, sector="Technology", industry="Semiconductors")
    r = AschenbrennerAgent().analyze(ctx)
    assert r.coverage_confidence >= 0.7
    assert any("compute" in f.lower() for f in r.key_findings)


def test_aschenbrenner_unknown_sector_withholds_claims_keeps_coverage():
    """Historical replays carry no sector: AGI claims are withheld, but the
    coverage weight is not changed (fit unknown, not shown poor)."""
    from augur.personas.aschenbrenner import AschenbrennerAgent
    ctx = MarketContext(ticker="X", lang="en", market_cap=250.0, roe=0.33)
    r = AschenbrennerAgent().analyze(ctx)
    assert r.coverage_confidence == pytest.approx(0.7)
    assert len(r.key_findings) == 1 and "unknown" in r.key_findings[0]


def test_aschenbrenner_vision_finding_names_only_true_basis():
    from augur.personas.aschenbrenner import AschenbrennerAgent
    ctx = MarketContext(ticker="AAPL", lang="en", market_cap=3200.0, roe=1.45,
                        gross_margins=0.46, pe=32, institutional_ownership=62.0,
                        insider_ownership=0.1, sector="Technology",
                        industry="Consumer Electronics")
    text = " ".join(AschenbrennerAgent().analyze(ctx).key_findings)
    assert "High insider ownership" not in text
    assert "institutional ownership 62.0%" in text


def test_aschenbrenner_comm_services_not_both_agi_and_not_tech():
    from augur.personas.aschenbrenner import AschenbrennerAgent
    ctx = MarketContext(ticker="0700.HK", lang="en", market_cap=3500.0, roe=0.21,
                        gross_margins=0.52, operating_margins=0.32, pe=18,
                        sector="Communication Services",
                        industry="Internet Content & Information")
    r = AschenbrennerAgent().analyze(ctx)
    assert not any("Not a tech business" in x for x in r.risks)
    moutai = AschenbrennerAgent().analyze(_moutai())
    assert any("Not a tech business" in x for x in moutai.risks)


# ---------------------------------------------------------------- Serenity

def test_serenity_energy_findings_and_not_ai_risk_are_exclusive():
    from augur.personas.serenity import SerenityAgent
    for sector, industry in [("Energy", "Oil & Gas Integrated"),
                             ("Basic Materials", "Specialty Chemicals"),
                             ("Consumer Defensive", "Beverages - Wineries & Distilleries")]:
        ctx = MarketContext(ticker="X", lang="en", revenue_growth=0.4, gross_margins=0.7,
                            market_cap=3.0, sector=sector, industry=industry)
        r = SerenityAgent().analyze(ctx)
        applicable = not any("fits this company poorly" in f for f in r.key_findings)
        not_ai = any("Chokepoint Theory applies poorly" in x for x in r.risks)
        assert not (applicable and not_ai), (sector, r.key_findings, r.risks)


def test_serenity_fast_growing_retailer_is_not_applicable():
    from augur.personas.serenity import SerenityAgent
    ctx = MarketContext(ticker="RTL", lang="en", revenue_growth=0.6, market_cap=50.0,
                        sector="Consumer Cyclical", industry="Specialty Retail")
    r = SerenityAgent().analyze(ctx)
    assert r.coverage_confidence == pytest.approx(0.25)
    assert not any("AI-compute beneficiary" in f for f in r.key_findings)


def test_serenity_findings_match_triggering_conditions():
    """AAPL live (2026-12): MACD below signal yet "momentum turning up", and
    15% growth reported as "NeoCloud-grade growth confirmed"."""
    from augur.personas.serenity import SerenityAgent
    ctx = MarketContext(ticker="AAPL", lang="en", revenue_growth=0.151, rsi=53.5,
                        macd=-0.5, macd_signal=0.2, price_vs_52w_high=-2.4,
                        gross_margins=0.488, market_cap=3500.0, debt_ratio=0.72,
                        sector="Technology", industry="Consumer Electronics")
    r = SerenityAgent().analyze(ctx)
    text = " ".join(r.key_findings)
    assert "momentum turning up" not in text
    assert "NeoCloud-grade growth confirmed" not in text
    assert "MACD has not turned up" in text


# ---------------------------------------------------------------- item 4

def test_thiel_founder_finding_without_insider_data_does_not_claim_it():
    from augur.personas.thiel import ThielAgent
    ctx = MarketContext(ticker="X", lang="en", gross_margins=0.7, revenue_growth=0.3,
                        debt_ratio=0.1, sector="Technology", industry="Software")
    text = " ".join(ThielAgent().analyze(ctx).key_findings)
    assert "insider ownership (score" not in text and "strong insider ownership" not in text
    assert "High founder-quality score" in text


@pytest.mark.parametrize("mod,cls", [("zhang_lei", "ZhangLeiAgent"), ("dan_bin", "DanBinAgent")])
def test_positive_fcf_not_claimed_without_it(mod, cls):
    import importlib
    agent = getattr(importlib.import_module(f"augur.personas.{mod}"), cls)()
    ctx = MarketContext(ticker="X", lang="en", fcf=0.0, revenue_growth=0.4,
                        earnings_growth=0.3, gross_margins=0.7, operating_margins=0.3,
                        roe=0.25, market_cap=30.0, pe=30)
    findings = agent.analyze(ctx).key_findings
    assert findings, "context should trigger the growth / business-model finding"
    assert not any("positive FCF" in f and "not confirmed" not in f for f in findings)


def test_duan_clarity_fcf_has_unit_and_no_zero():
    from augur.personas.duan_yongping import DuanYongpingAgent
    base = dict(ticker="X", lang="en", revenue=50.0, gross_margins=0.4, pe=20)
    no_fcf = DuanYongpingAgent().analyze(MarketContext(fcf=0.0, **base)).key_findings
    assert not any("FCF=0" in f for f in no_fcf)
    with_fcf = DuanYongpingAgent().analyze(MarketContext(fcf=9.0, **base))
    assert any("FCF=$9.0B" in f for f in with_fcf.key_findings)
    assert "FCF: $9.0B" in with_fcf.reasoning


@pytest.mark.parametrize("lang", ["zh", "en"])
def test_marks_pe_reference_is_labelled_and_missing_pe_not_fear(lang):
    from augur.personas.marks import MarksAgent
    r = MarksAgent().analyze(MarketContext(ticker="X", lang=lang, pe=0))
    assert ("恐惧端" not in r.reasoning.split("\n")[3]) if lang == "zh" else \
        ("fear end" not in r.reasoning)
    assert ("全市场参考PE" in r.reasoning) if lang == "zh" else \
        ("market reference PE" in r.reasoning)
    assert "历史均值" not in r.reasoning and "historical average" not in r.reasoning


def test_lynch_no_operating_leverage_claim_when_earnings_shrink():
    from augur.personas.lynch import LynchAgent
    ctx = MarketContext(ticker="X", lang="en", revenue_growth=-0.10, earnings_growth=-0.05)
    assert not any("operating leverage" in f for f in LynchAgent().analyze(ctx).key_findings)


def test_stoch_k_none_is_marked_missing_in_field_availability(monkeypatch):
    """A stoch_k the provider could not compute is "missing", not "live"."""
    import augur.data as data_mod

    class _Fake:
        name = "fake"

        def fetch(self, ticker):
            return {"price": 10.0, "rsi": 55.0, "stoch_k": None}

    monkeypatch.setattr(data_mod, "_get_providers", lambda: [_Fake()])
    ctx = data_mod._build_context_from_providers("X")
    assert ctx.stoch_k is None
    assert ctx.field_availability["stoch_k"] == "missing"
    assert ctx.field_availability["rsi"] == "live"
