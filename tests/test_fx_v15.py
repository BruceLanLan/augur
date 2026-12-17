# -*- coding: utf-8 -*-
"""v15 stream FX: post-integration fix-ups.

Index / crypto replays take the technical-only path (backtest and time
machine), the backtest's majority rule is labelled as a vote over the
masters' signals, and assorted localisation fixes. Hermetic.
"""

import math
from unittest.mock import patch

import pytest

from augur.backtest import Backtester
from augur.consensus import edgar_fundamentals as _ef
from augur.etf import FUND_APPLICABLE_PERSONAS

# conftest stubs fetch_edgar_fundamentals per test; keep the real one.
_REAL_FETCH_EDGAR = _ef.fetch_edgar_fundamentals


def _tmp_bt(tmp_path, monkeypatch):
    monkeypatch.setattr(Backtester, "RECORDS_DIR", tmp_path)
    monkeypatch.setattr(Backtester, "RECORDS_FILE", tmp_path / "records.jsonl")
    return Backtester()


def _wavy_prices(n):
    out = []
    for i in range(n):
        c = 100.0 * (1.0005 ** i) * (1 + 0.08 * math.sin(i / 9.0))
        out.append({"date": f"D{i:04d}", "open": round(c * 0.997, 4), "high": c * 1.01,
                    "low": c * 0.99, "close": round(c, 4), "volume": 1000})
    return out


# ---------------------------------------------------------------- item 1: replay path

@pytest.mark.parametrize("ticker,asset_type", [("BTC-USD", "crypto"), ("^GSPC", "index")])
def test_index_and_crypto_replay_use_the_live_voters(tmp_path, monkeypatch, ticker, asset_type):
    from augur.cli_commands.backtest import format_pnl

    days = 80
    prices = _wavy_prices(days + 60 + 260)
    bt = _tmp_bt(tmp_path, monkeypatch)

    def no_sec(*a, **k):
        raise AssertionError("index / crypto replays must not look up SEC data")

    with patch("augur.data.fetch_history", return_value=prices), \
         patch("augur.consensus.edgar_fundamentals.fetch_edgar_fundamentals", side_effect=no_sec), \
         patch("augur.consensus.edgar_fundamentals.traded_prices", side_effect=no_sec):
        res = bt.run_live_backtest(ticker, days=days, asset_type=asset_type)
    assert res.no_signal_reason is None
    assert res.asset_type == asset_type
    agents = {r.agent_id for r in res.records}
    # Same voters as a live analysis: arps / dalio / marks / soros; company
    # masters abstain and leave no record.
    assert agents and agents <= set(FUND_APPLICABLE_PERSONAS)
    assert all(r.asset_type == asset_type for r in res.records)
    p = res.pnl
    assert p["status"] == "ok" and p["asset_type"] == asset_type
    assert p["consensus_method"].startswith("fund rule")
    zh, en = format_pnl(p, lang="zh"), format_pnl(p, lang="en")
    kind_zh = "加密资产" if asset_type == "crypto" else "指数"
    kind_en = "Crypto" if asset_type == "crypto" else "Index"
    assert f"{kind_zh}回放" in zh and f"{kind_en} replay" in en
    assert "基金回放" not in zh and "Fund replay" not in en


def test_time_machine_crypto_takes_the_technical_path():
    from augur import timemachine as tm
    from tests.test_timemachine_core import make_rows, series_from

    rows, _ = make_rows()
    asof = tm.build_context_as_of("BTC-USD", "2023-06-01",
                                  series=series_from(rows, "CRYPTOCURRENCY"))
    assert asof.asset_type == "crypto"
    assert asof.coverage == tm.COVERAGE_FUND
    personas, consensus = tm.run_as_of(asof, regime_features={"vix": 15.0, "regime": "SIDEWAYS"})
    applicable = sorted(a for a, p in personas.items() if p["applicable"])
    assert applicable == sorted(FUND_APPLICABLE_PERSONAS)
    assert tm.coverage_label(asof.coverage, "zh", asset_type="crypto").startswith("加密资产")
    assert tm.coverage_label(asof.coverage, "en", asset_type="index").startswith("Index")
    # ETF keeps its label.
    assert tm.coverage_label(asof.coverage, "en", asset_type="etf").startswith("Fund")


