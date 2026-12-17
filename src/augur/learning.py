# -*- coding: utf-8 -*-
"""
augur.learning - Agent Learning Engine

Tracks prediction accuracy from IC (Information Coefficient) feedback,
adjusts agent consensus weights based on historical accuracy, and
persists learned weights to disk.

Architecture:
    - LearningEngine: Records predictions, tracks outcomes, recalculates weights
    - Weight persistence: JSON file at ~/.augur/learned_weights.json
    - IC-based scoring: combines accuracy rate + information coefficient

Workflow:
    1. record_prediction() - store agent predictions during analysis
    2. record_outcome() - provide actual returns for a ticker
    3. Internally: evaluate correctness, update IC, recalculate weights
    4. get_weights() - retrieve optimized weights for use in consensus

Weight Calculation:
    - Accuracy rate: correct predictions / total predictions
    - IC contribution: correlation between predicted score direction and actual return
    - Combined weight: 50% accuracy + 50% IC-based score, clamped to [0.1, 3.0]
    - Normalized to sum to 1.0 across all tracked agents

Integration:
    - Used as module-level singleton in registry.py (_get_learning_engine())
    - Weights blended into consensus: 60% base weight + 40% learned weight
    - Minimum 3 predictions required before weights become active

Usage:
    engine = LearningEngine()
    engine.record_prediction("AAPL", "buffett", "bullish", 7.5, 0.8)
    engine.record_outcome("AAPL", actual_return=0.05)
    weights = engine.get_weights()
"""

import json
import logging
import math
import threading
import time
from bisect import bisect_left, bisect_right
from datetime import datetime, timedelta, timezone
from contextlib import contextmanager
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple

logger = logging.getLogger(__name__)


def _get_weights_path() -> Path:
    """Get the path for persisting learned weights."""
    from augur.data_dir import get_data_dir
    augur_dir = get_data_dir()
    augur_dir.mkdir(parents=True, exist_ok=True)
    return augur_dir / "learned_weights.json"


_SCHEMA_VERSION = 2

# Entry / exit closes may lie at most this many calendar days after the day
# they stand for (about five sessions plus a long holiday such as Lunar New
# Year). Beyond that the history has a gap there and the return would span a
# different window: a 2025-12-01 prediction against a history starting on
# 2025-12-17 used to settle over 14 days instead of 30.
_MAX_BAR_GAP_DAYS = 10


@contextmanager
def _file_lock(path: Path):
    """Exclusive advisory lock across processes (no-op where fcntl is missing)."""
    try:
        import fcntl
    except ImportError:  # Windows
        yield
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(fh, fcntl.LOCK_UN)


def _prediction_key(pred: Dict[str, Any]) -> Tuple[Any, Any, float]:
    return (pred.get("ticker"), pred.get("agent_id"), round(float(pred.get("timestamp", 0) or 0), 6))


def _days_between(a: str, b: str) -> int:
    return (datetime.strptime(b, "%Y-%m-%d") - datetime.strptime(a, "%Y-%m-%d")).days


