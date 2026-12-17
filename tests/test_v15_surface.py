# -*- coding: utf-8 -*-
"""v15 stream SU: surface correctness (routes, index symbols, shapes, labels)."""

import pytest
from fastapi.testclient import TestClient

from augur.personas.base import MarketContext


@pytest.fixture(scope="module")
def client():
    from dashboard.app import app
    return TestClient(app)


# ---------------------------------------------------------------- index symbols

class TestIndexSymbols:
    @pytest.mark.parametrize("raw,expected", [
        ("^GSPC", "^GSPC"), ("^hsi", "^HSI"), ("399001", "399001.SZ"),
        ("000001", "000001.SZ"), ("000001.ss", "000001.SS"),
    ])
    def test_normalize_accepts_indices(self, raw, expected):
        from augur.data import _normalize_ticker
        assert _normalize_ticker(raw) == expected

    @pytest.mark.parametrize("bad", ["^", "^^GSPC", "GS^PC", "^.GSPC", "^GSPC-"])
    def test_normalize_rejects_bad_carets(self, bad):
        from augur.data import _normalize_ticker
        with pytest.raises(ValueError):
            _normalize_ticker(bad)

    @pytest.mark.parametrize("ticker,quote_type,expected", [
        ("^GSPC", "", "index"),
        ("000001.SS", "", "index"),   # Shanghai Composite
        ("000300.SS", "", "index"),   # CSI 300
        ("399001.SZ", "", "index"),
        ("399006.SZ", "", "index"),
        ("000001.SZ", "", "equity"),  # Ping An Bank, a stock
        ("000001.SZ", "EQUITY", "equity"),
        ("600519.SS", "", "equity"),
        ("510300.SS", "", "etf"),
        ("SPY", "ETF", "etf"),
        ("FOO", "INDEX", "index"),
    ])
    def test_asset_type_for(self, ticker, quote_type, expected):
        from augur.datasources.fund_profile import asset_type_for
        assert asset_type_for(ticker, quote_type) == expected

    def test_stooq_style_context_gets_index_type(self):
        from augur.data import _apply_fund_fallback
        ctx = MarketContext(ticker="000001.SS", price=3600.0)
        _apply_fund_fallback(ctx)
        assert ctx.asset_type == "index"

    def test_index_takes_fund_path(self):
        from augur.registry import AgentRegistry, DecisionCoordinator
        from augur.consensus_display import persona_abstained
        ctx = MarketContext(ticker="^GSPC", price=6900.0, sma20=6800.0, sma50=6700.0,
                            rsi=55.0, macd=10.0, macd_signal=8.0, macd_histogram=2.0)
        ctx.asset_type = "index"
        ctx.data_source = "yfinance"
        coord = DecisionCoordinator(AgentRegistry())
        res = coord.analyze_with_all(ctx)
        voted = [a for a, r in res.items() if not persona_abstained(r)]
        assert "buffett" not in voted and "graham" not in voted
        assert "dalio" in voted
        cons = coord.get_consensus(res, ticker="^GSPC", context=ctx)
        # not withheld as "price only" or "no data"
        assert cons.metadata.get("withheld_code") != "no_data"

    def test_index_has_no_etf_card(self):
        from augur.etf import etf_overview_lines
        from dashboard.etf_overview import build_etf_overview
        ctx = MarketContext(ticker="^GSPC", price=6900.0)
        ctx.asset_type = "index"
        assert etf_overview_lines(ctx) == []
        assert build_etf_overview(ctx) is None

    def test_dashboard_route_accepts_caret(self, client, monkeypatch):
        import augur.data as data_mod
        import dashboard.routes.analysis as analysis_routes
        seen = {}

        def fake_fetch(t, *a, **k):
            seen["t"] = t
            ctx = MarketContext(ticker="^GSPC", price=6900.0, sma20=6800.0, sma50=6700.0, rsi=55.0)
            ctx.asset_type = "index"
            ctx.data_source = "yfinance"
            return ctx

        monkeypatch.setattr(data_mod, "fetch_market_context", fake_fetch)
        monkeypatch.setattr(analysis_routes, "_check_rate_limit", lambda t: True)
        resp = client.get("/api/analyze/%5EGSPC")
        assert resp.status_code == 200, resp.text
        assert seen["t"] == "^GSPC"
        assert resp.json()["market_data"]["asset_type"] == "index"