def test_time_machine_index_skips_sec_and_profile():
    from augur import timemachine as tm
    assert tm._symbol_is_non_company("^GSPC")
    assert tm._symbol_is_non_company("BTC-USD")
    assert not tm._symbol_is_non_company("SPY")
    assert not tm._symbol_is_non_company("AAPL")


# ---------------------------------------------------------------- item 5: N9 fields

def _use_facts(monkeypatch, facts):
    from tests.test_timemachine_core import _FakeClient
    client = _FakeClient(facts)
    monkeypatch.setattr(_ef, "_get_client", lambda: client)
    monkeypatch.setattr(_ef, "fetch_edgar_fundamentals", _REAL_FETCH_EDGAR)


def _facts_with(extra):
    from tests.test_timemachine_core import _rec, make_facts
    facts = make_facts(shares=1e9)

    def inst(v22, v23):
        return [_rec(v22, "2022-12-31", "2023-02-15"), _rec(v23, "2023-12-31", "2024-02-15")]

    gaap = facts["facts"]["us-gaap"]
    for tag, (v22, v23) in extra.items():
        gaap[tag] = {"units": {"USD": inst(v22, v23)}}
    return facts


def test_edgar_derives_revenue_ps_roa_quick_ratio(monkeypatch):
    from augur.consensus import edgar_fundamentals as ef

    _use_facts(monkeypatch, _facts_with({"AssetsCurrent": (14e9, 18e9),
                                         "LiabilitiesCurrent": (8e9, 10e9),
                                         "InventoryNet": (3e9, 4e9)}))
    out = ef.fetch_edgar_fundamentals("XYZ", "2024-06-03", price=50.0)
    assert not out.get("insufficient")
    # FY2023 (filed 2024-02-15): revenue 25e9, net income 5e9, assets 60e9.
    assert out["revenue"] == pytest.approx(25.0)                  # billions
    assert out["market_cap"] == pytest.approx(50.0)               # 50 x 1e9 shares
    assert out["ps"] == pytest.approx(50.0 / 25.0)
    assert out["roa"] == pytest.approx(5e9 / 60e9)
    assert out["quick_ratio"] == pytest.approx((18e9 - 4e9) / 10e9)
    assert out["current_ratio"] == pytest.approx(18e9 / 10e9)
    # Point in time: before the FY2023 filing, FY2022 figures.
    early = ef.fetch_edgar_fundamentals("XYZ", "2023-06-01", price=50.0)
    assert early["revenue"] == pytest.approx(20.0)
    assert early["roa"] == pytest.approx(4e9 / 50e9)
    assert early["quick_ratio"] == pytest.approx((14e9 - 3e9) / 8e9)


def test_edgar_quick_ratio_needs_reported_inventory(monkeypatch):
    from augur.consensus import edgar_fundamentals as ef

    _use_facts(monkeypatch, _facts_with({"AssetsCurrent": (14e9, 18e9),
                                         "LiabilitiesCurrent": (8e9, 10e9)}))
    out = ef.fetch_edgar_fundamentals("XYZ", "2024-06-03", price=50.0)
    assert out["current_ratio"] == pytest.approx(1.8)
    assert out["quick_ratio"] == 0.0   # not computed: no inventory tag


def test_replay_context_carries_the_new_fields(tmp_path, monkeypatch):
    from augur.personas.base import MarketContext

    seen = []
    orig = MarketContext.__init__

    def spy(self, *a, **kw):
        orig(self, *a, **kw)
        seen.append((self.revenue, self.ps, self.roa, self.quick_ratio))

    monkeypatch.setattr(MarketContext, "__init__", spy)
    bt = _tmp_bt(tmp_path, monkeypatch)
    hist = [{"date": f"D{i}", "price": 100.0, "revenue": 25.0, "ps": 2.0, "roa": 0.08,
             "quick_ratio": 1.4} for i in range(6)]
    fwd = [{"date": f"D{i}", "return_20d": 0.01} for i in range(6)]
    bt.run_backtest("T", hist, fwd)
    assert seen and all(v == pytest.approx((25.0, 2.0, 0.08, 1.4)) for v in seen)