def _collapse_same_day(preds: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Apply same-day dedupe across copies merged from several processes.

    A pending prediction recorded with ``dedupe_day`` replaces every earlier
    pending one of the same ticker, agent and UTC day, wherever it was
    recorded: of each such group only the latest (by timestamp) survives if
    it is a dedupe record. Returns ``(kept, dropped)``."""
    newest: Dict[Tuple[Any, Any, str], Dict[str, Any]] = {}
    for p in preds:
        if p.get("outcome") is not None:
            continue
        k = (p.get("ticker"), p.get("agent_id"), _prediction_day(p))
        cur = newest.get(k)
        if cur is None or float(p.get("timestamp", 0) or 0) > float(cur.get("timestamp", 0) or 0):
            newest[k] = p
    kept, dropped = [], []
    for p in preds:
        if p.get("outcome") is None:
            top = newest[(p.get("ticker"), p.get("agent_id"), _prediction_day(p))]
            if top is not p and top.get("dedupe_day"):
                dropped.append(p)
                continue
        kept.append(p)
    return kept, dropped


def _canonical(ticker: Any) -> str:
    try:
        from augur.consensus_display import canonical_ticker
        return canonical_ticker(ticker)
    except Exception:  # never let bookkeeping break learning
        return str(ticker or "").strip().upper()


def _canonicalise_predictions(
    preds: List[Dict[str, Any]],
) -> Tuple[List[Dict[str, Any]], List[Tuple[Dict[str, Any], Tuple[Any, Any, float]]]]:
    """Key legacy bare tickers canonically on read (v15; the file is not
    migrated, it is saved canonical the next time it is written).

    Predictions recorded before v14.5.2 may say ``600519`` where newer ones
    say ``600519.SS``. Read as two securities they resolved separately and a
    same-day pair counted twice in accuracy. Each prediction's ticker is
    canonicalised; when that makes two predictions of one agent on one day
    and one security (and at least one was renamed), only the newest is
    kept. Returns ``(kept, dropped)`` where ``dropped`` pairs each removed
    prediction with its original key.
    """
    renamed_keys: Dict[int, Tuple[Any, Any, float]] = {}
    for p in preds:
        if not isinstance(p, dict):
            continue
        canon = _canonical(p.get("ticker"))
        if canon and canon != p.get("ticker"):
            renamed_keys[id(p)] = _prediction_key(p)
            p["ticker"] = canon
    if not renamed_keys:
        return preds, []
    groups: Dict[Tuple[Any, Any, str], List[Dict[str, Any]]] = {}
    for p in preds:
        if isinstance(p, dict):
            groups.setdefault((p.get("ticker"), p.get("agent_id"), _prediction_day(p)), []).append(p)
    drop_ids = set()
    for group in groups.values():
        if len(group) < 2 or not any(id(p) in renamed_keys for p in group):
            continue
        # Keep one: a resolved prediction over a pending one, then the newest.
        keep = max(group, key=lambda p: (p.get("outcome") is not None,
                                         float(p.get("timestamp", 0) or 0)))
        drop_ids.update(id(p) for p in group if p is not keep)
    kept = [p for p in preds if id(p) not in drop_ids]
    dropped = [(p, renamed_keys.get(id(p)) or _prediction_key(p))
               for p in preds if id(p) in drop_ids]
    return kept, dropped


def _prediction_day(pred: Dict[str, Any]) -> str:
    """UTC calendar day a prediction was made (YYYY-MM-DD)."""
    day = pred.get("date")
    if isinstance(day, str) and len(day) >= 10:
        return day[:10]
    return time.strftime("%Y-%m-%d", time.gmtime(pred.get("timestamp", 0)))


# Regular-session close per exchange, by ticker suffix (local wall clock).
# Anything else is treated as a US listing. Holidays, half-days and lunch
# breaks are ignored: only "was the prediction made at/after today's close"
# matters, and the price history itself decides which day is the next session.
_EXCHANGE_CLOSE = {
    ".HK": ("Asia/Hong_Kong", 16, 0),
    ".SS": ("Asia/Shanghai", 15, 0),
    ".SZ": ("Asia/Shanghai", 15, 0),
}
_DEFAULT_CLOSE = ("America/New_York", 16, 0)


def _entry_reference(pred: Dict[str, Any]) -> Tuple[str, bool]:
    """Exchange-local day a prediction was made and whether it came after close.

    Returns ``(day, after_close)``. A prediction made at or after the
    exchange's close cannot trade at that day's close -- and may already
    reflect after-hours news (e.g. earnings released after the bell) -- so
    its entry is the *next* session's close; otherwise the entry is that
    day's close. Exits use the same rule at ``day + horizon``.

    Falls back to the legacy UTC day with ``after_close=False`` when the
    prediction has no timestamp or the time-zone database is unavailable.
    """
    ts = pred.get("timestamp")
    if isinstance(ts, (int, float)) and not isinstance(ts, bool) and ts > 0:
        ticker = str(pred.get("ticker") or "").upper()
        tz_name, hour, minute = next(
            (v for suffix, v in _EXCHANGE_CLOSE.items() if ticker.endswith(suffix)),
            _DEFAULT_CLOSE,
        )
        try:
            from zoneinfo import ZoneInfo
            local = datetime.fromtimestamp(ts, tz=timezone.utc).astimezone(ZoneInfo(tz_name))
        except Exception:
            return _prediction_day(pred), False
        after_close = (local.hour, local.minute) >= (hour, minute)
        return local.strftime("%Y-%m-%d"), after_close
    return _prediction_day(pred), False


def _is_correct(signal: Any, actual_return: float) -> bool:
    """Was a bullish / bearish / neutral call right about ``actual_return``?"""
    signal = str(signal or "neutral").strip().lower()
    if signal == "bullish" and actual_return > 0.02:
        return True
    elif signal == "bearish" and actual_return < -0.02:
        return True
    elif signal == "neutral" and abs(actual_return) <= 0.02:
        return True
    return False


def _ic_contribution(predicted_score: float, actual_return: float) -> float:
    """Score x direction "IC" term: the 0-10 score mapped to -1..1 times the
    sign of the return (not a correlation coefficient)."""
    normalized_score = (predicted_score - 5.0) / 5.0
    return normalized_score * (1.0 if actual_return > 0 else -1.0)


def _weights_from_accuracy(accuracy: Dict[str, Dict[str, Any]]) -> Dict[str, float]:
    """Normalized consensus weights from per-agent accuracy counters."""
    raw_weights = {}
    for agent_id, acc in accuracy.items():
        if acc["total"] < 3:
            # Not enough data, use neutral weight
            raw_weights[agent_id] = 1.0
            continue

        # Weight based on accuracy rate and IC
        accuracy_rate = acc["correct"] / acc["total"]
        ic = acc["ic_sum"] / acc["ic_count"] if acc["ic_count"] > 0 else 0.0

        # Combine accuracy and IC into a weight
        # Higher accuracy and positive IC = higher weight
        weight = 0.5 * (accuracy_rate * 2) + 0.5 * max(0, ic + 1)
        raw_weights[agent_id] = max(0.1, min(3.0, weight))  # Clamp to [0.1, 3.0]

    if not raw_weights:
        return {}
    # Normalize weights to sum to 1
    total = sum(raw_weights.values())
    if total > 0:
        return {k: v / total for k, v in raw_weights.items()}
    return {k: 1.0 / len(raw_weights) for k in raw_weights}


class LearningEngine:
    """
    Agent Learning Engine.

    Tracks prediction accuracy and adjusts consensus weights based on
    historical performance. Agents with higher IC scores receive higher
    weights in future consensus calculations.
    """

    def __init__(self, weights_path: Path = None):
        """
        Initialize the LearningEngine.

        Args:
            weights_path: Path to store learned weights.
                         Defaults to ~/.augur/learned_weights.json.
        """
        self.weights_path = (
            Path(weights_path) if weights_path is not None else _get_weights_path()
        )
        self._predictions: List[Dict[str, Any]] = []
        self._weights: Dict[str, float] = {}
        self._accuracy: Dict[str, Dict[str, Any]] = {}
        self._last_resolution: Optional[Dict[str, Any]] = None
        self._lock = threading.RLock()
        self._defer_saves = 0
        self._dropped: set = set()
        self._load_weights()

    def _load_weights(self):
        """Load persisted weights from disk."""
        if self.weights_path.exists():
            try:
                data = json.loads(self.weights_path.read_text(encoding="utf-8"))
                self._weights = data.get("weights", {})
                self._accuracy = data.get("accuracy", {})
                self._predictions = data.get("predictions", [])
                self._last_resolution = data.get("last_resolution")
                if data.get("schema", 1) < _SCHEMA_VERSION:
                    self._migrate_v1()
                self._dedupe_legacy_tickers()
            except (json.JSONDecodeError, OSError):
                self._weights = {}
                self._accuracy = {}
                self._predictions = []
                self._last_resolution = None

    def _dedupe_legacy_tickers(self) -> None:
        """Canonicalise prediction tickers and drop same-day duplicates
        (``_canonicalise_predictions``). A dropped duplicate that was already
        resolved had been counted in accuracy: its contribution is taken
        back out so the pair counts once."""
        self._predictions, dropped = _canonicalise_predictions(self._predictions)
        for pred, orig_key in dropped:
            self._dropped.add(orig_key)
            self._dropped.add(_prediction_key(pred))
            outcome = pred.get("outcome")
            acc = self._accuracy.get(pred.get("agent_id"))
            if outcome is None or not acc or acc.get("total", 0) <= 0:
                continue
            try:
                outcome = float(outcome)
            except (TypeError, ValueError):
                continue
            acc["total"] -= 1
            if _is_correct(pred.get("signal", "neutral"), outcome):
                acc["correct"] = max(0, acc.get("correct", 0) - 1)
            if acc.get("ic_count", 0) > 0:
                acc["ic_sum"] -= _ic_contribution(float(pred.get("score", 5.0)), outcome)
                acc["ic_count"] -= 1
        if dropped:
            logger.info("learning: %d duplicate prediction(s) from legacy bare tickers "
                        "ignored", len(dropped))
            if self._accuracy:
                self._recalculate_weights()

    def _migrate_v1(self) -> None:
        """Drop v1 outcomes: they applied one ticker-wide 30-day return to
        predictions made on different days, so neither the outcomes nor the
        accuracy/weights built from them are attributable. Pending
        predictions are kept and resolve correctly under v2."""
        kept = [p for p in self._predictions if p.get("outcome") is None]
        dropped = len(self._predictions) - len(kept)
        self._predictions = kept
        self._accuracy = {}
        self._weights = {}
        if dropped:
            logger.info("learning: discarded %d v1 outcomes (misattributed returns)", dropped)

    @property
    def outcomes_path(self) -> Path:
        """Append-only log of every resolved prediction (never pruned)."""
        return self.weights_path.with_name("prediction_outcomes.jsonl")

    def _append_outcome(self, pred: Dict[str, Any]) -> None:
        try:
            self.outcomes_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.outcomes_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(pred, ensure_ascii=False) + "\n")
        except OSError as exc:
            logger.warning("could not append prediction outcome: %s", exc)

    def _save_weights(self):
        """Persist learned weights to disk.

        Pending predictions (outcome is None) are never pruned — losing one
        here means it can never be resolved, since this file is the only
        copy once the process restarts. Resolved predictions are capped to
        the most recent 100 (kept for visibility/debugging, not reprocessed
        by anything that needs the full history).
        """
        self.weights_path.parent.mkdir(parents=True, exist_ok=True)
        with _file_lock(self.weights_path.with_name(self.weights_path.name + ".lock")):
            # The dashboard server and the cron job each hold their own engine.
            # Writing only our in-memory copy silently dropped predictions the
            # other process had saved since we loaded, so merge first.
            self._sync_predictions()
            pending = [p for p in self._predictions if p.get("outcome") is None]
            resolved = [p for p in self._predictions if p.get("outcome") is not None]
            data = {
                "weights": self._weights,
                "accuracy": self._accuracy,
                "predictions": pending + resolved[-100:],
                "last_resolution": self._last_resolution,
                "schema": _SCHEMA_VERSION,
                "updated_at": time.time(),
            }
            tmp = self.weights_path.with_name(self.weights_path.name + ".tmp")
            tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
            tmp.replace(self.weights_path)

    def _sync_predictions(self) -> None:
        """Merge what other processes saved, then apply same-day dedupe
        across all copies: another process may have replaced a same-day
        prediction we still hold (or we one it holds); the latest wins.
        Call with the file lock held."""
        self._merge_from_disk()
        self._predictions, dropped = _collapse_same_day(self._predictions)
        self._dropped.update(_prediction_key(p) for p in dropped)

    def _merge_from_disk(self) -> None:
        """Adopt predictions another process saved since we loaded: ones we
        have never seen, and outcomes it resolved that we still hold as
        pending. Predictions this engine replaced (same-day dedupe) stay
        dropped."""
        try:
            data = json.loads(self.weights_path.read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError, OSError):
            return
        if not isinstance(data, dict) or data.get("schema", 1) < _SCHEMA_VERSION:
            return
        ours = {_prediction_key(p): i for i, p in enumerate(self._predictions)}
        for p in data.get("predictions", []):
            if not isinstance(p, dict):
                continue
            k = _prediction_key(p)
            if k in self._dropped:
                continue
            # Same key space as _load_weights (legacy bare tickers canonical).
            canon = _canonical(p.get("ticker"))
            if canon and canon != p.get("ticker"):
                p = dict(p, ticker=canon)
                k = _prediction_key(p)
                if k in self._dropped:
                    continue
            i = ours.get(k)
            if i is None:
                self._predictions.append(p)
                ours[k] = len(self._predictions) - 1
            elif p.get("outcome") is not None and self._predictions[i].get("outcome") is None:
                self._predictions[i] = p

    def record_prediction(
        self,
        ticker: str,
        agent_id: str,
        signal: str,
        score: float,
        confidence: float,
        dedupe_day: bool = False,
    ):
        """
        Record an agent's prediction for future accuracy tracking.

        With *dedupe_day* the agent's earlier pending prediction for the same
        ticker and UTC day is replaced, so re-analysing a ticker several
        times a day records one judgment, not several.

        Args:
            ticker: Stock ticker.
            agent_id: The agent that made the prediction.
            signal: The signal (bullish/bearish/neutral).
            score: The score (0-10).
            confidence: Confidence level (0-1).
        """
        signal = (signal or "neutral").strip().lower()
        if signal not in ("bullish", "bearish", "neutral"):
            signal = "neutral"

        try:
            score = float(score)
        except (TypeError, ValueError):
            score = 5.0
        if isinstance(score, bool) or not math.isfinite(score):
            score = 5.0
        score = max(0.0, min(10.0, score))

        try:
            confidence = float(confidence)
        except (TypeError, ValueError):
            confidence = 0.5
        if isinstance(confidence, bool) or not math.isfinite(confidence):
            confidence = 0.5
        confidence = max(0.0, min(1.0, confidence))

        now = time.time()
        day = time.strftime("%Y-%m-%d", time.gmtime(now))
        with self._lock:
            if dedupe_day:
                kept = []
                for p in self._predictions:
                    if (
                        p.get("outcome") is None
                        and p.get("ticker") == ticker
                        and p.get("agent_id") == agent_id
                        and _prediction_day(p) == day
                    ):
                        self._dropped.add(_prediction_key(p))
                    else:
                        kept.append(p)
                self._predictions = kept
            self._predictions.append({
                "ticker": ticker,
                "agent_id": agent_id,
                "signal": signal,
                "score": score,
                "confidence": confidence,
                "timestamp": now,
                "date": day,
                "outcome": None,  # To be filled in later
                **({"dedupe_day": True} if dedupe_day else {}),
            })
            # Persist immediately. Previously this only happened inside
            # record_outcome(), so a prediction lived purely in memory until
            # an outcome resolved for it — meaning a process restart (dev
            # server reload, deploy, etc.) before that point lost it
            # permanently. Since outcomes only resolve 30+ days later, in
            # practice this meant predictions almost never survived long
            # enough to ever be resolved at all, which is the direct cause
            # of ~/.augur/learned_weights.json never existing in production
            # (docs/PROJECT_REVIEW_AND_ROADMAP_2026-07.md debt 3).
            if self._defer_saves == 0:
                self._save_weights()

    @contextmanager
    def batch(self):
        """Group several record_prediction() calls into one write.

        The weights file is rewritten on every prediction; recording 18
        agents one by one rewrote it 18 times, which made the file cost grow
        quadratically with history size.
        """
        with self._lock:
            self._defer_saves += 1
        try:
            yield self
        finally:
            with self._lock:
                self._defer_saves -= 1
                if self._defer_saves == 0:
                    self._save_weights()

    def resolve_from_prices(
        self,
        ticker: str,
        closes: List[Tuple[str, float]],
        horizon_days: int = 30,
        now: Optional[float] = None,
    ) -> int:
        """Resolve each pending prediction on *ticker* at its own horizon.

        *closes* is daily ``(YYYY-MM-DD, close)`` history (exchange-local
        dates). A prediction made on exchange-local day D resolves with the
        return from the first close on/after D to the first close on/after
        D + horizon_days. If it was made at or after that exchange's close
        (see ``_entry_reference``) both ends move to the first close strictly
        after D and D + horizon_days, so the entry is a close that had not
        printed yet. Predictions whose horizon has not passed, or that the
        history does not cover, stay pending — nothing ages out.

        This replaces applying one "latest 30-day return" to every pending
        prediction regardless of when it was made, which credited agents
        with returns from a window they never predicted.

        Returns the number of predictions resolved.
        """
        now = time.time() if now is None else now
        today = time.strftime("%Y-%m-%d", time.gmtime(now))
        series = sorted(
            (d[:10], float(c)) for d, c in closes
            if d and isinstance(c, (int, float)) and not isinstance(c, bool)
            and math.isfinite(float(c)) and float(c) > 0
        )
        if not series:
            return 0
        dates = [d for d, _ in series]
        last_date = dates[-1]
        resolved = 0
        with self._lock:
            # Never settle a copy another process has already replaced.
            with _file_lock(self.weights_path.with_name(self.weights_path.name + ".lock")):
                self._sync_predictions()
            for pred in self._predictions:
                if pred.get("ticker") != ticker or pred.get("outcome") is not None:
                    continue
                start_day, after_close = _entry_reference(pred)
                end_day = (
                    datetime.strptime(start_day, "%Y-%m-%d") + timedelta(days=horizon_days)
                ).strftime("%Y-%m-%d")
                # Compare calendar days, not seconds: a 09:00 cron must be able
                # to resolve a prediction recorded at 09:00:07 thirty days ago.
                if end_day > today or end_day > last_date:
                    continue  # history does not reach the horizon yet
                find = bisect_right if after_close else bisect_left
                i = find(dates, start_day)
                j = find(dates, end_day)
                if i >= len(series) or j >= len(series) or j <= i:
                    continue
                if series[j][0] > today:
                    continue  # exit close is not known yet
                if (_days_between(start_day, series[i][0]) > _MAX_BAR_GAP_DAYS
                        or _days_between(end_day, series[j][0]) > _MAX_BAR_GAP_DAYS):
                    continue  # history gap at the entry or exit: stay pending
                entry, exit_ = series[i][1], series[j][1]
                actual_return = (exit_ - entry) / entry
                pred["outcome"] = actual_return
                pred["entry_date"], pred["exit_date"] = series[i][0], series[j][0]
                was_correct = self._evaluate_prediction(pred, actual_return)
                self._update_accuracy(pred["agent_id"], was_correct, actual_return, pred["score"])
                self._append_outcome(pred)
                resolved += 1
            if resolved:
                self._recalculate_weights()
                self._save_weights()
        return resolved

    def record_outcome(
        self,
        ticker: str,
        actual_return: float,
        lookback_days: int = 30,
        min_age_days: Optional[int] = None,
    ):
        """
        Record the actual outcome for predictions and update accuracy.

        Args:
            ticker: Stock ticker.
            actual_return: The actual return (e.g., 0.05 for +5%).
            lookback_days: How far back to look for matching predictions (recent window).
            min_age_days: When set, only resolve predictions at least this many days old
                          (used by auto-outcome checks for stale predictions).
        """
        now = time.time()
        if not isinstance(actual_return, (int, float)) or isinstance(actual_return, bool):
            logger.debug("record_outcome ignored non-numeric return for %s", ticker)
            return
        if not math.isfinite(float(actual_return)):
            logger.debug("record_outcome ignored non-finite return for %s", ticker)
            return
        cutoff = now - (lookback_days * 86400)
        min_age_cutoff = now - (min_age_days * 86400) if min_age_days is not None else None
        updated = False

        with self._lock:
            for pred in self._predictions:
                if pred["ticker"] == ticker and pred["outcome"] is None:
                    ts = pred["timestamp"]
                    if min_age_cutoff is not None:
                        if ts > min_age_cutoff:
                            logger.debug(
                                "skipping prediction for %s from %s: not old enough (age=%.1fd < min_age=%dd)",
                                ticker, pred["agent_id"],
                                (now - ts) / 86400.0, min_age_days,
                            )
                            continue  # prediction not old enough yet
                        max_age_cutoff = now - ((lookback_days + min_age_days) * 86400)
                        if ts < max_age_cutoff:
                            logger.debug(
                                "skipping prediction for %s from %s: too stale (age=%.1fd > lookback+min_age=%dd)",
                                ticker, pred["agent_id"],
                                (now - ts) / 86400.0, lookback_days + min_age_days,
                            )
                            continue  # too stale to auto-resolve
                    elif ts < cutoff:
                        logger.debug(
                            "skipping prediction for %s from %s: outside lookback window (age=%.1fd > lookback=%dd)",
                            ticker, pred["agent_id"],
                            (now - ts) / 86400.0, lookback_days,
                        )
                        continue  # outside recent lookback window
                    pred["outcome"] = actual_return
                    was_correct = self._evaluate_prediction(pred, actual_return)
                    self._update_accuracy(pred["agent_id"], was_correct, actual_return, pred["score"])
                    updated = True

            if updated:
                self._recalculate_weights()
                self._save_weights()

    def _evaluate_prediction(self, prediction: Dict[str, Any], actual_return: float) -> bool:
        """Evaluate if a prediction was correct."""
        return _is_correct(prediction.get("signal", "neutral"), actual_return)

    def _update_accuracy(self, agent_id: str, was_correct: bool, actual_return: float, predicted_score: float):
        """Update accuracy tracking for an agent."""
        if agent_id not in self._accuracy:
            self._accuracy[agent_id] = {
                "correct": 0,
                "total": 0,
                "ic_sum": 0.0,
                "ic_count": 0,
            }

        acc = self._accuracy[agent_id]
        acc["total"] += 1
        if was_correct:
            acc["correct"] += 1
        acc["ic_sum"] += _ic_contribution(predicted_score, actual_return)
        acc["ic_count"] += 1

    def _recalculate_weights(self):
        """Recalculate weights based on accumulated accuracy data."""
        if not self._accuracy:
            return
        self._weights = _weights_from_accuracy(self._accuracy)

    def get_weights(self) -> Dict[str, float]:
        """Get current learned weights."""
        with self._lock:
            return self._weights.copy()

    def get_accuracy(self) -> Dict[str, Dict[str, Any]]:
        """Get accuracy data for all agents."""
        with self._lock:
            accuracy = dict(self._accuracy)
        result = {}
        for agent_id, acc in accuracy.items():
            result[agent_id] = {
                "accuracy_rate": acc["correct"] / acc["total"] if acc["total"] > 0 else 0.0,
                "total_predictions": acc["total"],
                "correct_predictions": acc["correct"],
                "ic": acc["ic_sum"] / acc["ic_count"] if acc["ic_count"] > 0 else 0.0,
            }
        return result

    def get_agent_weight(self, agent_id: str) -> Optional[float]:
        """Get the learned weight for a specific agent."""
        with self._lock:
            return self._weights.get(agent_id)

    def reset(self):
        """Reset all learned data."""
        with self._lock:
            self._predictions = []
            self._weights = {}
            self._accuracy = {}
            self._last_resolution = None
            self._dropped = set()
            if self.weights_path.exists():
                self.weights_path.unlink()

    @property
    def has_learned_weights(self) -> bool:
        """Check if there are meaningful learned weights (>=3 outcomes per agent)."""
        with self._lock:
            if not self._weights:
                return False
            return any(acc.get("total", 0) >= 3 for acc in self._accuracy.values())

    @property
    def pending_count(self) -> int:
        """Number of recorded predictions still awaiting outcome resolution."""
        with self._lock:
            return sum(1 for p in self._predictions if p["outcome"] is None)

    @property
    def prediction_count(self) -> int:
        """Get total number of recorded predictions."""
        with self._lock:
            return len(self._predictions)

    @property
    def last_resolution(self) -> Optional[Dict[str, Any]]:
        """Metadata from the most recent resolve_pending_outcomes() sweep:
        {"timestamp": float, "resolved": int, "failed": int}, or None if a
        sweep has never run."""
        with self._lock:
            return dict(self._last_resolution) if self._last_resolution else None

    def record_resolution_run(self, resolved: int, failed: int) -> None:
        """Record that an outcome-resolution sweep just ran, for dashboard
        visibility (see registry.resolve_pending_outcomes)."""
        with self._lock:
            self._last_resolution = {
                "timestamp": time.time(),
                "resolved": resolved,
                "failed": failed,
            }
            self._save_weights()

    def get_pending_tickers(self) -> List[str]:
        """Distinct tickers with at least one unresolved prediction, sorted
        for deterministic sweep order."""
        with self._lock:
            return sorted({p["ticker"] for p in self._predictions if p["outcome"] is None})


# ============ Pruning (v14.2: pre-v14 fund predictions) ============

def prune_tickers(
    tickers,
    weights_path: Optional[Path] = None,
    apply: bool = False,
) -> Dict[str, Any]:
    """Remove every learning record of ``tickers`` and take their resolved
    outcomes back out of the per-agent accuracy counters and weights.

    Written for funds analysed before v14 (v14+ never records fund
    predictions), whose outcomes were scored against company-rule readings
    and distort persona accuracy. Touches ``learned_weights.json`` and the
    ``prediction_outcomes.jsonl`` log next to it.

    Outcomes "on file" are the resolved predictions in the weights file plus
    the never-pruned outcome log, de-duplicated. For each agent with a fund
    outcome on file: if its counter covers no more outcomes than are on file,
    the counter is rebuilt from the non-fund ones; if it covers more (outcomes
    resolved before the log existed), the fund outcomes are subtracted.
    ``reconciled`` is False when some agent's counter did not match its
    outcomes on file (``mismatched_counters`` says which way); then the
    correction is the best the files allow, not exact.

    Dry run unless ``apply``. With ``apply`` both files are first copied to
    ``<name>.bak-<UTC timestamp>`` and then rewritten under the same lock
    the engine uses. A dashboard or cron process that already holds the
    records in memory writes them back on its next save: stop it first.
    """
    wanted = {str(t).strip().upper() for t in tickers if str(t).strip()}
    path = Path(weights_path) if weights_path is not None else _get_weights_path()
    log_path = path.with_name("prediction_outcomes.jsonl")
    report: Dict[str, Any] = {
        "weights_path": str(path), "outcomes_path": str(log_path),
        "tickers": sorted(wanted), "applied": False, "backups": [],
        "predictions_removed": 0, "pending_removed": 0, "log_lines_removed": 0,
        "outcomes_subtracted": 0, "by_ticker": {}, "accuracy_changes": {},
        "reconciled": True,
    }
    if not wanted or not (path.exists() or log_path.exists()):
        return report

    def _match(p: Any) -> bool:
        return isinstance(p, dict) and str(p.get("ticker") or "").upper() in wanted

    with _file_lock(path.with_name(path.name + ".lock")):
        try:
            data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        except (json.JSONDecodeError, OSError):
            data = {}
        if not isinstance(data, dict):
            data = {}
        preds = [p for p in data.get("predictions", []) if isinstance(p, dict)]

        log_lines: List[str] = []
        log_recs: List[Optional[Dict[str, Any]]] = []
        if log_path.exists():
            for line in log_path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                log_lines.append(line)
                try:
                    rec = json.loads(line)
                except json.JSONDecodeError:
                    rec = None
                log_recs.append(rec if isinstance(rec, dict) else None)

        def _resolved(p: Dict[str, Any]) -> bool:
            o = p.get("outcome")
            return (isinstance(o, (int, float)) and not isinstance(o, bool)
                    and math.isfinite(float(o)))

        # Every resolved outcome on file, de-duplicated (a resolved prediction
        # sits both in the weights file and in the log).
        on_file: Dict[Tuple[Any, Any, float], Dict[str, Any]] = {}
        for p in preds + [r for r in log_recs if r is not None]:
            if _resolved(p):
                on_file.setdefault(_prediction_key(p), p)

        removed_preds = [p for p in preds if _match(p)]
        kept_preds = [p for p in preds if not _match(p)]
        kept_lines = [ln for ln, r in zip(log_lines, log_recs) if not _match(r)]
        removed_outcomes = [p for p in on_file.values() if _match(p)]

        accuracy = {aid: dict(acc) for aid, acc in (data.get("accuracy") or {}).items()
                    if isinstance(acc, dict)}
        before = {aid: dict(acc) for aid, acc in accuracy.items()}

        # Accuracy counters are kept per process; only predictions and
        # outcomes merge across processes. So an agent's counter can be
        # larger than its outcomes on file (older outcomes, resolved before
        # the log existed) or smaller (another process resolved outcomes the
        # saving process never counted). Larger: subtract the fund outcomes
        # (the older ones cannot be inspected). Smaller or equal: the file is
        # the fuller record, so rebuild the counter from its non-fund outcomes
        # (equal makes both methods identical).
        by_agent: Dict[Any, List[Dict[str, Any]]] = {}
        for p in on_file.values():
            by_agent.setdefault(p.get("agent_id"), []).append(p)
        affected = sorted({p.get("agent_id") for p in removed_outcomes}, key=str)

        def _blank() -> Dict[str, Any]:
            return {"correct": 0, "total": 0, "ic_sum": 0.0, "ic_count": 0}

        def _add(acc: Dict[str, Any], p: Dict[str, Any], sign: int) -> None:
            ret = float(p["outcome"])
            score = float(p.get("score", 5.0) or 0.0)
            acc["total"] = max(0, int(acc.get("total", 0)) + sign)
            if _is_correct(p.get("signal"), ret):
                acc["correct"] = max(0, int(acc.get("correct", 0)) + sign)
            acc["correct"] = min(acc.get("correct", 0), acc["total"])
            acc["ic_sum"] = float(acc.get("ic_sum", 0.0)) + sign * _ic_contribution(score, ret)
            acc["ic_count"] = max(0, int(acc.get("ic_count", 0)) + sign)
            if acc["ic_count"] == 0:
                acc["ic_sum"] = 0.0

        mismatched: Dict[str, str] = {}
        methods: Dict[str, str] = {}
        for aid in affected:
            acc = accuracy.get(aid)
            if acc is None:
                continue
            outcomes = by_agent.get(aid, [])
            if int(acc.get("total", 0)) != len(outcomes):
                mismatched[str(aid)] = "more" if acc.get("total", 0) > len(outcomes) else "fewer"
            if int(acc.get("total", 0)) <= len(outcomes):
                rebuilt = _blank()
                for p in outcomes:
                    if not _match(p):
                        _add(rebuilt, p, +1)
                accuracy[aid] = rebuilt
                methods[str(aid)] = "rebuilt"
            else:
                for p in outcomes:
                    if _match(p):
                        _add(acc, p, -1)
                methods[str(aid)] = "subtracted"
        report["outcomes_subtracted"] = len(removed_outcomes)
        accuracy = {aid: acc for aid, acc in accuracy.items() if acc.get("total", 0) > 0}

        for p in removed_preds + removed_outcomes:
            t = str(p.get("ticker") or "").upper()
            report["by_ticker"][t] = report["by_ticker"].get(t, 0)
        for p in removed_preds:
            t = str(p.get("ticker") or "").upper()
            report["by_ticker"][t] += 1
        report["predictions_removed"] = len(removed_preds)
        report["pending_removed"] = sum(1 for p in removed_preds if not _resolved(p))
        report["log_lines_removed"] = len(log_lines) - len(kept_lines)
        for aid in sorted(set(before) | set(accuracy), key=str):
            b, a = before.get(aid, {}), accuracy.get(aid, {})
            if (b.get("correct"), b.get("total")) != (a.get("correct"), a.get("total")):
                report["accuracy_changes"][aid] = {
                    "before": f"{b.get('correct', 0)}/{b.get('total', 0)}",
                    "after": f"{a.get('correct', 0)}/{a.get('total', 0)}",
                    "method": methods.get(str(aid), ""),
                }
        # Did every affected counter match its outcomes on file before the prune?
        report["mismatched_counters"] = mismatched
        report["reconciled"] = not mismatched

        nothing = not removed_preds and not report["log_lines_removed"] and not removed_outcomes
        if not apply or nothing:
            return report

        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        import shutil
        for src in (path, log_path):
            if src.exists():
                dst = src.with_name(f"{src.name}.bak-{stamp}")
                shutil.copy2(src, dst)
                report["backups"].append(str(dst))

        data["predictions"] = kept_preds
        data["accuracy"] = accuracy
        data["weights"] = _weights_from_accuracy(accuracy)
        data["updated_at"] = time.time()
        data.setdefault("schema", _SCHEMA_VERSION)
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
        tmp.replace(path)
        if log_path.exists():
            tmp_log = log_path.with_name(log_path.name + ".tmp")
            tmp_log.write_text("".join(ln + "\n" for ln in kept_lines), encoding="utf-8")
            tmp_log.replace(log_path)
        report["applied"] = True
    return report
