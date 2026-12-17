# -*- coding: utf-8 -*-
"""v15 stream FY: fixes from the independent re-verification.

Hermetic: hand-built contexts, no network, no LLM key.
"""

import json
from unittest.mock import patch

import pytest
from click.testing import CliRunner

from augur.cli import main
from augur.personas.base import AgentResponse, MarketContext, SignalType


def _resp(aid, signal=SignalType.NEUTRAL, score=5.0, abstained=False):
    meta = {"not_applicable": True, "reason": "fund"} if abstained else {}
    return AgentResponse(agent_id=aid, agent_name=aid.title(), signal=signal,
                         confidence=0.6, score=score, reasoning="r", metadata=meta)


# ----------------------------------------------------------- 1. bots abstain

def _fund_results():
    out = {"dalio": _resp("dalio", SignalType.BULLISH, 6.8),
           "marks": _resp("marks", SignalType.NEUTRAL, 5.5)}
    for aid in ("buffett", "graham", "munger", "lynch"):
        out[aid] = _resp(aid, abstained=True)
    return out


class TestBotsAbstain:
    def test_persona_signal_label(self):
        from augur.bots.utils import persona_signal_label, signal_labels

        labels = signal_labels("en")
        assert persona_signal_label(_resp("buffett", abstained=True), labels, "en") == "Abstain (n/a)"
        assert persona_signal_label(_resp("dalio", SignalType.BULLISH, 7), labels, "en") == "Bullish"

    def test_split_and_line(self):
        from augur.bots.utils import abstained_line, split_bot_results

        voting, abstained = split_bot_results(_fund_results())
        assert [a for a, _r in voting] == ["dalio", "marks"]
        assert len(abstained) == 4
        line = abstained_line(abstained, "en")
        assert line.startswith("4 abstained (not applicable, not counted)")
        assert abstained_line([], "en") == ""

    def test_consensus_messages_have_no_neutral_abstainer_rows(self):
        from augur.bots import lark_bot, slack_bot, telegram_bot, wechat_bot
        from augur.consensus.engine import ConsensusEngine

        results = _fund_results()
        consensus = ConsensusEngine().compute(results)
        texts = {
            "telegram": telegram_bot.format_consensus_message("SPY", consensus, results, lang="en"),
            "wechat": wechat_bot.format_wechat_message("SPY", consensus, results, lang="en"),
            "slack": slack_bot.format_consensus_text("SPY", consensus, results, lang="en"),
            "lark": json.dumps(lark_bot.format_lark_card("SPY", consensus, results, lang="en")),
        }
        for name, text in texts.items():
            assert "4 abstained" in text, name
            # Only marks gives a genuine neutral reading; abstainers add no row.
            assert text.count("Buffett") == 1, name
            assert "N/A" not in text, name

    def test_single_persona_abstain_label(self):
        from augur.bots import telegram_bot

        text = telegram_bot.format_single_agent_message("SPY", _resp("buffett", abstained=True),
                                                        lang="en")
        assert "ABSTAIN" in text.upper()
        assert "NEUTRAL" not in text.upper()


def test_workflow_analyze_marks_abstainers():
    from tests.test_etf_output import (  # noqa: F401
        fake_learning, fetch_returns, spy_ctx_no_technicals)

    # Fixtures used as plain context managers here.
    contexts = {"SPY": spy_ctx_no_technicals}
    with patch("augur.data.fetch_market_context",
               side_effect=lambda t, *a, **k: contexts[t.upper()]()), \
         patch("augur.optional_deps.is_available", return_value=True), \
         patch("augur.registry._get_learning_engine", return_value=None), \
         patch("augur.registry._check_and_record_outcomes", return_value=None), \
         patch.dict("os.environ", {"AUGUR_SKIP_MACRO_FETCH": "1"}):
        from augur.workflow import run_workflow
        result = run_workflow("SPY", steps="fetch,analyze")
    analyze = result["results"]["analyze"]
    abstainers = [a for a in analyze.values() if a.get("abstained")]
    assert abstainers
    for a in abstainers:
        assert a["signal"] == "abstain"
        assert a["score"] is None and a["confidence"] is None


# ------------------------------------------------------ 2. portfolio dedupe