def test_filing_delta_output_has_no_inventory_key(monkeypatch):
    from augur.consensus import edgar_fundamentals as ef
    assert "inventory" not in ef._CONCEPT_TAGS


# ---------------------------------------------------------------- item 2: rule label

def test_pnl_states_majority_is_not_the_live_consensus(tmp_path, monkeypatch):
    from augur.backtest_pnl import RULE_LABELS, RULES, PnLConfig, run_pnl
    from augur.cli_commands.backtest import format_pnl

    assert set(RULE_LABELS) == set(RULES)
    assert RULES == ("majority", "mean_score", "net_vote", "agreement")  # pre-registered set unchanged
    bars = [{"date": f"D{i:03d}", "open": 100.0 + i, "close": 100.5 + i} for i in range(70)]
    recs = [{"date": f"D{i:03d}", "agent_id": a, "signal": "bullish", "score": 7.5}
            for i in range(69) for a in ("buffett", "munger", "lynch")]
    p = run_pnl(recs, bars, PnLConfig())
    assert p["rule_label"] == "majority vote of the masters' signals (not the live consensus score)"
    assert "not the live consensus score" in p["consensus_method"]
    assert "不是实时分析的共识评分" in format_pnl(p, lang="zh")
    assert "not the live consensus" in format_pnl(p, lang="en")


# ---------------------------------------------------------------- V1: replay == time machine

def test_backtest_replay_day_matches_time_machine_for_every_master(tmp_path, monkeypatch):
    """Same day, same data: the backtest replay context and the time machine
    context give every master the same score and signal (sector included)."""
    from augur import timemachine as tm
    from tests.test_timemachine_core import make_facts, make_rows, series_from

    tm.clear_caches()
    rows, _ = make_rows(n=700)          # no split, no dividend: adjusted == traded
    facts = make_facts()
    _use_facts(monkeypatch, facts)
    profile = {"sector": "Technology", "industry": "Software - Infrastructure",
               "quote_type": "EQUITY", "name": "XYZ Corp"}
    monkeypatch.setattr(tm, "_fetch_profile", lambda t: dict(profile))
    day = rows[600]["date"]

    asof = tm.build_context_as_of("XYZ", day, series=series_from(rows),
                                  sec=tm.SecStatus("ok", facts), profile=profile)
    assert asof.coverage in (tm.COVERAGE_FULL, tm.COVERAGE_PARTIAL)
    personas, _ = tm.run_as_of(asof, regime_features={"vix": 15.0, "regime": "SIDEWAYS"})

    bars = [{k: r[k] for k in ("date", "open", "high", "low", "close", "volume")} for r in rows]
    bt = _tmp_bt(tmp_path, monkeypatch)
    with patch("augur.data.fetch_history", return_value=bars):
        res = bt.run_live_backtest("XYZ", days=60, asset_type="equity")
    replay = {r.agent_id: r for r in (res.pnl_records or []) + res.records if r.date == day}
    assert len(personas) == 18 and set(replay) == set(personas)
    for aid, p in personas.items():
        assert replay[aid].score == pytest.approx(p["score"], abs=1e-9), aid
        assert replay[aid].signal == p["signal"], aid
    assert res.pnl["classification"]["sector"] == "Technology"
    assert "not as of" in res.pnl["classification"]["basis"]
    tm.clear_caches()


# ---------------------------------------------------------------- V2: legacy revenue tag

