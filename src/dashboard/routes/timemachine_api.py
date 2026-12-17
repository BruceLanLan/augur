"""Time machine REST endpoint (v15): JSON wrapper around augur.timemachine.

The page (``/timemachine``) is built on this endpoint separately; this
module only serves the ``augur.timemachine/1`` JSON.
"""
from __future__ import annotations

import re
from typing import Any

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from dashboard.deps import _check_rate_limit

router = APIRouter()

# v15: index symbols (^GSPC) are accepted, like the CLI and the analysis API.
_TICKER_RE = re.compile(r"^\^?[A-Za-z0-9.\-]{1,15}$")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def tm_error(status: int, code: str, value: Any = "", lang: Any = None) -> JSONResponse:
    """The one error body of the time-machine endpoints (v15):
    ``{"error": <code>, "detail": <localized text>}``."""
    from augur.timemachine import TimeMachineError
    return JSONResponse(status_code=status, content={
        "error": code, "detail": TimeMachineError(code, code, value).localized(lang)})


@router.get("/api/timemachine/{ticker}")
def get_timemachine(ticker: str, date: str = "", compare: str = "", benchmark: str = "",
                    lang: str = "") -> Any:
    """Today's rules applied to the data known on ``date`` (schema
    augur.timemachine/1). Sync ``def``: it blocks on yfinance / SEC fetches,
    so FastAPI runs it in the threadpool. Read-only: nothing is recorded."""
    from augur.timemachine import TimeMachineError, timemachine

    lang = lang or None
    for value in (ticker, benchmark):
        if value and not _TICKER_RE.match(value):
            return tm_error(400, "invalid_ticker", value, lang)
    for value in (date, compare):
        if value and not _DATE_RE.match(value):
            return tm_error(400, "invalid_date", value, lang)
    if not date:
        return tm_error(400, "invalid_date", date, lang)
    if not _check_rate_limit(ticker):
        return tm_error(429, "rate_limited", ticker, lang)
    from augur.timemachine import require_data_extra
    try:
        require_data_extra()
    except TimeMachineError as exc:  # yfinance / pandas not installed
        return tm_error(503, exc.code, exc.value, lang)
    try:
        result = timemachine(ticker, date, compare or None, benchmark=benchmark, lang=lang)
    except TimeMachineError as exc:
        return tm_error(400, exc.code, exc.value, lang)
    return JSONResponse(content=result)
