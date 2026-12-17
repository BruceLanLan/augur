# -*- coding: utf-8 -*-
"""v15 consensus scoring corrections (stream SC).

Each class pins one correction: non-finite / zero-weight readings, low
participation confidence, symmetric diversity penalty, one-scale industry
weights, score-derived signal, position sizing, signed-score IC, sector
word matching, crypto abstention.
"""


import pytest

from augur.consensus.engine import ConsensusEngine
from augur.personas.base import AgentResponse, MarketContext, SignalType


def _resp(aid, signal, score, confidence=0.7, coverage=1.0):
    return AgentResponse(
        agent_id=aid, agent_name=aid, signal=signal, confidence=confidence,
        score=score, reasoning="", coverage_confidence=coverage,
    )


def _compute(results, ticker="", context=None):
    return ConsensusEngine().compute(results, ticker=ticker, context=context)


class TestNonFiniteAndZeroWeight:
    def test_nan_score_is_skipped_not_poisoning(self):
        results = {
            "buffett": _resp("buffett", SignalType.BULLISH, 8.0),
            "graham": _resp("graham", SignalType.BULLISH, 8.0),
            "munger": _resp("munger", SignalType.BULLISH, 8.0),
            "lynch": _resp("lynch", SignalType.BEARISH, float("nan")),
        }
        c = _compute(results)
        assert not c.metadata.get("consensus_withheld")
        assert c.score == pytest.approx(8.0, abs=1e-9)
        assert c.signal == SignalType.BULLISH
        assert "lynch" not in c.metadata["weighting"]["agent_weights"]

    def test_all_nan_is_withheld_no_usable_weight(self):
        results = {
            a: _resp(a, SignalType.BULLISH, float("nan")) for a in ("buffett", "graham", "munger")
        }
        c = _compute(results)
        assert c.metadata["consensus_withheld"] is True
        assert c.metadata["withheld_code"] == "no_usable_weight"
        assert c.metadata["nonfinite_agents"] == ["buffett", "graham", "munger"]
        assert c.confidence == 0.0
        assert c.metadata["position_pct"] == 0.0

    def test_zero_coverage_everywhere_is_withheld(self):
        results = {
            a: _resp(a, SignalType.BULLISH, 8.0, coverage=0.0) for a in ("buffett", "graham", "munger")
        }
        c = _compute(results)
        assert c.metadata["withheld_code"] == "no_usable_weight"

    def test_all_error_is_withheld(self):
        results = {
            a: _resp(a, SignalType.ERROR, 0.0, confidence=0.0, coverage=0.0)
            for a in ("buffett", "graham")
        }
        c = _compute(results)
        assert c.metadata["withheld_code"] == "no_usable_weight"

    def test_display_helpers_know_the_code(self):
        from augur.consensus_display import display_signal, withheld_position_text

        results = {"buffett": _resp("buffett", SignalType.BULLISH, float("inf"))}
        c = _compute(results)
        assert display_signal(c) == "WITHHELD (no usable weight)"
        assert withheld_position_text(c) == "n/a (no usable weight)"


class TestLowParticipationConfidence:
    def test_low_participation_does_not_raise_confidence(self):
        results = {
            "buffett": _resp("buffett", SignalType.BULLISH, 8.0, confidence=0.05),
            "graham": _resp("graham", SignalType.BULLISH, 8.0, confidence=0.05),
        }
        c = _compute(results)
        assert c.metadata["low_participation"] is True
        assert c.confidence < 0.2
        assert c.confidence == pytest.approx(0.05, abs=0.02)