# ---------------------------------------------------------------- /api/report

class TestReportRoute:
    def test_single_get_handler(self):
        from dashboard.app import app

        def walk(routes):
            for r in routes:
                sub = getattr(getattr(r, "original_router", None), "routes", None)
                if sub is not None:
                    yield from walk(sub)
                else:
                    yield r

        handlers = [r for r in walk(app.routes)
                    if getattr(r, "path", "") == "/api/report/{ticker}" and "GET" in (getattr(r, "methods", None) or ())]
        assert len(handlers) == 1

    def test_openapi_documents_both_modes(self):
        from dashboard.app import app
        op = app.openapi()["paths"]["/api/report/{ticker}"]["get"]
        assert op["operationId"] == "get_research_report"
        names = {p["name"] for p in op["parameters"]}
        assert {"format", "lang", "auto_fetch", "pe"} <= names

    def test_format_markdown_is_research_report(self, client, monkeypatch):
        import augur.research_report as rr

        class _Rep:
            def to_markdown(self):
                return "# research"

            def to_json(self):
                return '{"ticker": "AAPL", "sections": []}'

        monkeypatch.setattr(rr.ResearchReportBuilder, "build", lambda self, t: _Rep())
        resp = client.get("/api/report/aapl?format=markdown")
        assert resp.status_code == 200
        assert resp.json() == {"ticker": "AAPL", "markdown": "# research"}
        resp = client.get("/api/report/AAPL?format=json")
        assert resp.json()["sections"] == []

    def test_bad_format_400(self, client):
        resp = client.get("/api/report/AAPL?format=pdf")
        assert resp.status_code == 400

    def test_no_format_keeps_dashboard_shape(self, client, monkeypatch):
        import dashboard.routes.analysis as analysis_routes
        monkeypatch.setattr(analysis_routes, "_check_rate_limit", lambda t: True)
        resp = client.get("/api/report/TEST?auto_fetch=false&price=100&pe=20&roe=0.2")
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "ok" and "report" in body and "consensus_withheld" in body


# ---------------------------------------------------------------- JSON errors

class TestApiErrorsAreJson:
    def test_api_404_without_accept_is_json(self, client):
        resp = client.get("/api/does-not-exist", headers={"accept": ""})
        assert resp.status_code == 404
        assert resp.headers["content-type"].startswith("application/json")
        assert resp.json()["code"] == "NOT_FOUND"

    def test_api_404_with_html_accept_is_still_json(self, client):
        resp = client.get("/api/does-not-exist", headers={"accept": "text/html"})
        assert resp.headers["content-type"].startswith("application/json")

    def test_page_404_without_accept_is_html(self, client):
        resp = client.get("/no-such-page", headers={"accept": ""})
        assert resp.status_code == 404
        assert "text/html" in resp.headers["content-type"]


# ---------------------------------------------------------------- treasury

def test_treasury_irx_is_13_week_bill(monkeypatch):
    import sys
    import types

    import dashboard.routes.market as market

    class _FI:
        last_price = 4.2

    class _T:
        def __init__(self, sym):
            self.fast_info = _FI()

    monkeypatch.setitem(sys.modules, "yfinance", types.SimpleNamespace(Ticker=_T))
    monkeypatch.setattr(market, "_HAS_AUGUR_DATA", True)
    rates = {r["symbol"]: r for r in market.api_treasury_rates()["rates"]}
    assert rates["^IRX"]["maturity"] == "13W"
    assert "2-Year" not in rates["^IRX"]["name"]


# ---------------------------------------------------------------- sentiment

def _mcp_text(tool, **args):
    import asyncio
    pytest.importorskip("mcp")
    from augur.mcp_server import create_server
    out = asyncio.run(create_server().call_tool(tool, args))
    if hasattr(out, "content"):
        out = out.content
    elif isinstance(out, tuple):
        out = out[0]
    return "\n".join(getattr(c, "text", str(c)) for c in out)