def test_portfolio_dedupes_same_security(monkeypatch):
    analysed = []

    def fake_ctx(ticker):
        analysed.append(ticker)
        ctx = MarketContext(ticker=ticker)
        ctx.data_source = "none"
        ctx.data_error = "offline"
        return ctx

    monkeypatch.setattr("augur.cli_commands.monitor._auto_fetch_context", fake_ctx)
    monkeypatch.setattr("augur.registry._get_learning_engine", lambda: None, raising=False)
    result = CliRunner().invoke(main, ["portfolio", "600519", "600519.SS", "--format", "json"])
    assert result.exit_code == 0, result.output
    payload = json.loads(result.stdout)
    assert analysed == ["600519.SS"]
    assert [r["ticker"] for r in payload["tickers"]] == ["600519.SS"]
    assert payload["duplicates"][0]["ticker"] == "600519.SS"
    assert payload["duplicates"][0]["inputs"] == ["600519", "600519.SS"]


def test_dedupe_tickers_keeps_order():
    from augur.cli_commands.monitor import _dedupe_tickers

    order, dups = _dedupe_tickers(["AAPL", "700.HK", "aapl", "0700.HK", "NVDA"])
    assert order == ["AAPL", "0700.HK", "NVDA"]
    assert set(dups) == {"AAPL", "0700.HK"}


# ------------------------------------------------- 4. calibration schema stamp

class TestCalibrationStamp:
    @pytest.fixture
    def feedback_dir(self, tmp_path, monkeypatch):
        import augur.consensus.paths as paths

        user = tmp_path / "user"
        repo = tmp_path / "repo"
        user.mkdir()
        repo.mkdir()
        monkeypatch.setattr(paths, "USER_FEEDBACK_DIR", user)
        monkeypatch.setattr(paths, "FEEDBACK_DIR", repo)
        monkeypatch.setattr(paths, "_STALE_LOGGED", set())
        return user

    def test_unstamped_files_ignored(self, feedback_dir, caplog):
        from augur.consensus.engine import _check_calibration_status
        from augur.consensus.rolling_ic import load_rolling_ic_weights

        (feedback_dir / "rolling_ic.json").write_text(json.dumps({"weights": {"buffett": 0.4}}))
        (feedback_dir / "oos_evaluation.json").write_text(
            json.dumps({"calibration_status": "validated-calibrated"}))
        with caplog.at_level("WARNING"):
            assert load_rolling_ic_weights() == {}
            assert load_rolling_ic_weights() == {}
            assert _check_calibration_status() == "raw"
        stale = [r for r in caplog.records if "ic_schema" in r.getMessage()]
        assert len(stale) == 2  # once per file, not per call

    def test_stamped_files_used(self, feedback_dir):
        from augur.consensus.engine import _check_calibration_status
        from augur.consensus.rolling_ic import load_rolling_ic_weights

        (feedback_dir / "rolling_ic.json").write_text(
            json.dumps({"ic_schema": 15, "weights": {"buffett": 0.4}}))
        (feedback_dir / "oos_evaluation.json").write_text(
            json.dumps({"ic_schema": 15, "calibration_status": "validated-calibrated"}))
        assert load_rolling_ic_weights() == {"buffett": pytest.approx(0.4)}
        assert _check_calibration_status() == "validated-calibrated"

    def test_no_stale_rolling_ic_shipped(self):
        from pathlib import Path

        import augur

        repo = Path(augur.__file__).resolve().parent.parent.parent
        shipped = repo / "feedback" / "rolling_ic.json"
        if shipped.exists():
            assert json.loads(shipped.read_text()).get("ic_schema") == 15


# ------------------------------------------------- 5. skill run without data

@pytest.fixture
def no_data_market(monkeypatch):
    from augur.consensus_display import no_data_context

    monkeypatch.setattr("augur.data.fetch_market_context",
                        lambda t, *a, **k: no_data_context(t, "simulated outage"))
    monkeypatch.setattr("augur.earnings.EarningsEventService.detect_events",
                        lambda self, *a, **k: [])
    monkeypatch.setattr("augur.registry._get_learning_engine", lambda: None, raising=False)


def test_skill_run_no_data_exit_3(no_data_market):
    result = CliRunner().invoke(main, ["skill", "run", "earnings-prep", "ZZZZQX"])
    assert result.exit_code == 3, result.output
    assert "status: no_data" in result.output
    assert "WITHHELD (no data)" in result.output
    assert "WITHHELD (fund)" not in result.output


def test_skill_runner_status_no_data(no_data_market):
    from augur.skills.runner import run_skill

    res = run_skill("earnings-prep", {"ticker": "ZZZZQX"})
    assert res.status == "no_data"
    assert res.error == ""


@pytest.mark.parametrize("cmd", ["fetch", "analyze", "consensus", "committee"])
def test_invalid_ticker_is_error_1(cmd):
    result = CliRunner().invoke(main, [cmd, "AA;PL"])
    assert result.exit_code == 1, result.output


