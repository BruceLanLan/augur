# -*- coding: utf-8 -*-
"""v14.2: `augur records prune-funds` removes pre-v14 fund predictions from
the learning records and takes their outcomes back out of persona accuracy.

Hermetic: the quoteType lookup is patched; files live under tmp_path.
"""

import json
from pathlib import Path
from unittest.mock import patch

import pytest
from click.testing import CliRunner

from augur.learning import LearningEngine, prune_tickers


def _pred(ticker, agent, signal, score, ts, outcome=None):
    return {"ticker": ticker, "agent_id": agent, "signal": signal, "score": score,
            "confidence": 0.5, "timestamp": ts, "date": "2026-01-01", "outcome": outcome}


def _seed(weights: Path):
    """Build the files through the real engine so counters are genuine."""
    le = LearningEngine(weights_path=weights)
    rows = [
        ("SPY", "buffett", "bullish", 8.0, 1000.0, 0.05),
        ("SPY", "graham", "bearish", 2.0, 1001.0, 0.05),
        ("AAPL", "buffett", "bullish", 7.0, 1002.0, 0.04),
        ("AAPL", "graham", "neutral", 5.0, 1003.0, 0.01),
        ("AAPL", "buffett", "bearish", 3.0, 1004.0, -0.05),
    ]
    for t, a, sig, sc, ts, ret in rows:
        p = _pred(t, a, sig, sc, ts, ret)
        le._predictions.append(p)
        le._update_accuracy(a, le._evaluate_prediction(p, ret), ret, sc)
        le._append_outcome(p)
    le._predictions.append(_pred("SPY", "buffett", "neutral", 5.0, 2000.0))   # pending
    le._predictions.append(_pred("MSFT", "graham", "neutral", 5.0, 2001.0))   # pending
    le._recalculate_weights()
    le._save_weights()
    return le


@pytest.fixture
def weights(tmp_path):
    w = tmp_path / "learned_weights.json"
    _seed(w)
    return w


def _expected_without_spy(tmp_path):
    """Counters the engine would have had if SPY had never been recorded."""
    le = LearningEngine(weights_path=tmp_path / "clean" / "w.json")
    for t, a, sig, sc, ret in [("AAPL", "buffett", "bullish", 7.0, 0.04),
                               ("AAPL", "graham", "neutral", 5.0, 0.01),
                               ("AAPL", "buffett", "bearish", 3.0, -0.05)]:
        p = _pred(t, a, sig, sc, 0)
        le._update_accuracy(a, le._evaluate_prediction(p, ret), ret, sc)
    le._recalculate_weights()
    return le._accuracy, le._weights