def test_pre_asc606_sales_revenue_net_is_read(monkeypatch):
    facts = _facts_with({})
    gaap = facts["facts"]["us-gaap"]
    gaap["SalesRevenueNet"] = gaap.pop("Revenues")
    _use_facts(monkeypatch, facts)
    out = _ef.fetch_edgar_fundamentals("XYZ", "2024-06-03", price=50.0)
    assert out["revenue"] == pytest.approx(25.0)
    assert out["gross_margins"] == pytest.approx(13e9 / 25e9)
    assert out["revenue_growth"] == pytest.approx(25e9 / 20e9 - 1)


def test_newer_revenue_tag_wins_over_sales_revenue_net(monkeypatch):
    from tests.test_timemachine_core import _rec
    facts = _facts_with({})
    facts["facts"]["us-gaap"]["SalesRevenueNet"] = {"units": {"USD": [
        _rec(99e9, "2023-12-31", "2024-02-15", start="2023-01-01")]}}
    _use_facts(monkeypatch, facts)
    out = _ef.fetch_edgar_fundamentals("XYZ", "2024-06-03", price=50.0)
    assert out["revenue"] == pytest.approx(25.0)


# ---------------------------------------------------------------- V4 / V5 / V10: time machine

def test_index_outcomes_are_labelled_price_return():
    from augur import timemachine as tm
    bars = [{"date": f"2024-01-{d:02d}", "close": 100.0 + d} for d in range(2, 30)]
    oc = tm.outcomes(bars, 0, bars, "^GSPC", ticker="XYZ")
    assert oc["return_basis"] == tm.TOTAL_RETURN_BASIS
    assert oc["benchmark_basis"] == tm.PRICE_RETURN_BASIS
    assert oc["price_only"] == ["^GSPC"]
    oc = tm.outcomes(bars, 0, bars, "SPY", ticker="^GSPC")
    assert oc["return_basis"] == tm.PRICE_RETURN_BASIS and oc["price_only"] == ["^GSPC"]
    oc = tm.outcomes(bars, 0, bars, "SPY", ticker="MSFT")
    assert oc["price_only"] == [] and oc["benchmark_basis"] == tm.TOTAL_RETURN_BASIS


def test_time_machine_endpoints_accept_index_symbols_and_share_one_error_shape(monkeypatch):
    from fastapi.testclient import TestClient

    from augur import timemachine as tm
    from dashboard.app import app

    seen = []
    monkeypatch.setattr(tm, "timemachine", lambda t, d, c=None, **kw: seen.append(t) or {"schema": "x"})
    monkeypatch.setattr(tm, "timemachine_strip", lambda t, s, e=None, benchmark="": seen.append(t) or {"schema": "y"})
    client = TestClient(app)
    assert client.get("/api/timemachine/^GSPC", params={"date": "2023-06-02"}).status_code == 200
    assert client.get("/api/timemachine/^GSPC/strip", params={"from": "2023-03-01"}).status_code == 200
    assert seen == ["^GSPC", "^GSPC"]
    for url, params in (("/api/timemachine/BAD$", {"date": "2023-06-02"}),
                        ("/api/timemachine/XYZ", {"date": "x"}),
                        ("/api/timemachine/XYZ", {}),
                        ("/api/timemachine/XYZ", {"date": "2023-06-02", "benchmark": "B@D"}),
                        ("/api/timemachine/BAD$/strip", {"from": "2023-03-01"}),
                        ("/api/timemachine/XYZ/strip", {}),
                        ("/api/timemachine/XYZ/strip", {"from": "x"})):
        r = client.get(url, params={**params, "lang": "en"})
        assert r.status_code == 400, (url, params, r.text)
        body = r.json()
        assert set(body) == {"error", "detail"}, (url, body)
        assert body["error"] in ("invalid_ticker", "invalid_date")


def test_time_machine_fund_marks_the_etf_profile_field_missing():
    from augur import timemachine as tm
    from augur.personas.base import MarketContext
    assert "etf" in {f.name for f in __import__("dataclasses").fields(MarketContext)}
    assert "etf" in tm.ALWAYS_MISSING_FUND and "etf_profile" not in tm.ALWAYS_MISSING_FUND


# ---------------------------------------------------------------- item 6: fund-path wording