def test_mcp_workflow_passes_lang(monkeypatch):
    from augur import mcp_server

    seen = {}

    def fake_run(ticker, **kw):
        seen.update(kw)
        return {"ticker": ticker, "steps": ["fetch"], "summary": "ok"}

    monkeypatch.setattr("augur.workflow.run_workflow", fake_run)
    out = mcp_server._run_workflow_tool("AAPL", steps="fetch", lang="en")
    assert seen["lang"] == "en"
    assert "Workflow complete" in out


def test_run_workflow_lang_reaches_context(monkeypatch):
    seen = {}

    def fake_fetch(ticker, lang=None):
        seen["lang"] = lang
        from augur.consensus_display import no_data_context
        return no_data_context(ticker, "offline")

    monkeypatch.setattr("augur.context_builder.fetch_or_no_data", fake_fetch)
    from augur.workflow import run_workflow
    run_workflow("AAPL", steps="fetch", lang="en", track=False)
    assert seen["lang"] == "en"


class TestBankMarginsMissing:
    def _missing(self, info, sector):
        from augur.datasources.yfinance_provider import _margins_not_applicable
        return _margins_not_applicable(info, sector)

    def test_bank_zero_gross_margin_is_missing(self):
        info = {"grossMargins": 0.0, "operatingMargins": 0.45, "profitMargins": 0.33}
        assert self._missing(info, "Financial Services") == {"gross_margins"}

    def test_zero_gross_margin_without_gross_profit(self):
        assert self._missing({"grossMargins": 0.0}, "Industrials") == {"gross_margins"}

    def test_real_margins_kept(self):
        info = {"grossMargins": 0.0, "grossProfits": 1.0e9}
        assert self._missing(info, "Technology") == set()
        assert self._missing({"grossMargins": 0.46}, "Financial Services") == set()


def test_field_value_null_when_missing():
    from augur.consensus_display import field_value

    ctx = MarketContext(ticker="SPY", pe=0.0, roe=0.0, price=600.0)
    ctx.field_availability = {"pe": "missing", "roe": "missing"}
    assert field_value(ctx, "pe") is None
    assert field_value(ctx, "roe") is None
    assert field_value(ctx, "price") == pytest.approx(600.0)
    hand_built = MarketContext(ticker="X", pe=0.0)
    assert field_value(hand_built, "pe") == 0.0


def test_dashboard_analyze_market_data_nulls(monkeypatch):
    from fastapi.testclient import TestClient

    from dashboard.app import app

    def fake_fetch(ticker, *a, **k):
        ctx = MarketContext(ticker="SPY", price=600.0, rsi=55.0, sma20=595.0, sma50=585.0,
                            asset_type="etf")
        ctx.data_source = "yfinance"
        ctx.field_availability = {"pe": "missing", "pb": "missing", "roe": "missing"}
        return ctx

    monkeypatch.setattr("augur.data.fetch_market_context", fake_fetch)
    monkeypatch.setattr("augur.registry._get_learning_engine", lambda: None, raising=False)
    with patch.dict("os.environ", {"AUGUR_SKIP_MACRO_FETCH": "1"}):
        resp = TestClient(app).get("/api/analyze/SPY")
    assert resp.status_code == 200, resp.text
    md = resp.json()["market_data"]
    assert md["pe"] is None and md["pb"] is None and md["roe"] is None
    assert md["price"] == pytest.approx(600.0)


def test_serenity_sector_whole_word():
    from augur.personas.serenity import SerenityAgent

    base = dict(ticker="X", price=10.0, market_cap=2.0, revenue_growth=0.4,
                gross_margins=0.5, pe=20.0)
    toilet = SerenityAgent().analyze(MarketContext(sector="Services", industry="Synoptic Data",
                                                   **base))
    semis = SerenityAgent().analyze(MarketContext(sector="Technology",
                                                  industry="Semiconductors", **base))
    assert toilet.coverage_confidence <= 0.25 < semis.coverage_confidence


def test_ic_summary_heading_counts_rows():
    from augur.backtest import AgentIC, format_ic_summary

    ics = [AgentIC(agent_id=a, ic_20d=v, hit_rate=0.5, avg_score_when_right=6.0)
           for a, v in (("dalio", 0.2), ("marks", 0.1), ("soros", 0.0), ("arps", -0.1))]
    text = format_ic_summary(ics, 0.05, "SPY", lang="en")
    assert "Top 2 masters" in text and "Bottom 2 masters" in text
    assert "Top 3" not in text


# ------------------------------------------------------------ 6. assorted