@pytest.fixture
def sentiment_offline(monkeypatch):
    import augur.sentiment as sentiment_mod
    monkeypatch.delenv("AUGUR_SENTIMENT_DEMO", raising=False)
    monkeypatch.setattr(sentiment_mod, "_fetch_stocktwits", lambda t: (None, 0))
    monkeypatch.setattr(sentiment_mod, "_fetch_reddit", lambda t: None)


class TestSentimentNoMockAsData:
    def test_cli_says_no_data(self, sentiment_offline):
        from click.testing import CliRunner
        from augur.cli import main
        res = CliRunner().invoke(main, ["sentiment", "AAPL"])
        assert res.exit_code == 0
        assert "No sentiment data" in res.output
        assert "Trending" not in res.output and "Volume" not in res.output

    def test_cli_demo_is_labelled(self, sentiment_offline):
        from click.testing import CliRunner
        from augur.cli import main
        res = CliRunner().invoke(main, ["sentiment", "AAPL", "--demo"])
        assert "DEMO" in res.output

    def test_mcp_says_no_data(self, sentiment_offline):
        text = _mcp_text("augur_sentiment", ticker="AAPL")
        assert text.startswith("No sentiment data for AAPL")

    def test_dashboard_api_null_score(self, sentiment_offline, client):
        body = client.get("/api/sentiment/AAPL").json()
        assert body["available"] is False and body["overall_score"] is None
        assert body["sources"] == {}

    def test_workflow_summary(self):
        from augur.workflow import format_workflow_summary
        base = {"ticker": "AAPL", "steps": ["sentiment"]}
        none = format_workflow_summary({**base, "results": {"sentiment": {
            "available": False, "data_source": "none", "score": None}}})
        assert "No sentiment data" in none and "Score" not in none
        live = format_workflow_summary({**base, "results": {"sentiment": {
            "available": True, "data_source": "partial", "score": -0.45}}})
        assert "Score: -0.45 (source: partial)" in live


# ---------------------------------------------------------------- workflow / MCP

class TestWorkflowSurface:
    def test_price_uses_trading_currency(self):
        from augur.workflow import format_workflow_summary
        base = {"ticker": "600519.SS", "steps": ["fetch"]}
        out = format_workflow_summary({**base, "results": {"fetch": {
            "price": 1515.26, "currency": "CNY", "pe": 23.2, "sector": "x"}}})
        assert "Price: 1515.26 CNY" in out and "$" not in out
        out = format_workflow_summary({**base, "results": {"fetch": {
            "price": 212.5, "currency": "USD", "pe": 30.0, "sector": "x"}}})
        assert "Price: $212.50" in out
        idx = format_workflow_summary({**base, "results": {"fetch": {
            "price": 21884.0, "currency": "HKD", "asset_type": "index"}}})
        assert "21884.00 HKD  Type: INDEX" in idx

    def test_mcp_workflow_canonical_header_single_provenance(self, monkeypatch):
        import augur.workflow as wf
        from augur.mcp_server import _run_workflow_tool
        summary = "═══ Augur Workflow: 600519.SS ═══\n── Provenance ──\n  Data source: live\n"
        monkeypatch.setattr(wf, "run_workflow", lambda *a, **k: {
            "ticker": "600519.SS", "steps": ["fetch"], "summary": summary,
            "provenance": {"data_source": "live"}})
        text = _run_workflow_tool("600519", steps="fetch")
        assert "for 600519.SS" in text
        assert text.count("── Provenance ──") == 1

    def test_unknown_step_printed_once(self):
        from click.testing import CliRunner
        from augur.cli import main
        res = CliRunner().invoke(main, ["workflow", "AAPL", "--steps", "fetch,bogus"])
        assert res.exit_code == 1
        assert res.output.count("fetch, analyze") == 1

    @pytest.mark.parametrize("tool,args", [
        ("augur_committee", {"ticker": "", "question": "q"}),
        ("augur_fetch", {"ticker": ""}),
    ])
    def test_mcp_empty_ticker_rejected(self, tool, args):
        assert _mcp_text(tool, **args).startswith("Error: Invalid ticker")


