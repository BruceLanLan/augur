# -*- coding: utf-8 -*-
"""v15.1 time machine for A-shares and Hong Kong: the technical half panel.

An A-share / HK company has no free point-in-time filings source, so a
replay reads only the bars known on D: the technical voters (arps, dalio,
marks, soros; same set as the crypto / index path) vote, and the company
masters abstain with reason ``no_pit_filings`` (an abstention, never a
neutral reading). The US VIX/SPY regime is not used for these listings.
Hermetic: synthetic bars, no network.
"""

import json
import re

import pytest
from click.testing import CliRunner

from augur import timemachine as tm
from augur.etf import FUND_APPLICABLE_PERSONAS, TECHNICAL_HALF_PANEL
from tests.test_timemachine_core import (  # noqa: F401  (_clean is an autouse fixture)
    _clean, _patch_downloads, make_rows, series_from,
)

DATE = "2023-06-01"
CJK = re.compile(r"[\u4e00-\u9fff]")


@pytest.fixture
def cn_hk(monkeypatch):
    """Every network call fails loudly except the price download."""
    from unittest.mock import MagicMock
    stock, _ = make_rows(base=1500.0)
    hk, _ = make_rows(base=300.0)
    etf_cn, _ = make_rows(base=4.0)
    etf_hk, _ = make_rows(base=20.0)
    _patch_downloads(
        monkeypatch,
        {"600519.SS": stock, "000001.SZ": stock, "0700.HK": hk, "510300.SS": etf_cn,
         "2800.HK": etf_hk, "000001.SS": etf_cn},
        {"600519.SS": {"instrumentType": "EQUITY", "currency": "CNY"},
         "000001.SZ": {"instrumentType": "EQUITY", "currency": "CNY"},
         "0700.HK": {"instrumentType": "EQUITY", "currency": "HKD"},
         # Yahoo labels 510300.SS EQUITY; the A-share ETF code rule says etf.
         "510300.SS": {"instrumentType": "EQUITY", "currency": "CNY"},
         "2800.HK": {"instrumentType": "ETF", "currency": "HKD"},
         "000001.SS": {"instrumentType": "INDEX", "currency": "CNY"}})
    monkeypatch.setattr(tm, "_sec_status", MagicMock(side_effect=AssertionError("SEC called")))
    monkeypatch.setattr(tm, "_fetch_profile", MagicMock(side_effect=AssertionError("profile")))
    monkeypatch.setattr(tm, "_macro", MagicMock(side_effect=AssertionError("regime")))
    monkeypatch.setattr(tm, "_download_macro_range",
                        MagicMock(side_effect=AssertionError("regime range")))
    monkeypatch.setattr("augur.consensus.weighting.fetch_macro_features",
                        MagicMock(side_effect=AssertionError("engine regime")))


def _cli(args):
    from augur.cli import main
    return CliRunner().invoke(main, args)


# ---------------------------------------------------------------------------
# who votes
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("ticker", ["600519.SS", "0700.HK", "000001.SZ"])
def test_company_masters_abstain_technical_voters_vote(cn_hk, ticker):
    r = tm.timemachine(ticker, DATE, lang="en")
    assert r["coverage"] == tm.COVERAGE_TECH_HALF == "technical_half_panel"
    assert r["coverage_label"] == "Technical half panel (no point-in-time filings)"
    personas = r["personas"]
    assert len(personas) == 18
    voters = sorted(a for a, p in personas.items() if p["applicable"])
    assert voters == sorted(FUND_APPLICABLE_PERSONAS) == ["arps", "dalio", "marks", "soros"]
    for aid, p in personas.items():
        if aid in FUND_APPLICABLE_PERSONAS:
            assert p["signal"] in ("bullish", "neutral", "bearish")
            assert p["score"] is not None and p["abstain_reason"] is None
        else:
            # An abstention, never a neutral reading.
            assert p["signal"] == "abstain"
            assert p["score"] is None and p["confidence"] is None
            assert p["abstain_reason"] == "no_pit_filings"
            assert p["abstain_text"] == "abstains: no point-in-time filings"
    cons = r["consensus"]
    assert cons is not None and not cons["withheld"]
    assert cons["regime"] is None and cons["regime_not_applied"] is True
    assert r["sec_filing"] is None and r["sector"] is None
    fa = r["field_availability"]
    assert all(fa[k] == tm.STATUS_MISSING for k in tm.SEC_FIELDS)
    assert fa["sector"] == tm.STATUS_MISSING
    assert all(fa[k] == tm.STATUS_AVAILABLE for k in ("price", "rsi", "macd", "sma50"))