def _bt_records(tmp_path, monkeypatch, rows):
    from augur.backtest import Backtester, BacktestRecord

    path = tmp_path / "records.jsonl"
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(BacktestRecord(**r).to_dict() if hasattr(BacktestRecord, "to_dict")
                               else r) + "\n")
    monkeypatch.setattr(Backtester, "RECORDS_FILE", path)
    return path


def _rows(agent, scores, source="live", ticker="AAPL"):
    out = []
    for i, s in enumerate(scores):
        out.append({"date": f"2026-01-{i + 1:02d}", "ticker": ticker, "agent_id": agent,
                    "signal": "neutral", "score": s, "confidence": 0.5,
                    "actual_return_5d": 0.01 * i, "actual_return_20d": 0.02 * (i % 3 - 1),
                    "actual_return_60d": 0.01, "hit": bool(i % 2), "data_source": source})
    return out


def test_ic_report_constant_score_no_information(tmp_path, monkeypatch):
    _bt_records(tmp_path, monkeypatch,
                _rows("buffett", [5.0] * 6) + _rows("dalio", [3.0, 6.0, 4.0, 8.0, 5.0, 7.0]))
    result = CliRunner().invoke(main, ["eval", "ic"])
    assert result.exit_code == 0, result.output
    line = next(ln for ln in result.output.splitlines() if "buffett" in ln)
    assert "no information" in line and "0.0000" not in line
    assert "no information" not in next(ln for ln in result.output.splitlines() if "dalio" in ln)