def _fund_ctx(asset, lang, **kw):
    from augur.personas.base import MarketContext
    base = dict(rsi=82, macd=1.0, macd_signal=0.0, macd_histogram=1.0, price=100.0, sma20=98.0,
                sma50=90.0, sma200=80.0, volatility_20d=0.6, price_vs_52w_high=-2.0,
                price_vs_52w_low=40.0, volume=1e6, avg_volume=1e6)
    base.update(kw)
    return MarketContext(ticker="X", asset_type=asset, lang=lang, **base)


@pytest.mark.parametrize("asset,zh_word,en_word", [("index", "指数读数", "Index reading"),
                                                   ("crypto", "加密资产读数", "Crypto reading")])
@pytest.mark.parametrize("aid", ["soros", "marks", "arps"])
def test_fund_path_wording_names_the_asset(aid, asset, zh_word, en_word):
    from augur.etf import reading_basis
    from augur.registry import AgentRegistry
    agent = AgentRegistry().get(aid)
    for kw in ({}, {"rsi": 25, "macd": -1.0, "macd_histogram": -1.0, "sma50": 110.0, "sma200": 120.0},
               {"rsi": 50, "volatility_20d": 0.1}):
        for lang, word in (("zh", zh_word), ("en", en_word)):
            r = agent.analyze(_fund_ctx(asset, lang, **kw))
            text = "\n".join([r.reasoning, *r.key_findings, *r.risks])
            assert word in r.reasoning
            assert "基金" not in text and "Fund" not in text and "ETF" not in text, text
            assert r.metadata["fund_basis"] == reading_basis(_fund_ctx(asset, lang))


def test_fund_path_wording_unchanged_for_etfs():
    from augur.registry import AgentRegistry
    r = AgentRegistry().get("soros").analyze(_fund_ctx("etf", "zh"))
    assert "## George Soros 基金读数 for X" in r.reasoning
    assert "依据：仅技术指标、市场状态与 ETF 画像" in r.reasoning
    r = AgentRegistry().get("marks").analyze(_fund_ctx("etf", "en"))
    assert "Fund Reading for X" in r.reasoning and "Fund reading score" in r.reasoning


def test_index_abstention_texts():
    from augur.consensus_display import not_applicable_text
    from augur.registry import AgentRegistry
    r = AgentRegistry().get("buffett").analyze(_fund_ctx("index", "zh"))
    assert r.metadata["not_applicable"] and "不适用于指数" in r.reasoning
    assert not_applicable_text(r) == "not applicable to indices"
    r = AgentRegistry().get("buffett").analyze(_fund_ctx("crypto", "en"))
    assert not_applicable_text(r) == "not applicable to crypto"
    r = AgentRegistry().get("soros").analyze(_fund_ctx("index", "zh", price=0.0))
    assert r.metadata["reason"] == "fund_data_missing" and r.reasoning.startswith("指数数据不足")


# ---------------------------------------------------------------- item 34: persona names

def test_persona_name_table_matches_dashboard_cards():
    from augur.persona_names import EN_NAMES, ZH_NAMES
    from augur.registry import AgentRegistry
    from dashboard.routes.personas import PERSONA_ENRICHMENT
    ids = {a.agent_id for a in AgentRegistry().get_all()}
    assert set(ZH_NAMES) == set(EN_NAMES) == set(PERSONA_ENRICHMENT) == ids
    for aid, e in PERSONA_ENRICHMENT.items():
        assert ZH_NAMES[aid] == e["cn_name"] and EN_NAMES[aid] == e["en_name"]