def test_zh_wording(cn_hk):
    r = tm.timemachine("600519.SS", DATE, lang="zh")
    assert r["coverage_label"] == "技术面半面板（无时点财报）"
    p = r["personas"]["buffett"]
    assert p["abstain_text"] == "弃权：没有时点财报"
    text = tm.render_text(r, "zh")
    assert "技术面半面板（无时点财报）" in text
    assert "弃权：没有时点财报" in text
    assert "美股 VIX/SPY" in text
    # The single-example footnote stays.
    assert "单个例子不说明规则有效" in text


def test_persona_reasoning_is_not_worded_as_fund(cn_hk):
    asof = tm.build_context_as_of("600519.SS", DATE, series=tm.load_series("600519.SS", "2021-01-01"))
    assert asof.ctx.reading_scope == TECHNICAL_HALF_PANEL
    assert asof.ctx.asset_type == "equity"
    from augur.registry import get_registry
    for agent in get_registry().get_all():
        resp = agent.analyze(asof.ctx)
        meta = resp.metadata or {}
        if agent.agent_id in FUND_APPLICABLE_PERSONAS:
            assert not meta.get("not_applicable"), agent.agent_id
        else:
            assert meta.get("not_applicable") and meta.get("reason") == "no_pit_filings"
        assert "基金" not in resp.reasoning and "ETF" not in resp.reasoning, agent.agent_id


def test_etfs_and_index_keep_their_path(cn_hk):
    for ticker, label in (("510300.SS", "Fund: technical rules"), ("2800.HK", "Fund: technical rules"),
                          ("000001.SS", "Index: technical rules")):
        r = tm.timemachine(ticker, DATE, lang="en")
        assert r["coverage"] == tm.COVERAGE_FUND, ticker
        assert r["coverage_label"].startswith(label), ticker
        assert sorted(a for a, p in r["personas"].items() if p["applicable"]) == sorted(FUND_APPLICABLE_PERSONAS)
        abstainers = [p for p in r["personas"].values() if not p["applicable"]]
        assert all(p["signal"] == "abstain" and p["abstain_reason"] != "no_pit_filings"
                   for p in abstainers)
        assert r["consensus"]["regime_not_applied"] is True


def test_benchmarks(cn_hk):
    assert tm.timemachine("600519.SS", DATE)["outcomes"]["benchmark"] == "510300.SS"
    assert tm.timemachine("000001.SZ", DATE)["outcomes"]["benchmark"] == "510300.SS"
    oc = tm.timemachine("0700.HK", DATE)["outcomes"]
    assert oc["benchmark"] == "2800.HK"
    assert oc["return_basis"] == tm.TOTAL_RETURN_BASIS
    assert oc["benchmark_basis"] == tm.TOTAL_RETURN_BASIS
    assert oc["price_only"] == []


# ---------------------------------------------------------------------------
# no look-ahead
# ---------------------------------------------------------------------------

def _reading(asof):
    personas, cons = tm.run_as_of(asof, regime_features=dict(tm.REGIME_NOT_APPLIED))
    return ({a: (p["signal"], p["score"]) for a, p in personas.items()},
            (cons.signal.value, cons.score, cons.confidence))


def test_bars_after_d_do_not_change_the_reading():
    rows, _ = make_rows(base=1500.0)
    base = tm.build_context_as_of("600519.SS", DATE, series=series_from(rows, currency="CNY"))
    cut = [r for r in rows if r["date"] <= DATE]
    scrambled = [dict(r) for r in rows]
    for r in scrambled:
        if r["date"] > DATE:
            for k in ("open", "high", "low", "close", "adj_close"):
                r[k] = r[k] * 3.7
            r["volume"] *= 9
    a = _reading(base)
    b = _reading(tm.build_context_as_of("600519.SS", DATE, series=series_from(cut, currency="CNY")))
    c = _reading(tm.build_context_as_of("600519.SS", DATE, series=series_from(scrambled, currency="CNY")))
    assert a[0] == b[0] == c[0]
    assert a[1][0] == b[1][0] == c[1][0]
    assert a[1][1] == pytest.approx(b[1][1]) and a[1][1] == pytest.approx(c[1][1])