class TestPruneTickers:
    def test_dry_run_changes_nothing(self, weights):
        before = weights.read_text(encoding="utf-8")
        log_before = weights.with_name("prediction_outcomes.jsonl").read_text(encoding="utf-8")
        rep = prune_tickers(["spy"], weights_path=weights)
        assert rep["applied"] is False
        assert rep["predictions_removed"] == 3 and rep["pending_removed"] == 1
        assert rep["log_lines_removed"] == 2 and rep["outcomes_subtracted"] == 2
        assert rep["accuracy_changes"]["graham"] == {
            "before": "1/2", "after": "1/1", "method": "rebuilt"}
        assert rep["reconciled"] is True
        assert weights.read_text(encoding="utf-8") == before
        assert weights.with_name("prediction_outcomes.jsonl").read_text(encoding="utf-8") == log_before
        assert not list(weights.parent.glob("*.bak-*"))

    def test_apply_matches_never_having_recorded_the_fund(self, weights, tmp_path):
        rep = prune_tickers(["SPY"], weights_path=weights, apply=True)
        assert rep["applied"] and len(rep["backups"]) == 2
        for b in rep["backups"]:
            assert Path(b).exists()
        data = json.loads(weights.read_text(encoding="utf-8"))
        assert {p["ticker"] for p in data["predictions"]} == {"AAPL", "MSFT"}
        acc, w = _expected_without_spy(tmp_path)
        for aid, exp in acc.items():
            got = data["accuracy"][aid]
            assert (got["correct"], got["total"], got["ic_count"]) == \
                (exp["correct"], exp["total"], exp["ic_count"])
            assert got["ic_sum"] == pytest.approx(exp["ic_sum"])
        assert data["weights"] == pytest.approx(w)
        log = weights.with_name("prediction_outcomes.jsonl").read_text(encoding="utf-8")
        assert "SPY" not in log and log.count("\n") == 3
        # the engine loads the pruned file and keeps it pruned on its next save
        le = LearningEngine(weights_path=weights)
        le.record_prediction("AAPL", "buffett", "bullish", 7.0, 0.6)
        assert "SPY" not in {p["ticker"] for p in le._predictions}

    def test_counter_larger_than_file_subtracts_fund_outcomes(self, weights):
        data = json.loads(weights.read_text(encoding="utf-8"))
        # 5 extra outcomes resolved before the log existed (2 of them correct)
        data["accuracy"]["buffett"]["total"] += 5
        data["accuracy"]["buffett"]["correct"] += 2
        weights.write_text(json.dumps(data), encoding="utf-8")
        rep = prune_tickers(["SPY"], weights_path=weights)
        assert rep["reconciled"] is False
        assert rep["mismatched_counters"] == {"buffett": "more"}
        # 5/8 minus the SPY bullish hit -> 4/7; the 5 older outcomes stay
        assert rep["accuracy_changes"]["buffett"] == {
            "before": "5/8", "after": "4/7", "method": "subtracted"}

    def test_counter_smaller_than_file_is_rebuilt_not_overcorrected(self, weights):
        data = json.loads(weights.read_text(encoding="utf-8"))
        # This process never counted the AAPL graham outcome another process
        # resolved: the counter only holds the SPY miss (0/1).
        data["accuracy"]["graham"] = {"correct": 0, "total": 1,
                                      "ic_sum": data["accuracy"]["graham"]["ic_sum"] - 0.0,
                                      "ic_count": 1}
        weights.write_text(json.dumps(data), encoding="utf-8")
        rep = prune_tickers(["SPY"], weights_path=weights, apply=True)
        assert rep["mismatched_counters"] == {"graham": "fewer"}
        # subtracting would leave 0/0; the file says graham has one non-fund hit
        assert rep["accuracy_changes"]["graham"]["after"] == "1/1"
        assert rep["accuracy_changes"]["graham"]["method"] == "rebuilt"
        acc = json.loads(weights.read_text(encoding="utf-8"))["accuracy"]["graham"]
        assert (acc["correct"], acc["total"], acc["ic_count"]) == (1, 1, 1)
        assert acc["ic_sum"] == pytest.approx(0.0)  # neutral 5.0 -> IC term 0

    def test_missing_files_and_empty_list(self, tmp_path):
        rep = prune_tickers(["SPY"], weights_path=tmp_path / "none.json", apply=True)
        assert rep["applied"] is False and rep["predictions_removed"] == 0
        assert prune_tickers([], weights_path=tmp_path / "none.json")["tickers"] == []


class TestPruneFundsCli:
    def _run(self, weights, args, quote_types):
        from augur.cli import main
        with patch("augur.learning._get_weights_path", return_value=weights), \
             patch("augur.cli_commands.records_cmd._quote_type_lookup",
                   side_effect=lambda t: quote_types[t]):
            return CliRunner().invoke(main, ["records", "prune-funds", *args])

    def test_default_is_dry_run_with_detection(self, weights):
        res = self._run(weights, [], {"SPY": "ETF", "AAPL": "EQUITY", "MSFT": "EQUITY"})
        assert res.exit_code == 0, res.output
        assert "funds to prune: SPY" in res.output
        assert "Dry run" in res.output
        assert "SPY" in weights.read_text(encoding="utf-8")

    def test_unknown_tickers_are_kept_and_listed(self, weights):
        # an empty mapping makes every lookup fail (KeyError), as offline would
        res = self._run(weights, ["--apply"], {})
        assert res.exit_code == 0, res.output
        assert "Could not classify (kept): AAPL, MSFT, SPY" in res.output
        assert "SPY" in weights.read_text(encoding="utf-8")

    def test_apply_with_explicit_list(self, weights):
        res = self._run(weights, ["--tickers", "spy,QQQ", "--no-detect", "--apply"], {})
        assert res.exit_code == 0, res.output
        assert "Removed. Backups:" in res.output
        assert "Not in the learning records: QQQ" in res.output
        assert "SPY" not in json.dumps(json.loads(weights.read_text(encoding="utf-8"))["predictions"])

    def test_json_report(self, weights):
        res = self._run(weights, ["--json"], {"SPY": "ETF", "AAPL": "EQUITY", "MSFT": "EQUITY"})
        rep = json.loads(res.output)
        assert rep["dry_run"] is True and rep["detected_funds"] == ["SPY"]
        assert rep["predictions_removed"] == 3


def test_a_share_etf_codes_need_no_network():
    from augur.cli_commands.records_cmd import classify_fund_tickers

    def no_network(t):
        raise AssertionError("lookup should not run for " + t)
    funds, others, unknown = classify_fund_tickers(["510300.SS"], lookup=no_network)
    assert funds == ["510300.SS"] and not others and not unknown