def test_report_and_mcp_name_masters_in_the_output_language():
    from augur.persona_names import name_of
    from augur.personas.base import AgentResponse, SignalType
    from augur.report import _format_agent_table
    r = {"buffett": AgentResponse(agent_id="buffett", agent_name="Warren Buffett",
                                  signal=SignalType.BULLISH, confidence=0.7, score=7.5,
                                  reasoning="## Warren Buffett 分析 x")}
    zh, en = _format_agent_table(r, "zh"), _format_agent_table(r, "en")
    assert zh.split("\n")[2].startswith("| 沃伦·巴菲特 |")
    assert "| Warren Buffett |" in en
    # Reasoning text and agent_name themselves are untouched.
    assert r["buffett"].agent_name == "Warren Buffett"
    assert name_of(r["buffett"], "en") == "Warren Buffett"
    assert name_of({"agent_id": "custom_x", "agent_name": "My Persona"}, "zh") == "My Persona"


def test_cjk_names_stay_aligned():
    from augur.cli_format import display_width, ljust_display
    assert display_width(ljust_display("沃伦·巴菲特", 20)) == 20
    assert ljust_display("Warren Buffett", 20) == f"{'Warren Buffett':20s}"


# ---------------------------------------------------------------- item 38: compare / chat

def test_compare_on_an_untagged_empty_context_runs_no_persona(monkeypatch):
    """ROADMAP 38: /api/persona/compare goes through analyze_selected, whose
    choke point (v14.5.2) withholds on a blank untagged context."""
    import augur.context_builder as cb
    from augur.personas.base import MarketContext
    from dashboard.routes import personas as routes

    monkeypatch.setattr(cb, "fetch_or_no_data", lambda ticker, lang=None: MarketContext(ticker="XYZ"))
    ran = []
    for agent in routes.get_registry().get_all():
        monkeypatch.setattr(agent, "analyze", lambda ctx, _a=agent: ran.append(_a.agent_id))
    out = routes.compare_personas("buffett", "soros", "XYZ", lang="en")
    assert ran == []
    assert out["signal"] == "withheld" and out["score"] is None
    assert out["withheld_code"] == "no_data"


def test_chat_engine_reads_no_market_data():
    import ast
    import pathlib
    import augur.chat as chat
    src = pathlib.Path(chat.__file__).read_text(encoding="utf-8")
    names = {n.id if isinstance(n, ast.Name) else n.attr for n in ast.walk(ast.parse(src))
             if isinstance(n, (ast.Name, ast.Attribute))}
    assert not names & {"MarketContext", "fetch_market_context", "fetch_or_no_data", "analyze"}


def test_time_machine_index_does_not_list_the_etf_profile_as_unseen():
    from augur import timemachine as tm
    from tests.test_timemachine_core import make_rows, series_from
    rows, _ = make_rows()
    idx = tm.build_context_as_of("^GSPC", "2023-06-01", series=series_from(rows, "INDEX"))
    etf = tm.build_context_as_of("SPY", "2023-06-01", series=series_from(rows, "ETF"))
    assert idx.asset_type == "index" and "etf" not in idx.field_availability
    assert etf.field_availability.get("etf") == tm.STATUS_MISSING
    personas, _ = tm.run_as_of(idx, regime_features={"vix": 15.0, "regime": "SIDEWAYS"})
    assert personas["soros"]["name"] == "乔治·索罗斯"


def test_equity_replay_says_when_the_sector_is_missing(tmp_path, monkeypatch):
    from augur import timemachine as tm
    from augur.cli_commands.backtest import format_pnl
    from tests.test_timemachine_core import make_facts, make_rows

    tm.clear_caches()
    rows, _ = make_rows(n=700)
    _use_facts(monkeypatch, make_facts())

    def fail(t):
        raise RuntimeError("profile down")

    monkeypatch.setattr(tm, "_fetch_profile", fail)
    bars = [{k: r[k] for k in ("date", "open", "high", "low", "close", "volume")} for r in rows]
    bt = _tmp_bt(tmp_path, monkeypatch)
    with patch("augur.data.fetch_history", return_value=bars):
        res = bt.run_live_backtest("XYZ", days=60, asset_type="equity")
    p = res.pnl
    assert p["classification"] is None
    assert any("sector/industry unavailable" in w for w in p["warnings"])
    assert "行业资料查询失败" in format_pnl(p, lang="zh")
    assert "profile lookup failed" in format_pnl(p, lang="en")
    tm.clear_caches()