class TestSymmetricDiversityPenalty:
    def test_both_members_of_a_correlated_pair_get_the_same_factor(self):
        from augur.consensus.engine import _diversity_penalties

        corr = {"duan_yongping": {"zhang_lei": 0.8}, "zhang_lei": {}}
        pen = _diversity_penalties(corr, ["zhang_lei", "duan_yongping", "buffett"])
        assert pen["zhang_lei"] == pytest.approx(0.9)
        assert pen["duan_yongping"] == pytest.approx(0.9)
        assert pen["buffett"] == pytest.approx(1.0)

    def test_penalty_independent_of_order(self):
        from augur.consensus.engine import _diversity_penalties

        corr = {"a": {"b": 0.9, "c": 0.75}, "b": {"a": 0.9}, "c": {"a": 0.75}}
        p1 = _diversity_penalties(corr, ["a", "b", "c"])
        p2 = _diversity_penalties(corr, ["c", "b", "a"])
        assert p1 == p2
        assert p1["a"] == pytest.approx(0.8 * 0.95)

    def test_shipped_matrix_pairs_weigh_equally(self):
        """With the shipped matrix, zhang_lei and duan_yongping (corr 0.757)
        no longer differ only because of alphabetical order."""
        results = {a: _resp(a, SignalType.NEUTRAL, 5.0)
                   for a in ("duan_yongping", "zhang_lei", "buffett")}
        w = _compute(results)
        aw = w.metadata["weighting"]["agent_weights"]
        assert aw["duan_yongping"] == pytest.approx(aw["zhang_lei"])
        assert aw["buffett"] > aw["zhang_lei"]


_ALL18 = ("arps", "aschenbrenner", "buffett", "cathie_wood", "dalio", "dan_bin", "dayu",
          "duan_yongping", "fisher", "graham", "li_lu", "lynch", "marks", "munger",
          "serenity", "soros", "thiel", "zhang_lei")


class TestOneScaleIndustryWeights:
    def _weights(self, sector, industry, ticker="NVDA"):
        ctx = MarketContext(ticker=ticker, price=100.0, pe=30.0, sector=sector, industry=industry)
        results = {a: _resp(a, SignalType.NEUTRAL, 5.0) for a in _ALL18}
        c = _compute(results, ticker=ticker, context=ctx)
        return c.metadata["weighting"]["agent_weights"]

    def test_tech_multipliers_are_relative_to_equal_base(self):
        w = self._weights("Technology", "Semiconductors")
        # Neither agent is in a correlated pair, so the ratio is the multiplier ratio.
        assert w["cathie_wood"] / w["buffett"] == pytest.approx(1.45 / 0.88, rel=1e-3)
        # An agent the tech table does not list keeps multiplier 1.0; the
        # listed ones are rescaled to mean 1 (raw tech mean 8.0/7).
        tech_mean = 8.0 / 7
        assert w["dalio"] / w["buffett"] == pytest.approx(tech_mean / 0.88, rel=1e-3)
        total = sum(w.values())
        # No engine x1.3 on top: cathie_wood is ~7.6% of the weight, not 13.4%.
        assert w["cathie_wood"] / total < 0.09

    def test_general_industry_is_equal_weight(self):
        w = self._weights("", "", ticker="ZZZZ")
        assert w["buffett"] == pytest.approx(w["dalio"])
        assert w["cathie_wood"] == pytest.approx(w["serenity"])

    def test_trained_matrix_is_rescaled_to_mean_one(self):
        from augur.consensus.industry_matrix import get_industry_multipliers

        m = get_industry_multipliers("technology", {"technology": {"a": 3.0, "b": 1.0}})
        assert m == {"a": pytest.approx(1.5), "b": pytest.approx(0.5)}

    @pytest.mark.parametrize("sector", ["technology", "financial", "healthcare", "consumer",
                                        "energy", "industrials", "materials", "utilities",
                                        "real_estate", "communication", "china"])
    def test_builtin_matrix_has_mean_one(self, sector):
        """v15: the built-in rows are on the same scale as a trained matrix
        (raw rows had means 1.08-1.26, tilting the consensus to listed agents)."""
        from augur.consensus.industry_matrix import _SECTOR_WEIGHTS, get_industry_multipliers

        m = get_industry_multipliers(sector)
        assert sum(m.values()) / len(m) == pytest.approx(1.0)
        raw = _SECTOR_WEIGHTS[sector]
        a, b = sorted(raw)[:2]
        assert m[a] / m[b] == pytest.approx(raw[a] / raw[b])