# ---------------------------------------------------------------- manual metrics

class TestManualMetrics:
    def test_provided_metrics_rule(self):
        from augur.context_builder import provided_metrics
        assert provided_metrics({"roe": 0.3, "pe": 0}) == {"roe": 0.3}
        assert provided_metrics({"current_ratio": 2}) == {"current_ratio": 2.0}
        assert provided_metrics({"pe": None, "sector": "x"}) == {}

    @pytest.mark.parametrize("metrics,needle", [
        ({"pe": -5}, "pe must not be negative"),
        ({"price": float("nan")}, "finite"),
        ({"market_cap": -1}, "market_cap"),
    ])
    def test_errors(self, metrics, needle):
        from augur.context_builder import manual_metrics_error
        assert needle in manual_metrics_error(metrics)

    def test_negative_roe_is_fine(self):
        from augur.context_builder import manual_metrics_error
        assert manual_metrics_error({"roe": -0.2, "revenue_growth": -0.1}) is None

    @pytest.fixture
    def api_client(self, monkeypatch):
        monkeypatch.delenv("AUGUR_API_TOKEN", raising=False)
        from augur.api import app
        return TestClient(app)

    def test_api_roe_alone_is_manual(self, api_client, monkeypatch):
        import augur.context_builder as cb

        def boom(*a, **k):
            raise AssertionError("must not fetch")

        monkeypatch.setattr(cb, "fetch_or_no_data", boom)
        body = api_client.get("/api/analyze/AAPL?roe=0.3&lang=en").json()
        assert body["data_source"] == "manual"
        assert body["lang"] == "en"

    def test_api_negative_pe_400(self, api_client):
        resp = api_client.get("/api/analyze/AAPL?pe=-5")
        assert resp.status_code == 400
        assert "pe must not be negative" in resp.json()["detail"]

    def test_api_version_is_package_version(self, api_client):
        from augur import __version__
        from augur.api import app
        assert app.version == __version__
        assert api_client.get("/health").json()["version"] == __version__

    def test_dashboard_negative_pe_400(self, client, monkeypatch):
        import dashboard.routes.analysis as analysis_routes
        monkeypatch.setattr(analysis_routes, "_check_rate_limit", lambda t: True)
        assert client.get("/api/analyze/AAPL?pe=-5").status_code == 400
        assert client.get("/api/report/AAPL?pe=-5").status_code == 400

    def test_dashboard_current_ratio_alone_is_manual(self, client, monkeypatch):
        import augur.data as data_mod
        import dashboard.routes.analysis as analysis_routes
        monkeypatch.setattr(analysis_routes, "_check_rate_limit", lambda t: True)
        monkeypatch.setattr(data_mod, "fetch_market_context",
                            lambda *a, **k: (_ for _ in ()).throw(AssertionError("fetched")))
        assert client.get("/api/analyze/AAPL?current_ratio=2").json()["data_source"] == "manual"


# ---------------------------------------------------------------- market-cap units

class TestMarketCapUnits:
    def _yf(self, fast_cap, info_cap):
        import types

        class _FI:
            last_price = 100.0
            previous_close = 99.0
            market_cap = fast_cap

        class _T:
            def __init__(self, sym):
                self.fast_info = _FI()
                self.info = {"marketCap": info_cap}

            def history(self, period="5d"):
                return None

        return types.SimpleNamespace(Ticker=_T)

    def test_hot_tickers_in_billions(self, monkeypatch):
        import augur.data as data_mod
        monkeypatch.setattr(data_mod, "_get_yfinance", lambda: self._yf(4.7e12, 0))
        data_mod.clear_cache()
        rows = data_mod.fetch_hot_tickers(force_refresh=True)
        aapl = next(r for r in rows if r["symbol"] == "AAPL")
        assert aapl["market_cap"] == pytest.approx(4700.0)
        data_mod.clear_cache()

    def test_hot_tickers_crypto_falls_back_to_info(self, monkeypatch):
        import augur.data as data_mod
        monkeypatch.setattr(data_mod, "_get_yfinance", lambda: self._yf(0.0, 1.7e12))
        data_mod.clear_cache()
        rows = data_mod.fetch_hot_tickers(force_refresh=True)
        btc = next(r for r in rows if r["symbol"] == "BTC-USD")
        assert btc["market_cap"] == pytest.approx(1700.0)
        data_mod.clear_cache()

    def test_crypto_overview_in_billions(self, monkeypatch):
        import sys
        import dashboard.routes.market as market
        monkeypatch.setitem(sys.modules, "yfinance", self._yf(0.0, 1.7e12))
        monkeypatch.setattr(market, "_HAS_AUGUR_DATA", True)
        coins = {c["symbol"]: c for c in market.api_crypto_overview()["coins"]}
        assert coins["BTC-USD"]["market_cap"] == pytest.approx(1700.0)