def test_regime_never_moves_the_score():
    rows, _ = make_rows(base=1500.0)
    asof = tm.build_context_as_of("600519.SS", DATE, series=series_from(rows, currency="CNY"))
    scores = set()
    for feats in (dict(tm.REGIME_NOT_APPLIED), {"regime": "BULL", "vix": 12.0},
                  {"regime": "BEAR", "vix": 45.0}, {"regime": "SIDEWAYS", "vix": 20.0}):
        _, cons = tm.run_as_of(asof, regime_features=feats)
        scores.add((cons.signal.value, cons.score, cons.confidence))  # bit-identical
    assert len(scores) == 1


def test_company_fields_do_not_reach_the_voters():
    rows, _ = make_rows(base=1500.0)
    asof = tm.build_context_as_of("600519.SS", DATE, series=series_from(rows, currency="CNY"))
    before = _reading(asof)
    for k, v in (("pe", 80.0), ("pb", 12.0), ("roe", 0.4), ("gross_margins", 0.9),
                 ("revenue_growth", 0.5), ("debt_ratio", 0.9), ("market_cap", 2000.0),
                 ("fcf", 50.0), ("institutional_ownership", 0.8)):
        setattr(asof.ctx, k, v)
    after = _reading(asof)
    assert before[0] == after[0]
    assert before[1][1] == pytest.approx(after[1][1])


def test_short_history_is_withheld_with_stock_wording(cn_hk, monkeypatch):
    rows, _ = make_rows(start="2023-03-01", n=60, base=50.0)
    _patch_downloads(monkeypatch, {"688999.SS": rows, "510300.SS": rows},
                     {"688999.SS": {"instrumentType": "EQUITY", "currency": "CNY"}})
    r = tm.timemachine("688999.SS", "2023-05-25", lang="en")
    assert r["coverage"] == tm.COVERAGE_TECH_HALF
    # 60 bars: no SMA200, so arps / marks / soros abstain for missing
    # technicals; one voter is too few for a consensus.
    cons = r["consensus"]
    assert cons["withheld"] is True and cons["signal"] is None and cons["score"] is None
    assert "abstained for lack of point-in-time filings" in cons["withheld_reason"]
    assert "fund" not in cons["withheld_reason"]
    reasons = {a: p["abstain_reason"] for a, p in r["personas"].items()}
    assert {a for a, why in reasons.items() if why == "fund_data_missing"} == {"arps", "marks", "soros"}
    assert r["personas"]["arps"]["abstain_text"] == "abstains: not enough technical data"
    assert sum(why == "no_pit_filings" for why in reasons.values()) == 14


def test_live_context_is_never_a_half_panel():
    """Only the time machine sets ``reading_scope``: a live A-share context
    runs every master's own rules."""
    from augur.personas.base import MarketContext
    from augur.registry import get_registry
    ctx = MarketContext(ticker="600519.SS", price=1500.0, pe=25.0, roe=0.3, market_cap=1900.0,
                        sma50=1450.0, sma200=1400.0, rsi=55.0)
    assert not getattr(ctx, "reading_scope", "")
    for agent in get_registry().get_all():
        meta = agent.analyze(ctx).metadata or {}
        assert not meta.get("not_applicable"), agent.agent_id


# ---------------------------------------------------------------------------
# the four surfaces agree
# ---------------------------------------------------------------------------

def _numbers(d):
    return ({a: (p["signal"], p["score"]) for a, p in d["personas"].items()},
            (d["consensus"]["signal"], d["consensus"]["score"], d["consensus"]["confidence"]),
            d["coverage"], d["coverage_label"], d["price_traded"],
            {h: v.get("return") for h, v in d["outcomes"]["horizons"].items()})