class TestSignalFromScore:
    def test_vote_and_score_cannot_disagree(self):
        """10 bullish at 5.5 vs 8 bearish at 1.0 used to be BULLISH with score 3.78."""
        ids = list(_ALL18)
        results = {a: _resp(a, SignalType.BULLISH, 5.5) for a in ids[:10]}
        results.update({a: _resp(a, SignalType.BEARISH, 1.0) for a in ids[10:]})
        c = _compute(results)
        assert c.score <= 4.0
        assert c.signal == SignalType.BEARISH
        votes = c.metadata["vote_weights"]
        assert votes["bullish"] > votes["bearish"]  # the head-count still leans bullish

    @pytest.mark.parametrize("score,expected", [
        (7.0, SignalType.BULLISH), (6.99, SignalType.NEUTRAL),
        (4.0, SignalType.BEARISH), (4.01, SignalType.NEUTRAL),
    ])
    def test_thresholds_match_persona_defaults(self, score, expected):
        results = {a: _resp(a, SignalType.NEUTRAL, score) for a in ("buffett", "dalio", "soros")}
        assert _compute(results).signal == expected

    def test_signal_from_score_helper(self):
        from augur.personas.base import signal_from_score

        assert signal_from_score(8.0) == SignalType.BULLISH
        assert signal_from_score(5.0) == SignalType.NEUTRAL
        assert signal_from_score(2.0) == SignalType.BEARISH


class TestPositionSize:
    def test_no_floor_and_honest_method(self):
        results = {a: _resp(a, SignalType.BULLISH, 8.0, confidence=0.6)
                   for a in ("buffett", "dalio", "soros")}
        c = _compute(results)
        ps = c.metadata["position_sizing"]
        assert "Kelly" not in ps["rationale"] and "kelly" not in ps["method"].lower()
        expected = 0.5 * ((c.score - 5) / 5) * c.confidence * 100
        assert ps["position_pct"] == pytest.approx(expected, abs=0.051)

    def test_neutral_band_gets_zero(self):
        results = {a: _resp(a, SignalType.BULLISH, 6.5, confidence=0.9)
                   for a in ("buffett", "dalio", "soros")}
        c = _compute(results)
        assert c.signal == SignalType.NEUTRAL
        assert c.metadata["position_pct"] == 0.0

    def test_deprecated_display_alias(self):
        from augur.consensus_display import withheld_kelly_text, withheld_position_text

        assert withheld_kelly_text is withheld_position_text


class TestCenteredScoreIC:
    def _records(self, rows):
        from augur.backtest import BacktestRecord

        return [
            BacktestRecord(date=f"2026-01-{i + 1:02d}", ticker="T", agent_id="a",
                           signal=sig, score=score, confidence=0.7,
                           actual_return_20d=ret)
            for i, (sig, score, ret) in enumerate(rows)
        ]

    def test_ic_is_monotonic_in_score(self):
        """Higher score, higher return: IC must be +1. The old +/-score
        mapping ranked bearish 3.9 (-3.9) below bearish 1.0 (-1.0)."""
        from augur.backtest import Backtester

        recs = self._records([
            ("bearish", 1.0, -0.10), ("bearish", 3.9, -0.02),
            ("neutral", 5.5, 0.01), ("neutral", 6.5, 0.02), ("bullish", 8.0, 0.05),
        ])
        ics = Backtester()._calculate_ics(recs)
        assert ics[0].ic_20d == pytest.approx(1.0)

    def test_consensus_ic_uses_centered_score(self):
        from augur.backtest import Backtester

        recs = self._records([
            ("bearish", 1.0, -0.10), ("bearish", 3.9, -0.02), ("bullish", 8.0, 0.05),
        ])
        ic = Backtester()._calculate_consensus_ic(recs, [r.date for r in recs], "T", [], [])
        assert ic == pytest.approx(1.0)

    def test_oos_probability_from_centered_score(self):
        from augur.consensus.oos_harness import _score_to_prob

        assert _score_to_prob(0.0) == pytest.approx(0.5)
        assert _score_to_prob(5.0) > 0.5 > _score_to_prob(-5.0)

    @pytest.mark.parametrize("n,k", [(1, 0), (2, 1), (4, 2), (5, 2), (6, 3), (18, 3)])
    def test_top_bottom_never_overlap(self, n, k):
        from augur.backtest import AgentIC, format_ic_summary

        ics = [AgentIC(agent_id=f"agent{i}", ic_20d=1.0 - i / 10) for i in range(n)]
        import re

        text = format_ic_summary(ics, 0.1, "T", lang="en")
        counts = {f"agent{i}": len(re.findall(rf"\bagent{i}\b", text)) for i in range(n)}
        # Each agent appears at most once: the two lists never overlap.
        assert max(counts.values()) <= 1
        assert sum(counts.values()) == max(k, 1) + k