def test_model_settings_marked_unused(client):
    body = client.get("/api/models").json()
    assert body["used"] is False and "no language model" in body["note"]
    body = client.get("/api/config/persona/buffett").json()
    assert body["used"] is False
    ops = client.app.openapi()["paths"]
    assert ops["/api/models"]["get"].get("deprecated") is True


# ---------------------------------------------------------------- shapes

class TestJsonShapes:
    def test_analyze_json_envelope_success(self):
        import json
        from click.testing import CliRunner
        from augur.cli import main
        res = CliRunner().invoke(main, ["analyze", "AAPL", "--pe", "25", "--roe", "0.3", "--json"])
        assert res.exit_code == 0
        data = json.loads(res.output)
        assert set(data) >= {"ticker", "lang", "asset_type", "data_source", "consensus_withheld", "agents"}
        assert data["consensus_withheld"] is False and data["data_source"] == "manual"
        assert "buffett" in data["agents"]

    def test_analyze_json_envelope_no_data(self, monkeypatch):
        import json
        from click.testing import CliRunner
        import augur.cli_helpers as helpers
        from augur.cli import main
        from augur.consensus_display import no_data_context
        monkeypatch.setattr(helpers, "_auto_fetch_context",
                            lambda t, *a, **k: no_data_context("ZZZZ", "all providers failed"))
        res = CliRunner(mix_stderr=False).invoke(main, ["analyze", "ZZZZ", "--json"]) \
            if "mix_stderr" in CliRunner.__init__.__code__.co_varnames \
            else CliRunner().invoke(main, ["analyze", "ZZZZ", "--json"])
        assert res.exit_code == 3
        data = json.loads(res.stdout)
        assert data["consensus_withheld"] is True and data["agents"] == {}
        assert data["withheld_code"] == "no_data"

    def test_consensus_json_always_has_withheld_flag(self):
        import json
        from click.testing import CliRunner
        from augur.cli import main
        res = CliRunner().invoke(main, ["consensus", "AAPL", "--pe", "25", "--roe", "0.3", "--json"])
        assert res.exit_code == 0
        data = json.loads(res.stdout)
        assert data["consensus_withheld"] is False

    def test_batch_fetch_and_analyze(self, client, monkeypatch):
        import augur.data as data_mod

        def fake_batch(tickers, max_workers=5):
            good = MarketContext(ticker="AAPL", price=200.0, pe=30.0, roe=0.5, gross_margins=0.45,
                                 revenue_growth=0.08, sma20=195.0, sma50=190.0)
            good.data_source = "yfinance"
            bad = MarketContext(ticker="ZZZZ")
            bad.data_source = "none"
            return {"AAPL": good, "ZZZZ": bad}

        monkeypatch.setattr(data_mod, "fetch_market_context_batch", fake_batch)
        fetched = client.post("/api/batch/fetch", json={"tickers": ["AAPL", "ZZZZ"]}).json()
        assert "signal" not in fetched["results"]["AAPL"]
        analysed = client.post("/api/batch/analyze", json={"tickers": ["AAPL", "ZZZZ"]}).json()
        assert analysed["results"]["AAPL"]["signal"] in ("bullish", "neutral", "bearish")
        assert analysed["results"]["ZZZZ"]["consensus_withheld"] is True
        assert analysed["results"]["ZZZZ"]["score"] is None

    def test_dossier_ok_has_top_level_ticker(self, client, monkeypatch):
        import augur.cli_commands.dossier_cmd as dossier_cmd
        monkeypatch.setattr(dossier_cmd, "run_earnings_dossier",
                            lambda t: "── Prior Guidance ──\n  something\n")
        body = client.get("/api/earnings/dossier/aapl").json()
        assert body["status"] == "ok" and body["ticker"] == "AAPL"


