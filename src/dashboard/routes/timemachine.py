"""Time machine dashboard page (``/timemachine``) and its consensus strip.

The single-day JSON is served by ``routes/timemachine_api.py``; this module
adds the page and ``GET /api/timemachine/{ticker}/strip`` (consensus on the
first trading day of each month, for the strip under the price chart).
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse

from dashboard.deps import _check_rate_limit, request_lang, templates

router = APIRouter()

from dashboard.routes.timemachine_api import _DATE_RE, _TICKER_RE, tm_error


@router.get("/timemachine", response_class=HTMLResponse, summary="Time machine page")
async def timemachine_page(request: Request):
    return templates.TemplateResponse(request=request, name="timemachine.html", context={
        "title": "Time machine",
        "ui_lang": request_lang(request),
    })


@router.get("/api/timemachine/{ticker}/strip")
def get_timemachine_strip(request: Request, ticker: str,
                          start: str = Query("", alias="from"),
                          end: str = Query("", alias="to"),
                          benchmark: str = Query("")) -> Any:
    """Consensus over time (schema augur.timemachine.strip/1): today's rules
    on ``from`` and the first trading day of each later month up to ``to``
    (default: the latest close), at most 60 points, plus the price line.
    Read-only; no outcomes or hit/miss marks."""
    from augur.timemachine import TimeMachineError, timemachine_strip

    lang = request_lang(request)
    if not _TICKER_RE.match(ticker):
        return tm_error(400, "invalid_ticker", ticker, lang)
    if not start:
        return tm_error(400, "invalid_date", start, lang)
    for value in (start, end):
        if value and not _DATE_RE.match(value):
            return tm_error(400, "invalid_date", value, lang)
    if benchmark and not _TICKER_RE.match(benchmark):
        return tm_error(400, "invalid_ticker", benchmark, lang)
    if not _check_rate_limit(ticker):
        return tm_error(429, "rate_limited", ticker, lang)
    try:
        result = timemachine_strip(ticker, start, end or None, benchmark=benchmark)
    except TimeMachineError as exc:
        return tm_error(400, exc.code, exc.value, lang)
    return JSONResponse(content=result)