class TestSectorWordMatching:
    @pytest.mark.parametrize("text,kw,expected", [
        ("technology", "tech", True), ("biotechnology", "tech", False),
        ("semiconductors", "semiconductor", True), ("specialty retail", "ai", False),
        ("entertainment", "ai", False), ("ai infrastructure", "ai", True),
        ("specialty industrial machinery", "gene", False), ("gene therapy", "gene", True),
        ("oil & gas e&p", "oil", True),
    ])
    def test_has_word(self, text, kw, expected):
        from augur.personas.base import has_word

        assert has_word(text, kw) is expected

    @pytest.mark.parametrize("sector,industry,key", [
        ("Healthcare", "Biotechnology", "healthcare"),
        ("Technology", "Semiconductors", "technology"),
        ("Consumer Cyclical", "Internet Retail", "technology"),
        ("Financial Services", "Banks - Diversified", "financial"),
        ("Energy", "Oil & Gas Integrated", "energy"),
        ("Communication Services", "Entertainment", "communication"),
        ("Biotechnology", "", "general"),  # a provider putting the industry in sector
    ])
    def test_classify_industry_provider_strings(self, sector, industry, key):
        from augur.consensus.industry_matrix import classify_industry

        assert classify_industry(sector, industry)[0] == key

    def test_aschenbrenner_compute_ignores_biotech(self):
        from augur.personas.aschenbrenner import AschenbrennerAgent

        ctx = MarketContext(ticker="X", price=10, pe=20, sector="Healthcare", industry="Biotechnology")
        assert AschenbrennerAgent().analyze(ctx).metadata["factors"]["compute_infrastructure"] == 3.0

    def test_serenity_ai_keyword_not_in_retail(self):
        from augur.personas.serenity import SerenityAgent

        ctx = MarketContext(ticker="X", price=10, pe=20, sector="Consumer Cyclical",
                            industry="Specialty Retail")
        assert SerenityAgent().analyze(ctx).metadata["factors"]["ai_compute_demand"] == 5


def _crypto_ctx():
    return MarketContext(
        ticker="BTC-USD", price=45000.0, market_cap=900.0, asset_type="crypto",
        sma20=50000.0, sma50=62000.0, sma200=69000.0, rsi=30.0, macd=-4900.0,
        macd_signal=-5100.0, macd_histogram=200.0, volatility_20d=0.79,
        price_vs_52w_high=-54.0, price_vs_52w_low=10.0, atr=3000.0, change_pct=0.02,
    )


class TestCryptoTakesTheNonCompanyPath:
    @pytest.mark.parametrize("ticker,qt,expected", [
        ("BTC-USD", "CRYPTOCURRENCY", "crypto"), ("ETH-USD", "", "crypto"),
        ("SOL-USDT", "", "crypto"), ("BRK-B", "EQUITY", "equity"), ("SPY", "ETF", "etf"),
    ])
    def test_asset_type_for(self, ticker, qt, expected):
        from augur.datasources.fund_profile import asset_type_for

        assert asset_type_for(ticker, qt) == expected

    def test_company_masters_abstain_on_crypto(self):
        from augur.personas.buffett import BuffettAgent

        r = BuffettAgent().analyze(_crypto_ctx())
        assert r.metadata["not_applicable"] is True and r.metadata["reason"] == "crypto"

    def test_crypto_consensus_is_labelled_crypto(self):
        from augur.registry import AgentRegistry, DecisionCoordinator

        coord = DecisionCoordinator(AgentRegistry())
        ctx = _crypto_ctx()
        results = coord.analyze_with_all(ctx)
        c = coord.get_consensus(results, ticker="BTC-USD", context=ctx)
        voting = sorted(a for a, r in results.items() if not (r.metadata or {}).get("not_applicable"))
        assert voting == ["arps", "dalio", "marks", "soros"]
        assert c.metadata["asset_type"] == "crypto"
        assert c.metadata["fund_basis"]["asset_class"] == "crypto"
        assert "etf_findings" not in c.metadata
        assert c.metadata["position_pct"] == 0.0

    def test_cli_block_says_crypto_not_fund(self):
        from augur.cli_commands.analysis import fund_consensus_lines
        from augur.registry import AgentRegistry, DecisionCoordinator

        coord = DecisionCoordinator(AgentRegistry())
        ctx = _crypto_ctx()
        results = coord.analyze_with_all(ctx)
        c = coord.get_consensus(results, ticker="BTC-USD", context=ctx)
        text = "\n".join(fund_consensus_lines("BTC-USD", ctx, results, c))
        assert "n/a (crypto)" in text and "Crypto consensus" in text
        assert "ETF profile" not in text and "funds" not in text