def test_cli_mcp_rest_strip_agree(cn_hk, tmp_path, monkeypatch):
    monkeypatch.setenv("AUGUR_DATA_DIR", str(tmp_path))
    direct = tm.timemachine("600519.SS", DATE, "2024-06-03", lang="en")

    res = _cli(["timemachine", "600519.SS", "--date", DATE, "--compare", "2024-06-03",
                "--json", "--lang", "en"])
    assert res.exit_code == 0, res.output
    cli = json.loads(res.output)

    from augur.mcp_server import _timemachine_tool
    mcp = json.loads(_timemachine_tool("600519.SS", DATE, compare="2024-06-03", lang="en",
                                       structured=True))

    from fastapi.testclient import TestClient
    from dashboard.app import app
    client = TestClient(app)
    rest = client.get("/api/timemachine/600519.SS",
                      params={"date": DATE, "compare": "2024-06-03", "lang": "en"})
    assert rest.status_code == 200, rest.text
    rest = rest.json()

    ref = _numbers(direct)
    for d in (cli, mcp, rest):
        got = _numbers(d)
        assert got[0].keys() == ref[0].keys()
        for aid, (sig, score) in ref[0].items():
            assert got[0][aid][0] == sig
            assert got[0][aid][1] == (None if score is None else pytest.approx(score))
        assert got[1][0] == ref[1][0]
        assert got[1][1] == pytest.approx(ref[1][1]) and got[1][2] == pytest.approx(ref[1][2])
        assert got[2:5] == ref[2:5]
        assert got[5] == pytest.approx(ref[5])

    # The strip (page + REST /strip + CLI --strip) replays the same day.
    strip = client.get("/api/timemachine/600519.SS/strip",
                       params={"from": direct["as_of"], "to": "2023-07-31"}).json()
    point = next(p for p in strip["points"] if p["date"] == direct["as_of"])
    assert point["coverage"] == tm.COVERAGE_TECH_HALF
    assert point["consensus_signal"] == direct["consensus"]["signal"]
    assert point["consensus_score"] == pytest.approx(direct["consensus"]["score"])
    assert strip["regime_not_applied"] is True and strip["regime_unavailable"] is False
    res = _cli(["timemachine", "600519.SS", "--date", DATE, "--compare", "2023-07-31",
                "--strip", "--lang", "en"])
    assert res.exit_code == 0, res.output
    assert "the US VIX/SPY market regime is not used" in res.output

    # Text surfaces (CLI default, MCP text) say the same thing.
    text = _cli(["timemachine", "600519.SS", "--date", DATE, "--lang", "en"]).output
    mcp_text = _timemachine_tool("600519.SS", DATE, lang="en")
    for out in (text, mcp_text):
        assert "Technical half panel (no point-in-time filings)" in out
        assert "Masters (4 applicable)" in out
        assert out.count("abstains: no point-in-time filings") == 14
        assert "Market regime that day: not used" in out
        assert not CJK.search(out)


def test_page_knows_the_coverage_and_the_abstention():
    from pathlib import Path
    root = Path(tm.__file__).resolve().parents[1] / "dashboard"
    page = (root / "templates" / "timemachine.html").read_text(encoding="utf-8")
    assert "'technical_half_panel'" in page
    assert "no_pit_filings" in page and "tm-abstain-no-pit" in page
    assert "regime_not_applied" in page
    i18n = (root / "static" / "js" / "i18n.js").read_text(encoding="utf-8")
    for key in ("tm-abstain-no-pit", "tm-abstain-data-missing", "tm-regime-not-applied",
                "tm-strip-regime-not-applied"):
        assert i18n.count(f'"{key}"') >= 2, key  # zh + en


def test_catalog_entries():
    from augur.i18n import has
    for lang in ("zh", "en"):
        for key in ("timemachine.coverage_technical_half_panel", "timemachine.abstain_no_pit",
                    "timemachine.regime_not_applied", "timemachine.strip_regime_not_applied",
                    "timemachine.weights_note_technical", "common.no_pit_filings_not_applicable",
                    "consensus.equity_technical_reasoning",
                    "consensus.withheld_reason_equity_technical"):
            assert has(key, lang), (key, lang)


def test_hk_index_symbols_skip_the_us_regime():
    assert not tm.regime_applies("^HSI") and not tm.regime_applies("^hsce")
    assert not tm.regime_applies("000001.SS") and not tm.regime_applies("2800.HK")
    assert tm.regime_applies("^GSPC") and tm.regime_applies("AAPL") and tm.regime_applies("BTC-USD")
