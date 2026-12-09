# -*- coding: utf-8 -*-
"""
augur.datasources.cn_fund_nav_history - A-share ETF NAV history (v14.2)

Eastmoney's fund F10 endpoint returns dated unit NAVs, newest first, as long
as a ``Referer`` header is sent (without it the body is
``{"Data": "", "ErrCode": -999, ...}``)::

    GET https://api.fund.eastmoney.com/f10/lsjz?fundCode=510300&pageIndex=1&pageSize=20
    {"Data": {"LSJZList": [{"FSRQ": "2026-12-08", "DWJZ": "4.0896",
                            "LJJZ": "1.8435", "JZZZL": "0.49",
                            "FHSP": "", "FHFCZ": "", "NAVTYPE": "1", ...}, ...]},
     "ErrCode": 0, "TotalCount": 3548, ...}

``FSRQ`` is the NAV date, ``DWJZ`` the unit NAV in CNY per share, ``FHSP`` /
``FHFCZ`` describe a cash distribution or split on that date. The server caps
``pageSize`` at 20, so a 60-day window needs three pages.

Not an official API: any failure (network, HTTP status, format change)
returns what could be read so far, falling back to the on-disk cache (also
when it is stale) and finally to ``[]``.
"""

from __future__ import annotations

import json
import logging
import re
import time
from typing import Any, Dict, List, Optional

from augur.datasources.base import safe_num
from augur.datasources.fund_profile import cn_etf_code

logger = logging.getLogger(__name__)

EASTMONEY_URL = "https://api.fund.eastmoney.com/f10/lsjz"
EASTMONEY_HEADERS = {
    "Referer": "https://fundf10.eastmoney.com/",
    "User-Agent": "Mozilla/5.0",
}
PAGE_SIZE = 20                 # server-side cap
TIMEOUT_SECONDS = 5.0
CACHE_TTL_SECONDS = 6 * 3600   # NAVs are published once per trading day
DEFAULT_DAYS = 60

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def parse_lsjz_page(payload: Any) -> List[Dict[str, Any]]:
    """Rows of one ``lsjz`` response: ``[{"date", "nav", "event"}]``, newest first.

    ``event`` is True when the row carries a distribution or split
    (``FHSP`` / ``FHFCZ`` non-empty), ``split`` when it is a share conversion
    or split. Malformed rows are skipped; a response
    without a ``Data.LSJZList`` list yields ``[]``.
    """
    data = payload.get("Data") if isinstance(payload, dict) else None
    rows = data.get("LSJZList") if isinstance(data, dict) else None
    if not isinstance(rows, list):
        return []
    out: List[Dict[str, Any]] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        date = str(row.get("FSRQ") or "").strip()
        nav = safe_num(row.get("DWJZ"))
        if not _DATE_RE.match(date) or nav <= 0:
            continue
        note = str(row.get("FHSP") or "").strip()
        event = bool(note or str(row.get("FHFCZ") or "").strip())
        # Share conversions ("折算") / splits ("拆分") change the per-share NAV.
        split = "折算" in note or "拆分" in note
        out.append({"date": date, "nav": nav, "event": event, "split": split})
    return out


def _http_get_json(params: Dict[str, Any]) -> Any:
    import httpx

    resp = httpx.get(EASTMONEY_URL, params=params, headers=EASTMONEY_HEADERS,
                     timeout=TIMEOUT_SECONDS)
    resp.raise_for_status()
    return resp.json()


def _cache_path(code: str):
    from augur.data_dir import get_data_dir

    return get_data_dir() / "fund_nav_cache" / f"{code}.json"


def _read_cache(code: str) -> Optional[Dict[str, Any]]:
    try:
        with open(_cache_path(code), encoding="utf-8") as fh:
            blob = json.load(fh)
    except (OSError, ValueError):
        return None
    if not isinstance(blob, dict) or not isinstance(blob.get("rows"), list):
        return None
    return blob


def _write_cache(code: str, days: int, rows: List[Dict[str, Any]]) -> None:
    try:
        path = _cache_path(code)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"fetched_at": time.time(), "days": days, "rows": rows}),
                       encoding="utf-8")
        tmp.replace(path)
    except OSError as exc:
        logger.debug("NAV history cache write failed for %s: %s", code, exc)


def fetch_cn_nav_history(ticker: str, days: int = DEFAULT_DAYS) -> List[Dict[str, Any]]:
    """Up to ``days`` dated unit NAVs for an A-share ETF, oldest first.

    Each row is ``{"date": "YYYY-MM-DD", "nav": float, "event": bool, "split": bool}``.
    Returns ``[]`` for non A-share-ETF tickers and when nothing could be read.
    A fresh cache (< 6 h) is served without a request; on a failed request a
    stale cache is used instead.
    """
    code = cn_etf_code(ticker)
    if not code or days <= 0:
        return []
    cached = _read_cache(code)
    if (cached and cached.get("days", 0) >= days
            and time.time() - float(cached.get("fetched_at", 0) or 0) < CACHE_TTL_SECONDS):
        return list(cached["rows"])[-days:]

    rows: List[Dict[str, Any]] = []
    pages = (days + PAGE_SIZE - 1) // PAGE_SIZE
    failed = False
    for page in range(1, pages + 1):
        try:
            payload = _http_get_json({"fundCode": code, "pageIndex": page, "pageSize": PAGE_SIZE})
        except Exception as exc:
            logger.info("Eastmoney NAV history failed for %s (page %d): %s", ticker, page, exc)
            failed = True
            break
        got = parse_lsjz_page(payload)
        rows.extend(got)
        if len(got) < PAGE_SIZE:
            break

    seen = set()
    unique = []
    for row in rows:  # pages can overlap when a new NAV lands mid-fetch
        if row["date"] not in seen:
            seen.add(row["date"])
            unique.append(row)
    unique.sort(key=lambda r: r["date"])
    unique = unique[-days:]

    if failed or not unique:
        if cached and len(cached["rows"]) >= len(unique):
            return list(cached["rows"])[-days:]
        return unique
    _write_cache(code, days, unique)
    return unique