class TestMissingFieldsRenderedAsNA:
    def _ctx(self, monkeypatch):
        import augur.data as data

        class _P:
            name = "fake"

            def fetch(self, ticker):
                return {"price": 50.0, "pe": 0.0, "roe": 0.12, "gross_margins": 0.0,
                        "market_cap": 0.0, "beta_1y": 1.0, "sma50": 48.0,
                        "missing_fields": ["pe", "gross_margins", "market_cap", "beta_1y"]}

        monkeypatch.setattr(data, "_get_providers", lambda: [_P()])
        return data._build_context_from_providers("ZZTEST")

    def test_provider_missing_fields_are_flagged(self, monkeypatch):
        ctx = self._ctx(monkeypatch)
        fa = ctx.field_availability
        assert fa["pe"] == fa["beta_1y"] == fa["market_cap"] == "missing"
        assert fa["roe"] == "live"
        # Personas still see the numeric defaults.
        assert ctx.pe == 0.0 and ctx.beta_1y == 1.0

    def test_summary_line_prints_na(self, monkeypatch):
        from augur.cli_helpers import fetch_summary_line

        line = fetch_summary_line(self._ctx(monkeypatch))
        assert "PE: n/a" in line and "GM: n/a" in line and "ROE: 12.00%" in line

    def test_hand_built_context_keeps_numbers(self):
        from augur.consensus_display import fmt_field

        ctx = MarketContext(ticker="X", pe=0.0)
        assert fmt_field(ctx, "pe", "{:.1f}") == "0.0"

    def test_yfinance_lists_absent_info_keys(self):
        from augur.datasources.yfinance_provider import _INFO_SOURCES

        assert _INFO_SOURCES["beta_1y"] == ("beta",)
        assert set(_INFO_SOURCES) >= {"pe", "pb", "roe", "gross_margins", "market_cap"}

    def test_arps_reasoning_does_not_print_stand_in_iv(self):
        from augur.personas.arps import ArpsAgent

        ctx = MarketContext(ticker="X", price=10.0, pe=15.0, volatility_20d=0.0,
                            field_availability={"beta_1y": "missing", "market_cap": "missing"})
        text = ArpsAgent().analyze(ctx).reasoning
        assert "20.0%" not in text and "Beta: 1.00" not in text and "0.0B" not in text


def test_yfinance_fetch_lists_absent_and_nan_info_keys():
    from unittest.mock import MagicMock

    from augur.datasources.yfinance_provider import YFinanceProvider

    stock = MagicMock()
    stock.info = {"symbol": "ZZZ", "currentPrice": 10.0, "trailingPE": 15.0,
                  "beta": float("nan"), "returnOnEquity": 0.0}
    stock.history.return_value = MagicMock(empty=True)
    stock.funds_data = None
    yf = MagicMock()
    yf.Ticker.return_value = stock
    fields = YFinanceProvider(yf_loader=lambda: yf).fetch("ZZZ")
    missing = set(fields["missing_fields"])
    assert {"beta_1y", "market_cap", "gross_margins"} <= missing
    # Reported values, including a genuine 0, are not missing.
    assert "pe" not in missing and "roe" not in missing
    assert fields["beta_1y"] == pytest.approx(1.0)


def test_position_rationale_score_agrees_with_signal_v1501():
    """6.9909 NEUTRAL: the sizing rationale printed beside the signal reads
    score=6.99, not score=7.0."""
    results = {a: _resp(a, SignalType.NEUTRAL, 6.9909) for a in ("buffett", "dalio", "soros")}
    c = _compute(results)
    assert c.signal == SignalType.NEUTRAL
    rationale = c.metadata["position_sizing"]["rationale"]
    assert "score=6.99," in rationale and "score=7.0" not in rationale
