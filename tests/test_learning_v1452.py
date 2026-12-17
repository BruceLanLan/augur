"""v14.5.2: same-day dedupe across processes, and no settlement over a
history gap."""
from datetime import datetime, timedelta, timezone

import pytest

import augur.learning as learning
from augur.learning import LearningEngine


def _ts(day, hour=9):
    return datetime.strptime(day, "%Y-%m-%d").replace(hour=hour, tzinfo=timezone.utc).timestamp()


class _Clock:
    def __init__(self, t):
        self.t = t

    def __call__(self):
        return self.t


@pytest.fixture
def clock(monkeypatch):
    c = _Clock(_ts("2026-12-01"))
    monkeypatch.setattr(learning.time, "time", c)
    return c


def _msft_buffett(le):
    return [p for p in le._predictions
            if p["ticker"] == "MSFT" and p["agent_id"] == "buffett" and p["outcome"] is None]


def test_three_engines_keep_the_latest_same_day_prediction(tmp_path, clock):
    path = tmp_path / "w.json"
    a = LearningEngine(weights_path=path)
    a.record_prediction("MSFT", "buffett", "bullish", 7.0, 0.8, dedupe_day=True)
    srv = LearningEngine(weights_path=path)
    cli = LearningEngine(weights_path=path)
    clock.t += 10
    cli.record_prediction("MSFT", "buffett", "bearish", 3.0, 0.8, dedupe_day=True)
    clock.t += 10
    srv.record_prediction("AAPL", "buffett", "bullish", 6.0, 0.8, dedupe_day=True)
    fresh = LearningEngine(weights_path=path)
    assert [p["signal"] for p in _msft_buffett(fresh)] == ["bearish"]
    assert fresh.pending_count == 2
    # The first engine still holds the replaced bullish copy; saving again
    # must not resurrect it either.
    clock.t += 10
    a.record_prediction("MSFT", "munger", "neutral", 5.0, 0.8, dedupe_day=True)
    fresh = LearningEngine(weights_path=path)
    assert [p["signal"] for p in _msft_buffett(fresh)] == ["bearish"]
    assert fresh.pending_count == 3
    assert [p["signal"] for p in _msft_buffett(a)] == ["bearish"]


def test_older_writer_saving_last_does_not_win(tmp_path, clock):
    """Last writer by record timestamp, not by save order."""
    path = tmp_path / "w.json"
    old = LearningEngine(weights_path=path)
    new = LearningEngine(weights_path=path)
    with old.batch():
        old.record_prediction("MSFT", "buffett", "bullish", 7.0, 0.8, dedupe_day=True)
        clock.t += 10
        new.record_prediction("MSFT", "buffett", "bearish", 3.0, 0.8, dedupe_day=True)
    # ``old`` saved after ``new`` (batch exit) but its record is older.
    fresh = LearningEngine(weights_path=path)
    assert [p["signal"] for p in _msft_buffett(fresh)] == ["bearish"]


def test_without_dedupe_same_day_predictions_are_kept(tmp_path, clock):
    path = tmp_path / "w.json"
    a = LearningEngine(weights_path=path)
    b = LearningEngine(weights_path=path)
    a.record_prediction("MSFT", "buffett", "bullish", 7.0, 0.8)
    clock.t += 10
    b.record_prediction("MSFT", "buffett", "bearish", 3.0, 0.8)
    fresh = LearningEngine(weights_path=path)
    assert len(_msft_buffett(fresh)) == 2


def test_different_days_are_not_collapsed(tmp_path, clock):
    path = tmp_path / "w.json"
    a = LearningEngine(weights_path=path)
    a.record_prediction("MSFT", "buffett", "bullish", 7.0, 0.8, dedupe_day=True)
    b = LearningEngine(weights_path=path)
    clock.t += 86400
    b.record_prediction("MSFT", "buffett", "bearish", 3.0, 0.8, dedupe_day=True)
    assert len(_msft_buffett(LearningEngine(weights_path=path))) == 2


# ---- settlement over a history gap ----

def _closes(start, n, f):
    d0 = datetime.strptime(start, "%Y-%m-%d")
    return [((d0 + timedelta(days=i)).strftime("%Y-%m-%d"), f(i)) for i in range(n)]


def _pending(le, day):
    le._predictions.append({"ticker": "AAPL", "agent_id": "buffett", "signal": "bullish",
                            "score": 7.0, "confidence": 0.6, "timestamp": _ts(day) + 7,
                            "date": day, "outcome": None})


def test_entry_bar_far_after_prediction_stays_pending(tmp_path):
    le = LearningEngine(weights_path=tmp_path / "w.json")
    _pending(le, "2025-12-01")
    closes = _closes("2025-12-17", 120, lambda i: 100.0 + i)
    assert le.resolve_from_prices("AAPL", closes, now=_ts("2026-03-01")) == 0
    assert le.pending_count == 1


def test_holiday_gap_still_settles(tmp_path):
    """Lunar New Year: a Saturday prediction, next session ten days later."""
    le = LearningEngine(weights_path=tmp_path / "w.json")
    _pending(le, "2026-02-14")
    closes = [c for c in _closes("2026-01-01", 150, lambda i: 100.0 + i)
              if not ("2026-02-14" <= c[0] <= "2026-02-23")]
    assert le.resolve_from_prices("AAPL", closes, now=_ts("2026-05-01")) == 1
    assert le._predictions[0]["entry_date"] == "2026-02-24"


def test_exit_bar_far_after_horizon_stays_pending(tmp_path):
    le = LearningEngine(weights_path=tmp_path / "w.json")
    _pending(le, "2026-01-01")
    closes = [c for c in _closes("2026-01-01", 120, lambda i: 100.0 + i)
              if not ("2026-01-25" <= c[0] <= "2026-02-20")]
    assert le.resolve_from_prices("AAPL", closes, now=_ts("2026-05-01")) == 0


def test_stale_copy_is_not_settled(tmp_path, clock):
    """An engine that still holds a prediction another process replaced
    must not settle it."""
    path = tmp_path / "w.json"
    clock.t = _ts("2026-01-05")
    stale = LearningEngine(weights_path=path)
    stale.record_prediction("AAPL", "buffett", "bullish", 7.0, 0.8, dedupe_day=True)
    other = LearningEngine(weights_path=path)
    clock.t += 10
    other.record_prediction("AAPL", "buffett", "bearish", 3.0, 0.8, dedupe_day=True)
    closes = _closes("2026-01-01", 120, lambda i: 100.0 + i)
    assert stale.resolve_from_prices("AAPL", closes, now=_ts("2026-04-01")) == 1
    fresh = LearningEngine(weights_path=path)
    settled = [p for p in fresh._predictions if p["outcome"] is not None]
    assert [p["signal"] for p in settled] == ["bearish"]
    log = (tmp_path / "prediction_outcomes.jsonl").read_text().splitlines()
    assert len(log) == 1 and '"bearish"' in log[0]


def test_outcome_check_fetches_back_to_oldest_pending(tmp_path, monkeypatch):
    import time as _time

    from augur import registry

    le = LearningEngine(weights_path=tmp_path / "w.json")
    le._predictions.append({"ticker": "AAPL", "agent_id": "buffett", "signal": "bullish",
                            "score": 7.0, "confidence": 0.6, "date": "x", "outcome": None,
                            "timestamp": _time.time() - 400 * 86400})
    seen = []
    monkeypatch.setattr("augur.data.fetch_history",
                        lambda t, period="1y", **kw: seen.append(period) or [])
    registry._check_and_record_outcomes(le, "AAPL")
    assert seen == ["2y"]
