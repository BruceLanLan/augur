# -*- coding: utf-8 -*-
"""
augur.history - Analysis history storage

Saves analysis results to ~/.augur/history/ as JSON files.
Each file is named {timestamp}_{ticker}.json.

Functions:
    save_analysis(ticker, result_dict) - Save an analysis result
    list_history(limit=50) - List recent history records
    get_history(history_id) - Get a specific record by ID
    clear_history() - Delete all history records
    delete_history(history_id) - Delete a specific record
"""

import json
import os
import threading
import time as _time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from augur.data_dir import get_data_dir

HISTORY_DIR = get_data_dir() / "history"

# Lock protecting file writes so concurrent requests don't corrupt history files
_write_lock = threading.Lock()

# Simple cache for count_history() to avoid re-globbing on every call
_count_cache_value: int = 0
_count_cache_time: float = 0.0
_COUNT_CACHE_TTL: float = 5.0  # seconds


def _invalidate_count_cache() -> None:
    """Force count_history() to refresh on next call."""
    global _count_cache_time
    _count_cache_time = 0.0


def _ensure_dir():
    """Ensure history directory exists."""
    HISTORY_DIR.mkdir(parents=True, exist_ok=True)


def _safe_ticker_label(ticker: str) -> str:
    """Return a filesystem-safe ticker label for history filenames."""
    label = (ticker or "").strip().upper()
    if not label or any(c in label for c in ('/', '\\', '..', '\0')):
        return "INVALID"
    if len(label) > 15:
        label = label[:15]
    return label


def save_analysis(ticker: str, result_dict: Dict[str, Any]) -> str:
    """Save an analysis result to history.

    Args:
        ticker: Stock ticker symbol.
        result_dict: Full analysis result dictionary.

    Returns:
        The history_id (filename without extension).
    """
    _ensure_dir()
    # One key per security (v14.5.2): "600519" and "600519.SS" are the same
    # record stream. Substring filters in list_history still find both.
    from augur.consensus_display import canonical_ticker
    safe_ticker = _safe_ticker_label(canonical_ticker(ticker))
    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S_%f")
    history_id = f"{timestamp}_{safe_ticker}"
    filepath = HISTORY_DIR / f"{history_id}.json"

    record = {
        "id": history_id,
        "ticker": safe_ticker,
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "result": result_dict,
    }

    # Atomic write: serialize to a temp file then rename to prevent concurrent
    # readers from seeing a half-written file.
    tmp_path = filepath.with_suffix(".json.tmp")
    with _write_lock:
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(record, f, ensure_ascii=False, indent=2)
        os.replace(tmp_path, filepath)

    _invalidate_count_cache()
    return history_id


def _load_summary(f: Path) -> Optional[Dict[str, Any]]:
    """Load a single history file and return its summary dict, or None on error."""
    try:
        with open(f, "r", encoding="utf-8") as fp:
            data = json.load(fp)
        consensus = data.get("result", {}).get("consensus", {}) or {}
        # v15: records saved before v14.5.2 may carry a bare "600519";
        # read them under the canonical key (the file is not rewritten).
        from augur.consensus_display import canonical_ticker
        summary = {
            "id": data.get("id", f.stem),
            "ticker": canonical_ticker(data.get("ticker", "")) or data.get("ticker", ""),
            "signal": consensus.get("signal", "unknown"),
            "score": consensus.get("score", 0),
            "timestamp": data.get("timestamp", ""),
        }
        # A withheld fund consensus is stored with a placeholder 5.0 score;
        # flag it so tables and charts do not show it as a neutral reading.
        # Records saved before v14.1 lost the flag: infer it at read time.
        from augur.consensus_display import consensus_withheld, infer_legacy_withheld
        if consensus_withheld(consensus):
            summary["consensus_withheld"] = True
        elif infer_legacy_withheld(data.get("result")):
            summary["consensus_withheld"] = True
            summary["withheld_inferred"] = True
        return summary
    except (json.JSONDecodeError, OSError):
        return None


def _ticker_matches(query: str, ticker: str) -> bool:
    """Substring match on the (canonical) ticker, or the same security:
    ``600519`` finds ``600519.SS`` and ``600519.SS`` finds old ``600519``
    records (their ticker is canonicalised on read)."""
    ticker = (ticker or "").upper()
    if query in ticker:
        return True
    from augur.consensus_display import canonical_ticker
    return canonical_ticker(query) == ticker