class TestLatestAnalysisRun:
    def _save(self, ticker, with_personas):
        from augur.run_tracker import RunTracker, StepStatus
        tr = RunTracker(ticker)
        tr.start_run(input_snapshot_hash="x")
        sid = tr.start_step("analyze" if with_personas else "filing_delta")
        tr.finish_step(sid, StepStatus.SUCCESS,
                       result={"buffett": {"signal": "neutral", "score": 5.0}} if with_personas
                       else {"delta": 1})
        tr.finish_run()
        return tr.run_id

    def test_skill_run_is_not_latest(self, tmp_path, monkeypatch):
        monkeypatch.setenv("AUGUR_DATA_DIR", str(tmp_path))
        from augur.run_tracker import latest_analysis_run_id, list_analysis_run_ids, list_run_ids
        analysed = self._save("QQQQ", True)
        skill = self._save("QQQQ", False)
        assert list_run_ids("QQQQ")[0] == skill
        assert latest_analysis_run_id("QQQQ") == analysed
        assert list_analysis_run_ids("QQQQ") == [analysed]

    def test_export_default_uses_analysis_run(self, tmp_path, monkeypatch):
        monkeypatch.setenv("AUGUR_DATA_DIR", str(tmp_path))
        from click.testing import CliRunner
        import augur.export as export_mod
        from augur.cli import main
        analysed = self._save("QQQQ", True)
        self._save("QQQQ", False)
        seen = {}

        def fake_export(self, run_id, output_path, fmt, template):
            seen["run_id"] = run_id
            return output_path

        monkeypatch.setattr(export_mod.ReportExporter, "export_from_run_id", fake_export)
        res = CliRunner().invoke(main, ["export", "QQQQ", "-o", str(tmp_path / "o.md")])
        assert res.exit_code == 0, res.output
        assert seen["run_id"] == analysed


# ---------------------------------------------------------------- CLI chat / batch

class TestChatCli:
    @pytest.fixture(autouse=True)
    def _no_llm(self, monkeypatch):
        import augur.chat as chat_mod
        monkeypatch.setattr(chat_mod.ChatEngine, "_llm_reply", lambda self, *a, **k: None)

    def test_unknown_persona_rejected(self):
        from click.testing import CliRunner
        from augur.cli import main
        res = CliRunner().invoke(main, ["--lang", "en", "chat", "AAPL", "-p", "nobody"])
        assert res.exit_code == 1
        assert "no persona named 'nobody'" in res.output

    def test_default_persona_is_deterministic_and_template_labelled(self):
        from click.testing import CliRunner
        from augur.cli import main
        outs = {CliRunner().invoke(main, ["--lang", "en", "chat", "AAPL"]).output for _ in range(3)}
        assert len(outs) == 1
        out = outs.pop()
        assert "Warren Buffett on AAPL" in out
        assert "[Template reply" in out and "not an analysis of AAPL" in out

    def test_zh_frame_is_chinese(self):
        from click.testing import CliRunner
        from augur.cli import main
        out = CliRunner().invoke(main, ["--lang", "zh", "chat", "AAPL"]).output
        assert "谈 AAPL" in out and "模板回复" in out
        assert "Regarding your specific question" not in out


