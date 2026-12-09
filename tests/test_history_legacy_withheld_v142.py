# -*- coding: utf-8 -*-
"""v14.2: history records saved before v14.1 lost the withheld flag.

v14.0's compact writers (cron, watchlist, committee) stored a withheld fund
consensus as neutral / 5.0 / confidence 0.0 with no flag. The history reader
now infers the flag from that placeholder triple, unless the record carries
counter-evidence (equity asset type, or enough applicable personas).
"""

import json

import pytest

from augur.consensus_display import infer_legacy_withheld

_PLACEHOLDER = {"signal": "neutral", "score": 5.0, "confidence": 0.0}


@pytest.fixture
def history_dir(tmp_path, monkeypatch):
    import augur.history as h
    monkeypatch.setattr(h, "HISTORY_DIR", tmp_path / "history")
    h._invalidate_count_cache()
    return tmp_path / "history"


def _write(history_dir, hid, result, ticker="SPY"):
    history_dir.mkdir(parents=True, exist_ok=True)
    (history_dir / f"{hid}.json").write_text(json.dumps({
        "id": hid, "ticker": ticker, "timestamp": "2026-11-26T10:00:00Z", "result": result,
    }), encoding="utf-8")


def _op(aid, na):
    return {"agent_id": aid, "score": 5.0, "signal": "neutral", "not_applicable": na}


class TestInference:
    def test_cron_style_placeholder_is_withheld(self):
        assert infer_legacy_withheld({"consensus": dict(_PLACEHOLDER, key_findings=[]),
                                      "agent_count": 18, "source": "cron"})

    def test_real_neutral_readings_are_not(self):
        # real fund consensus: neutral 5.0 at 43% (ROADMAP v14.1 SPY run)
        assert not infer_legacy_withheld({"consensus": dict(_PLACEHOLDER, confidence=0.43)})
        assert not infer_legacy_withheld({"consensus": dict(_PLACEHOLDER, score=5.2)})
        assert not infer_legacy_withheld({"consensus": dict(_PLACEHOLDER, signal="bullish")})
        assert not infer_legacy_withheld({"consensus": {"signal": "neutral"}})

    def test_explicit_equity_is_counter_evidence(self):
        assert not infer_legacy_withheld({"consensus": dict(_PLACEHOLDER), "asset_type": "equity"})
        assert not infer_legacy_withheld({"consensus": dict(
            _PLACEHOLDER, metadata={"asset_type": "equity"})})

    def test_committee_opinions_decide_by_applicable_count(self):
        abstain = [_op(f"a{i}", True) for i in range(16)]
        withheld = {"consensus": dict(_PLACEHOLDER), "opinions": abstain + [_op("dalio", False)]}
        assert infer_legacy_withheld(withheld)
        enough = {"consensus": dict(_PLACEHOLDER),
                  "opinions": abstain + [_op(x, False) for x in ("dalio", "marks", "soros")]}
        assert not infer_legacy_withheld(enough)

    def test_flagged_and_malformed_records_are_left_alone(self):
        assert not infer_legacy_withheld({"consensus": dict(_PLACEHOLDER, consensus_withheld=True)})
        assert not infer_legacy_withheld(None)
        assert not infer_legacy_withheld({"consensus": "neutral"})
        assert not infer_legacy_withheld({"consensus": dict(_PLACEHOLDER, score=True)})


class TestHistoryReaders:
    def test_list_history_marks_inferred(self, history_dir):
        from augur.history import list_history
        _write(history_dir, "20261126_100000_000001_SPY", {"consensus": dict(_PLACEHOLDER)})
        _write(history_dir, "20261126_100000_000002_AAPL",
               {"consensus": {"signal": "neutral", "score": 5.0, "confidence": 0.61}},
               ticker="AAPL")
        recs = {r["ticker"]: r for r in list_history()}
        assert recs["SPY"]["consensus_withheld"] is True
        assert recs["SPY"]["withheld_inferred"] is True
        assert "consensus_withheld" not in recs["AAPL"]

    def test_inferred_record_is_not_neutral_in_filters(self, history_dir):
        from augur.history import count_history, list_history
        _write(history_dir, "20261126_100000_000001_SPY", {"consensus": dict(_PLACEHOLDER)})
        assert list_history(signal_filter="neutral") == []
        assert count_history(signal_filter="neutral") == 0

    def test_get_history_flags_consensus_in_memory_only(self, history_dir):
        from augur.consensus_display import consensus_withheld, display_score
        from augur.history import get_history
        hid = "20261126_100000_000001_SPY"
        _write(history_dir, hid, {"consensus": dict(_PLACEHOLDER)})
        rec = get_history(hid)
        cons = rec["result"]["consensus"]
        assert consensus_withheld(cons) and cons["withheld_inferred"] is True
        assert cons["withheld_reason"].startswith("inferred")
        assert display_score(cons) == "--"
        # the file itself is not rewritten
        on_disk = json.loads((history_dir / f"{hid}.json").read_text(encoding="utf-8"))
        assert "consensus_withheld" not in on_disk["result"]["consensus"]

    def test_v141_flagged_record_keeps_its_own_reason(self, history_dir):
        from augur.history import get_history, list_history
        hid = "20261127_100000_000001_SPY"
        _write(history_dir, hid, {"consensus": dict(
            _PLACEHOLDER, consensus_withheld=True, withheld_reason="engine reason")})
        assert "withheld_inferred" not in list_history()[0]
        cons = get_history(hid)["result"]["consensus"]
        assert cons["withheld_reason"] == "engine reason"
        assert "withheld_inferred" not in cons