def list_history(
    limit: int = 50,
    page: Optional[int] = None,
    per_page: int = 20,
    ticker_filter: Optional[str] = None,
    signal_filter: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """List recent analysis history records with optional filtering.

    Args:
        limit: Maximum records (when page is None).
        page: 1-indexed page number for pagination.
        per_page: Records per page.
        ticker_filter: Case-insensitive substring match on ticker symbol.
        signal_filter: Exact match on signal value (bullish/neutral/bearish).

    Returns:
        List of summary dicts with id, ticker, signal, score, timestamp.
    """
    _ensure_dir()
    files = sorted(HISTORY_DIR.glob("*.json"), reverse=True)

    if ticker_filter or signal_filter:
        # Filtering: must scan all files first, then paginate
        tf = ticker_filter.upper() if ticker_filter else None
        sf = signal_filter.lower() if signal_filter else None
        all_records = []
        for f in files:
            rec = _load_summary(f)
            if rec is None:
                continue
            if tf and not _ticker_matches(tf, rec["ticker"]):
                continue
            if sf and (rec["signal"].lower() != sf or rec.get("consensus_withheld")):
                continue
            all_records.append(rec)
        if page is not None:
            start = (page - 1) * per_page
            return all_records[start:start + per_page]
        return all_records[:limit]

    if page is not None:
        start = (page - 1) * per_page
        target_files = files[start:start + per_page]
    else:
        target_files = files[:limit]

    records = []
    for f in target_files:
        rec = _load_summary(f)
        if rec is not None:
            records.append(rec)
    return records


def count_history(
    ticker_filter: Optional[str] = None,
    signal_filter: Optional[str] = None,
) -> int:
    """Count history records, optionally filtered.

    When no filters are provided, uses a 5-second TTL cache.
    Filtered counts always scan all files (no cache).

    Returns:
        Total number of matching history records.
    """
    global _count_cache_value, _count_cache_time
    if ticker_filter or signal_filter:
        _ensure_dir()
        tf = ticker_filter.upper() if ticker_filter else None
        sf = signal_filter.lower() if signal_filter else None
        count = 0
        for f in HISTORY_DIR.glob("*.json"):
            rec = _load_summary(f)
            if rec is None:
                continue
            if tf and not _ticker_matches(tf, rec["ticker"]):
                continue
            if sf and (rec["signal"].lower() != sf or rec.get("consensus_withheld")):
                continue
            count += 1
        return count

    now = _time.time()
    if (now - _count_cache_time) < _COUNT_CACHE_TTL:
        return _count_cache_value
    _ensure_dir()
    _count_cache_value = len(list(HISTORY_DIR.glob("*.json")))
    _count_cache_time = now
    return _count_cache_value


def get_history(history_id: str) -> Optional[Dict[str, Any]]:
    """Get a specific history record by ID.

    Args:
        history_id: The record ID (filename without .json).

    Returns:
        Full record dict, or None if not found.
    """
    # Path traversal protection: basic char check + resolved path validation
    if not history_id or any(c in history_id for c in ('/', '\\', '..', '\0')):
        return None

    _ensure_dir()
    filepath = (HISTORY_DIR / f"{history_id}.json").resolve()
    if not str(filepath).startswith(str(HISTORY_DIR.resolve())):
        return None

    if not filepath.exists():
        return None

    try:
        with open(filepath, "r", encoding="utf-8") as f:
            record = json.load(f)
    except (json.JSONDecodeError, OSError):
        return None
    _mark_legacy_withheld(record)
    return record


def _mark_legacy_withheld(record: Any) -> None:
    """Flag a pre-v14.1 withheld consensus in a loaded record (in memory only;
    the file is not rewritten). See ``infer_legacy_withheld``."""
    from augur.consensus_display import LEGACY_WITHHELD_REASON, infer_legacy_withheld
    result = record.get("result") if isinstance(record, dict) else None
    if not infer_legacy_withheld(result):
        return
    consensus = result["consensus"]
    consensus["consensus_withheld"] = True
    consensus["withheld_inferred"] = True
    consensus.setdefault("withheld_reason", LEGACY_WITHHELD_REASON)


def clear_history() -> int:
    """Delete all history records.

    Returns:
        Number of records deleted.
    """
    _ensure_dir()
    files = list(HISTORY_DIR.glob("*.json"))
    count = 0
    for f in files:
        try:
            f.unlink()
            count += 1
        except OSError:
            continue
    _invalidate_count_cache()
    return count


def delete_history(history_id: str) -> bool:
    """Delete a specific history record.

    Args:
        history_id: The record ID (filename without .json).

    Returns:
        True if deleted, False if not found.
    """
    # Path traversal protection: basic char check + resolved path validation
    if not history_id or any(c in history_id for c in ('/', '\\', '..', '\0')):
        return False

    _ensure_dir()
    filepath = (HISTORY_DIR / f"{history_id}.json").resolve()
    if not str(filepath).startswith(str(HISTORY_DIR.resolve())):
        return False

    if not filepath.exists():
        return False

    try:
        filepath.unlink()
        _invalidate_count_cache()
        return True
    except OSError:
        return False