class TestBatchCli:
    def test_counts_only_tickers_with_data(self, monkeypatch):
        from click.testing import CliRunner
        import augur.data as data_mod
        from augur.cli import main

        def fake_batch(tickers, max_workers=5):
            spy = MarketContext(ticker="SPY", price=600.0, sma20=590.0, sma50=580.0, rsi=55.0)
            spy.asset_type = "etf"
            spy.data_source = "yfinance"
            bad = MarketContext(ticker="ZZZZ")
            bad.data_source = "none"
            return {"SPY": spy, "ZZZZ": bad}

        monkeypatch.setattr(data_mod, "fetch_market_context_batch", fake_batch)
        res = CliRunner().invoke(main, ["batch", "SPY", "ZZZZ"])
        assert res.exit_code == 0, res.output
        assert "1/2 tickers with market data" in res.output
        spy_line = next(ln for ln in res.output.splitlines() if ln.startswith("SPY"))
        assert "0.0" not in spy_line.split()[2] and "etf" in spy_line
        assert "WITHHELD (no data)" in res.output


# ---------------------------------------------------------------- insider coverage

class TestInsiderCoverage:
    @pytest.fixture
    def fake_client(self, monkeypatch):
        import augur.consensus.edgar_insider as ei

        class _C:
            def _load_ticker_map(self):
                return {"AAPL": 320193, "SPY": 884394}

            def get_submissions(self, cik):
                return {320193: {"name": "Apple Inc.", "entityType": "operating"},
                        884394: {"name": "SPDR S&P 500 ETF TRUST", "entityType": "other"}}[cik]

        monkeypatch.setattr(ei, "_get_client", lambda: _C())

    @pytest.mark.parametrize("ticker,status", [
        ("AAPL", "covered"), ("SPY", "not_covered"), ("600519.SS", "not_covered"),
    ])
    def test_coverage(self, fake_client, ticker, status):
        from augur.ownership import edgar_insider_coverage
        assert edgar_insider_coverage(ticker)[0] == status

    def test_unavailable_when_map_empty(self, monkeypatch):
        import augur.consensus.edgar_insider as ei
        from augur.ownership import edgar_insider_coverage
        monkeypatch.setattr(ei, "_get_client", lambda: type("C", (), {"_load_ticker_map": lambda self: {}})())
        assert edgar_insider_coverage("AAPL")[0] == "unavailable"

    def test_cli_not_covered_exits_3(self, fake_client):
        from click.testing import CliRunner
        from augur.cli import main
        res = CliRunner().invoke(main, ["insider", "SPY"])
        assert res.exit_code == 3
        assert "not covered by SEC EDGAR" in res.output
        assert "no insiders traded" not in res.output

    def test_form4_owner_name_parsed(self):
        from augur.consensus.edgar_insider import _parse_form4_transactions
        xml = """<ownershipDocument><reportingOwner><reportingOwnerId>
          <rptOwnerCik>0001214156</rptOwnerCik><rptOwnerName>COOK  TIMOTHY D</rptOwnerName>
          </reportingOwnerId></reportingOwner><nonDerivativeTable><nonDerivativeTransaction>
          <transactionDate><value>2026-10-02</value></transactionDate>
          <transactionCoding><transactionCode>S</transactionCode></transactionCoding>
          <transactionAmounts><transactionShares><value>100</value></transactionShares>
          <transactionPricePerShare><value>330</value></transactionPricePerShare></transactionAmounts>
          </nonDerivativeTransaction></nonDerivativeTable></ownershipDocument>"""
        (row,) = _parse_form4_transactions(xml, "2026-10-03")
        assert row["reporting_owner_name"] == "COOK TIMOTHY D"


def test_ic_report_header_fits_80_columns(monkeypatch):
    from click.testing import CliRunner
    import augur.backtest as bt
    from augur.cli import main

    class _IC:
        agent_id, ic_5d, ic_20d, ic_60d, hit_rate, total_predictions = (
            "duan_yongping", 0.1234, -0.0567, 0.2, 0.55, 1234)

    monkeypatch.setattr(bt.Backtester, "get_leaderboard", lambda self: [_IC()])
    out = CliRunner().invoke(main, ["eval", "ic"]).output
    assert out and max(len(line) for line in out.splitlines()) <= 80