def test_leaderboard_nulls_unmeasured_ic(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from dashboard.app import app

    _bt_records(tmp_path, monkeypatch,
                _rows("buffett", [5.0] * 6) + _rows("dalio", [3.0, 6.0, 4.0, 8.0, 5.0, 7.0]))

    class _LE:
        pending_count = 0
        last_resolution = None

        def get_accuracy(self):
            return {"thiel": {"accuracy_rate": 0.5, "total_predictions": 4,
                              "correct_predictions": 2, "ic": 0.0}}

    monkeypatch.setattr("augur.registry._get_learning_engine", lambda: _LE())
    data = TestClient(app).get("/api/backtest/leaderboard").json()
    by = {r["agent_id"]: r for r in data["leaderboard"]}
    assert by["buffett"]["ic_20d"] is None
    assert by["thiel"]["ic_20d"] is None and by["thiel"]["live_only"] is True
    assert by["dalio"]["ic_20d"] is not None


def test_eval_personas_says_demo_records_ignored(tmp_path, monkeypatch):
    pytest.importorskip("numpy")
    _bt_records(tmp_path, monkeypatch,
                _rows("buffett", [5.0, 6.0, 7.0], source="demo")
                + _rows("dalio", [5.0, 6.0], source="demo"))
    result = CliRunner().invoke(main, ["eval", "personas", "AAPL"])
    assert result.exit_code == 3
    assert "5 demo record(s)" in result.output and "ignored" in result.output


def test_cron_run_updates_last_signal(monkeypatch):
    from augur import cron
    from augur.consensus.engine import ConsensusEngine

    saved = {}
    config = {"watchlist": [{"ticker": "AAPL", "last_signal": "bullish", "last_score": 7.0}],
              "notifications": {}}
    ctx = MarketContext(ticker="AAPL", price=150.0, pe=28.0, roe=0.5)
    consensus = ConsensusEngine().compute({"dalio": _resp("dalio", SignalType.NEUTRAL, 5.5),
                                           "marks": _resp("marks", SignalType.NEUTRAL, 5.0),
                                           "soros": _resp("soros", SignalType.NEUTRAL, 6.0)})
    monkeypatch.setattr(cron, "load_watchlist", lambda: config)
    monkeypatch.setattr(cron, "save_watchlist", lambda c: saved.update(c))
    monkeypatch.setattr(cron, "_send_notifications", lambda *a, **k: None)
    monkeypatch.setattr("augur.data.fetch_market_context", lambda t: ctx)
    monkeypatch.setattr("augur.history.save_analysis", lambda *a, **k: None)
    monkeypatch.setattr("augur.registry.DecisionCoordinator.analyze_with_all",
                        lambda self, c, **k: {})
    monkeypatch.setattr("augur.registry.DecisionCoordinator.get_consensus",
                        lambda self, r, **k: consensus)
    monkeypatch.setattr("augur.registry.resolve_pending_outcomes",
                        lambda le: {"resolved": 0, "failed": 0, "still_pending": 0})
    cron.run_watchlist_analysis()
    item = saved["watchlist"][0]
    assert item["last_signal"] == "neutral"
    assert item["last_score"] == pytest.approx(consensus.score, abs=0.01)
    assert item["last_run"].endswith("Z")


class TestScoreAgreesWithSignal:
    @pytest.mark.parametrize("score,signal,text", [
        (6.9909, "neutral", "6.99"), (6.99996, "neutral", "6.9999"), (7.0, "bullish", "7.0"),
        (7.24, "bullish", "7.2"), (4.04, "neutral", "4.04"), (3.96, "bearish", "4.0"),
        (7.5, "neutral", "7.5"),  # signal changed by a veto: no fake precision
    ])
    def test_score_text(self, score, signal, text):
        from augur.consensus_display import score_text
        assert score_text(score, signal) == text

    def test_display_score_and_record(self):
        from augur.consensus_display import consensus_record, display_score

        cons = AgentResponse(agent_id="consensus", agent_name="Consensus",
                             signal=SignalType.NEUTRAL, confidence=0.5, score=6.9909,
                             reasoning="")
        assert display_score(cons) == "6.99/10"
        assert consensus_record(cons)["score"] == pytest.approx(6.99)


# --------------------------------------------------- 7. legacy bare tickers

def _pred(ticker, agent, day, ts, outcome=None, signal="bullish", score=7.5):
    return {"ticker": ticker, "agent_id": agent, "signal": signal, "score": score,
            "confidence": 0.6, "timestamp": ts, "date": day, "outcome": outcome}


def test_learning_canonicalises_and_dedupes(tmp_path):
    from augur.learning import LearningEngine

    path = tmp_path / "learned_weights.json"
    preds = [
        _pred("600519", "buffett", "2026-07-01", 1000.0, outcome=0.05),
        _pred("600519.SS", "buffett", "2026-07-01", 2000.0, outcome=0.05),
        _pred("600519", "graham", "2026-07-02", 3000.0),
    ]
    acc = {"buffett": {"correct": 2, "total": 2, "ic_sum": 0.8, "ic_count": 2}}
    path.write_text(json.dumps({"weights": {}, "accuracy": acc, "predictions": preds,
                                "schema": 2}))
    before = path.read_text()
    le = LearningEngine(weights_path=path)
    assert path.read_text() == before  # read only, no rewrite
    tickers = sorted({p["ticker"] for p in le._predictions})
    assert tickers == ["600519.SS"]
    assert len([p for p in le._predictions if p["agent_id"] == "buffett"]) == 1
    a = le.get_accuracy()["buffett"]
    assert a["total_predictions"] == 1 and a["correct_predictions"] == 1
    assert le.get_pending_tickers() == ["600519.SS"]


def test_history_filter_finds_legacy_bare_ticker(tmp_path, monkeypatch):
    import augur.history as history

    monkeypatch.setattr(history, "HISTORY_DIR", tmp_path)
    for i, tk in enumerate(("600519", "600519.SS", "AAPL")):
        (tmp_path / f"2026070{i}_000000_{tk}.json").write_text(json.dumps({
            "id": f"2026070{i}_000000_{tk}", "ticker": tk, "timestamp": f"2026-07-0{i + 1}",
            "result": {"consensus": {"signal": "neutral", "score": 6.0}}}))
    recs = history.list_history(ticker_filter="600519.SS")
    assert len(recs) == 2
    assert {r["ticker"] for r in recs} == {"600519.SS"}
    assert history.count_history(ticker_filter="600519.SS") == 2
    assert len(history.list_history(ticker_filter="600519")) == 2


def test_fund_stripped_pe_pb_flagged_missing(monkeypatch):
    """Yahoo reports a look-through trailingPE for SPY; the provider strips it
    to 0.0, which must be flagged missing (API shows null, not 0)."""
    from tests.test_etf_data import SPY_BARS, SPY_INFO, _fetch, _SpyFunds

    out = _fetch(SPY_INFO, SPY_BARS, funds=_SpyFunds())
    assert out["pe"] == 0.0 and out["pb"] == 0.0
    assert {"pe", "pb"} <= set(out["missing_fields"])
    # Market value filled from AUM is a reading.
    assert out["market_cap"] > 0 and "market_cap" not in out["missing_fields"]


def test_batch_and_skill_invalid_ticker_exit_1():
    assert CliRunner().invoke(main, ["batch", "AA;PL"]).exit_code == 1
    res = CliRunner().invoke(main, ["skill", "run", "earnings-prep", "AA;PL"])
    assert res.exit_code == 1
    assert "Invalid ticker" in res.output