def test_ic_report_no_records_exits_3(monkeypatch):
    from click.testing import CliRunner
    import augur.backtest as bt
    from augur.cli import main
    monkeypatch.setattr(bt.Backtester, "get_leaderboard", lambda self: [])
    assert CliRunner().invoke(main, ["eval", "ic"]).exit_code == 3


# ---------------------------------------------------------------- cosmetics

def test_plural():
    from augur.cli_format import plural
    assert plural(1, "agent") == "1 agent"
    assert plural(2, "event") == "2 events"
    assert plural(0, "day") == "0 days"


def test_truncate_display_counts_cjk_as_two():
    from augur.cli_format import display_width, truncate_display
    out = truncate_display("但斌（东方港湾）AI — 品牌护城河·时代Beta，中国消费龙头", 20)
    assert display_width(out) <= 20 and out.endswith("…")
    assert truncate_display("short", 20) == "short"


# doctor is not included: its toolchain-warning branch depends on the machine.
@pytest.mark.parametrize("args", [["skill", "profiles"], ["skill", "list"]])
def test_listing_commands_fit_80_columns(args):
    from click.testing import CliRunner
    from augur.cli import main
    from augur.cli_format import display_width
    out = CliRunner().invoke(main, args).output
    assert out
    assert max(display_width(line) for line in out.splitlines()) <= 80


def test_stooq_retired_from_chain():
    from augur.datasources import available_sources, default_providers
    assert "stooq" not in available_sources()
    assert all(p.name != "stooq" for p in default_providers())


def test_earnings_prep_no_dangling_comma():
    from augur.skills.handlers import build_earnings_dossier
    out = build_earnings_dossier(
        {"ticker": "AAPL", "as_of": "2026-12-01", "event_id": "e1"},
        {"collect": {"event": {"event_date": "2027-01-29", "confidence": "estimated",
                             "fiscal_period": ""}}})
    text = str(out)
    assert "(estimated)" in text and "(estimated, )" not in text


# ---------------------------------------------------------------- filing-delta labels

class TestFilingDeltaLabels:
    def test_annual_filing_gets_fiscal_year_label(self):
        from augur.filing_delta import FilingDeltaBuilder
        new = {"filing_date": "2026-11-03", "filing_type": "10-K", "fiscal_year_end": "2026-09-27",
               "metrics": {"total_equity": 112_093_000_000, "roe": 1.18, "eps_diluted": 8.98}}
        prev = {"filing_date": "2025-10-31", "filing_type": "10-K", "fiscal_year_end": "2025-09-27",
                "metrics": {"total_equity": 73_733_000_000, "roe": 1.52, "eps_diluted": 7.46}}
        report = FilingDeltaBuilder("AAPL", "n", "p").build(new, prev)
        assert (report.ledger.from_quarter, report.ledger.to_quarter) == ("FY2025", "FY2026")
        assert all(e.entry_id.startswith("AAPL_FY2026_") for e in report.ledger.entries)
        md = report.to_markdown()
        assert "Q4_2026" not in md
        assert "73.73B" in md and "112.09B" in md
        assert "152.0%" in md and "118.0%" in md
        assert "8.98" in md
        assert "73,733,000,000.00" not in md

    def test_annual_label_from_filing_date_when_no_fye(self):
        from augur.change_ledger import ChangeLedgerBuilder
        assert ChangeLedgerBuilder._extract_quarter({"filing_type": "10-K", "filing_date": "2026-02-20"}) == "FY2025"
        assert ChangeLedgerBuilder._extract_quarter({"filing_type": "10-Q", "filing_date": "2025-08-01"}) == "Q3_2025"

    @pytest.mark.parametrize("metric,value,out", [
        ("gross_margin", 0.4712, "47.1%"), ("revenue", 416_161_000_000, "416.16B"),
        ("shares_outstanding", 14_532_259_000, "14.53B"), ("debt_to_equity", 0.79, "0.79"),
        ("revenue", 94_930.0, "94,930.00"), ("capex", -12_716_000_000, "-12.72B"),
    ])
    def test_format_metric_value(self, metric, value, out):
        from augur.change_ledger import format_metric_value
        assert format_metric_value(metric, value) == out
