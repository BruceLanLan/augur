# -*- coding: utf-8 -*-
"""augur.timemachine - v15 "Time Machine": today's rules on the data of a past day.

``timemachine(ticker, date)`` rebuilds the market context a day ``D`` from
data that was public on ``D`` (price bars up to ``D``, the latest 10-K filed
on or before ``D``), runs today's 18 persona rules and today's consensus
engine on it in a read-only *as-of* mode, and shows what happened afterwards
(calendar-month returns against a benchmark, or "pending" with the date the
figure becomes known).

It is not "what augur said on D": the rules and the default weights are
today's. Nothing is written (no learning record, outcome, history, position
sizing), no news sentiment or live sector lookup is used, and there is no
aggregate hit rate. See docs/TIME_MACHINE.md.

Price bases (kept apart on purpose):

* ``price_traded`` is the close actually traded on ``D``: yfinance's
  unadjusted close (which is split-adjusted) multiplied back by every split
  after ``D``. It is the price shown and the one passed to the SEC ratios.
* Technicals, 52-week fields and SMA200 come from the total-return adjusted
  bars, rebased so the bar of ``D`` equals ``price_traded``. A uniform rescale
  leaves RSI / ratios unchanged and puts SMAs in the same units as the price
  (no fake breakout from mixing raw and adjusted series).
* Returns after ``D`` use the adjusted closes (total return incl. dividends).
"""

from __future__ import annotations

import calendar
import logging
import math
import os
import threading
import time
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, field, fields as dc_fields
from datetime import date, datetime, timedelta
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from augur.i18n import resolve_lang, t as _t

logger = logging.getLogger(__name__)

SCHEMA = "augur.timemachine/1"

# Coverage codes (docs/TIME_MACHINE.md, design §5).
COVERAGE_FULL = "full"
COVERAGE_PARTIAL = "partial"
COVERAGE_FUND = "fund_technical"
COVERAGE_NO_PIT = "withheld_no_pit_fundamentals"
COVERAGE_FETCH_FAILED = "fetch_failed"
COVERAGE_NO_DATA = "withheld_no_data"
#: v15.1: an A-share / Hong Kong company. No free point-in-time filings
#: source exists, so only the bars known on D are read: the technical voters
#: (FUND_APPLICABLE_PERSONAS) vote and the company masters abstain with
#: reason ``no_pit_filings``.
COVERAGE_TECH_HALF = "technical_half_panel"
#: v15.1: a Hong Kong listing whose instrument type Yahoo did not report. An
#: HK ETF has no code rule (A-share ETFs do), so without the type it cannot
#: be told from a company: no reading rather than a stock half panel for a
#: fund.
COVERAGE_TYPE_UNKNOWN = "withheld_type_unknown"
#: Coverages that run the personas and the consensus.
READING_COVERAGES = (COVERAGE_FULL, COVERAGE_PARTIAL, COVERAGE_FUND, COVERAGE_TECH_HALF)
#: Coverages that carry no price at all (CLI exit code 3).
NO_PRICE_COVERAGES = (COVERAGE_FETCH_FAILED, COVERAGE_NO_DATA)

HORIZONS: Tuple[Tuple[str, int], ...] = (("1m", 1), ("3m", 3), ("6m", 6), ("12m", 12))

#: Calendar days of history before the earliest date (>= 252 bars for the
#: 52-week window, 200 for SMA200).
WARMUP_DAYS = 400
#: A latest bar older than this many days means the history stopped
#: (delisted / data gap): elapsed horizons are "no_data", not "pending".
HISTORY_STALE_DAYS = 10
#: Trailing bars for the average volume (~3 months, like the vendor figure).
AVG_VOLUME_BARS = 63

#: Exchange suffixes whose companies do not file 10-Ks with the SEC; no SEC
#: request is made for them.
_NON_SEC_SUFFIXES = (".SS", ".SZ", ".BJ", ".HK")

# ---- field availability ----------------------------------------------------

#: SEC annual-report fields (fetch_edgar_fundamentals).
SEC_FIELDS = ("pe", "pb", "roe", "gross_margins", "operating_margins", "revenue_growth",
              "earnings_growth", "debt_ratio", "market_cap")
#: Annual-report derived fields; a different basis from live (TTM), so "approx".
SEC_DERIVED_FIELDS = ("fcf", "current_ratio", "quick_ratio", "ps", "revenue", "roa")
#: A missing one of these makes a "partial" panel.
PARTIAL_KEY_FIELDS = ("pe", "market_cap", "roe", "gross_margins")
TECHNICAL_FIELDS = ("change_pct", "rsi", "macd", "macd_signal", "macd_histogram", "sma20",
                    "sma50", "atr", "volatility_20d", "stoch_k", "volume", "avg_volume")
#: From adjusted bars; the vendor's live figures use unadjusted ranges.
LONG_WINDOW_FIELDS = ("sma200", "price_vs_52w_high", "price_vs_52w_low",
                      "fifty_two_week_high", "fifty_two_week_low")
#: No free point-in-time source.
ALWAYS_MISSING_EQUITY = ("institutional_ownership", "insider_ownership", "short_interest",
                         "beta_1y", "max_drawdown", "business_summary")
ALWAYS_MISSING_FUND = ("etf", "beta_1y", "max_drawdown")  # "etf" = the ETF profile field

STATUS_AVAILABLE = "available"
STATUS_APPROX = "approx"
STATUS_MISSING = "missing"
STATUS_CURRENT_PROFILE = "current_profile"


class TimeMachineError(ValueError):
    """Bad input: ``code`` is ``invalid_ticker`` / ``invalid_date`` / ``future_date``."""

    def __init__(self, code: str, message: str, value: Any = ""):
        super().__init__(message)
        self.code = code
        self.value = str(value)

    def localized(self, lang: Any = None) -> str:
        return _t(f"timemachine.error_{self.code}", resolve_lang(lang), value=self.value)


def require_data_extra() -> None:
    """Raise ``TimeMachineError("missing_data_extra")`` when yfinance/pandas
    are not installed (the ``data`` extra). Called by the CLI and MCP entry
    points; without it every date read as "temporarily unavailable, retry"
    (v15.0.1)."""
    import importlib.util
    if any(importlib.util.find_spec(m) is None for m in ("yfinance", "pandas")):
        hint = "pip install 'augur-agents[data]'"
        raise TimeMachineError("missing_data_extra", f"missing the data extra: {hint}", hint)


# ---- small pure helpers ----------------------------------------------------

def add_months(d: date, months: int) -> date:
    """``d`` plus ``months`` calendar months, day clamped to the month's end
    (2024-01-31 + 1 month = 2024-02-29)."""
    m = d.month - 1 + months
    year, month = d.year + m // 12, m % 12 + 1
    day = min(d.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def parse_date(value: Any) -> date:
    """``YYYY-MM-DD`` -> date; ``TimeMachineError("invalid_date")`` otherwise."""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return datetime.strptime(str(value or "").strip(), "%Y-%m-%d").date()
    except ValueError:
        raise TimeMachineError("invalid_date", f"invalid date {value!r}: use YYYY-MM-DD",
                               value) from None


def is_non_sec_ticker(ticker: str) -> bool:
    """A-share / HK listings: no SEC filings, so no point-in-time fundamentals."""
    return str(ticker or "").upper().endswith(_NON_SEC_SUFFIXES)


#: v15.1: regime features passed for a non-US replay (A-shares, Hong Kong,
#: and any other non-US listing or index). The regime is US VIX / SPY: its
#: bar dated D closes hours after Asian and European markets (look-ahead) and
#: it does not describe those markets, so it is not used. Passing a dict (not
#: None) also keeps the consensus engine from fetching it. On the technical
#: path the regime never moves a score (equal weights; it only feeds the
#: reasoning note and position sizing, which a replay drops), so leaving it
#: out changes no number.
REGIME_NOT_APPLIED: Dict[str, Any] = {"regime": "", "regime_not_applied": True}


#: Index symbols (``^...``) the US VIX / SPY regime describes. Any other
#: index (^HSI, ^N225, ^GDAXI ...) is treated as non-US.
_US_INDEX_SYMBOLS = frozenset({
    "^GSPC", "^SPX", "^DJI", "^DJT", "^DJU", "^IXIC", "^NDX", "^RUT", "^NYA", "^OEX",
    "^SOX", "^VIX", "^W5000", "^MID", "^XAX", "^TNX", "^IRX", "^FVX", "^TYX",
    "^RUA", "^RUI", "^SP500TR", "^SP400", "^SP600", "^XMI", "^NDXT", "^BKX",
})
#: One-letter share-class suffixes some users type for US tickers (BRK.B);
#: any other ``.XX`` suffix is a Yahoo exchange suffix (.T, .DE, .L, .TO ...).
_US_CLASS_SUFFIXES = frozenset({"A", "B", "C"})
#: Hong Kong indices: the benchmark is the Tracker Fund / H-share ETF.
_HK_INDEX_BENCHMARKS = {"^HSI": "2800.HK", "^HSCE": "2828.HK"}


def is_us_listing(ticker: str) -> bool:
    """True for a US listing or US index (and crypto pairs, which trade
    around the clock and have always used the US regime); False for any
    exchange-suffixed or non-US index symbol (v15.1)."""
    t = str(ticker or "").upper()
    if t.startswith("^"):
        return t in _US_INDEX_SYMBOLS
    if "." in t:
        return t.rsplit(".", 1)[1] in _US_CLASS_SUFFIXES
    return True


def regime_applies(ticker: str) -> bool:
    """False for non-US listings (A-shares, Hong Kong, Tokyo, Frankfurt ...;
    funds and indices included): the US VIX / SPY regime is not used for
    them (v15.1)."""
    return is_us_listing(ticker)


def _daemon_submit(fn: Callable[..., Any], *args: Any) -> "Future[Any]":
    """Run ``fn(*args)`` on a daemon thread and return its Future: nothing
    joins the thread, so a caller that turns out not to need the result
    neither waits for it nor keeps the process alive at exit."""
    fut: "Future[Any]" = Future()

    def run() -> None:
        if not fut.set_running_or_notify_cancel():
            return
        try:
            fut.set_result(fn(*args))
        except BaseException as exc:  # noqa: BLE001 - handed to the caller
            fut.set_exception(exc)

    threading.Thread(target=run, name="augur-tm-sec", daemon=True).start()
    return fut


def _non_company_types() -> Any:
    from augur.etf import NON_COMPANY_ASSET_TYPES
    return NON_COMPANY_ASSET_TYPES


def _symbol_is_non_company(ticker: str) -> bool:
    """Index (``^GSPC``) or crypto pair (``BTC-USD``) by symbol alone: no SEC
    filings and no company profile to look up (v15)."""
    from augur.datasources.fund_profile import asset_type_for
    return asset_type_for(ticker) in ("index", "crypto")


def benchmark_for(ticker: str) -> str:
    """SPY for US listings, 510300.SS for A-shares, 2800.HK for Hong Kong
    (2828.HK for the H-share index ^HSCE). Other non-US listings keep SPY
    (no local benchmark is defined; the outcome table names it)."""
    t = str(ticker or "").upper()
    if t in _HK_INDEX_BENCHMARKS:
        return _HK_INDEX_BENCHMARKS[t]
    if t.endswith((".SS", ".SZ", ".BJ")):
        return "510300.SS"
    if t.endswith(".HK"):
        return "2800.HK"
    return "SPY"


def _finite(value: Any) -> Optional[float]:
    try:
        v = float(value)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def prepare_bars(rows: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Normalise raw download rows into the bars the time machine uses.

    Each input row: ``date``, ``open/high/low/close`` (yfinance unadjusted,
    i.e. split-adjusted only), ``adj_close`` (total-return adjusted),
    ``volume``, ``split`` (ratio on the split day, 0 otherwise). Output bars
    carry adjusted ``open/high/low/close`` (OHLC scaled by adj/close, what
    ``auto_adjust=True`` gives), ``traded_close`` (the close actually traded
    that day: split-adjusted close times every later split) and ``volume``.
    Rows without a usable close are dropped.
    """
    clean = []
    for r in rows:
        close = _finite(r.get("close"))
        if close is None or close <= 0 or not r.get("date"):
            continue
        clean.append(r)
    clean.sort(key=lambda r: str(r["date"]))
    out: List[Dict[str, Any]] = []
    for r in clean:
        close = float(r["close"])
        adj = _finite(r.get("adj_close"))
        ratio = adj / close if adj is not None and adj > 0 else 1.0
        bar = {"date": str(r["date"])[:10], "close": close * ratio,
               "volume": _finite(r.get("volume")) or 0.0,
               "split_close": close}
        for k in ("open", "high", "low"):
            v = _finite(r.get(k))
            bar[k] = v * ratio if v is not None and v > 0 else bar["close"]
        bar["_split"] = _finite(r.get("split")) or 0.0
        out.append(bar)
    cum = 1.0
    for bar in reversed(out):
        bar["traded_close"] = bar["split_close"] * cum
        # yfinance volumes are split-adjusted too; dividing by the later
        # splits gives the shares actually traded that day.
        bar["split_factor_after"] = cum
        if bar["_split"] > 0:
            cum *= bar["_split"]
    for bar in out:
        bar.pop("_split", None)
    return out


def index_on_or_before(bars: Sequence[Dict[str, Any]], day: str) -> Optional[int]:
    """Index of the last bar dated ``<= day`` (None when there is none)."""
    lo, hi, found = 0, len(bars) - 1, None
    while lo <= hi:
        mid = (lo + hi) // 2
        if bars[mid]["date"] <= day:
            found, lo = mid, mid + 1
        else:
            hi = mid - 1
    return found


def outcomes(bars: Sequence[Dict[str, Any]], idx: int,
             bench_bars: Optional[Sequence[Dict[str, Any]]] = None,
             benchmark: str = "SPY", self_benchmark: bool = False,
             today: Optional[date] = None, ticker: str = "") -> Dict[str, Any]:
    """Total returns (adjusted closes) from bar ``idx`` to D + 1/3/6/12
    calendar months, against ``benchmark``.

    The target day is ``as_of`` + n months; the bar used is the last one on
    or before it, for the stock and the benchmark alike. A target after the
    last available bar is ``{"status": "pending", "available_on": target}``,
    never 0 and never a partial return. ``excess`` is the simple difference;
    no hit / miss judgement is made.
    """
    as_of = bars[idx]["date"]
    last = bars[-1]["date"]
    base = bars[idx]["close"]
    today_d = today or date.today()
    today_s = today_d.isoformat()
    stale_before = (today_d - timedelta(days=HISTORY_STALE_DAYS)).isoformat()
    bench = list(bench_bars or [])
    b0 = index_on_or_before(bench, as_of) if bench else None
    horizons: Dict[str, Any] = {}
    for label, months in HORIZONS:
        target = add_months(parse_date(as_of), months).isoformat()
        if target > last:
            if target <= today_s and last < stale_before:
                # The price history stops well before today (delisted or a
                # data gap): the figure will not "reveal" later.
                horizons[label] = {"status": "no_data", "last_bar": last}
            else:
                horizons[label] = {"status": "pending", "available_on": target}
            continue
        j = index_on_or_before(bars, target)
        ret = bars[j]["close"] / base - 1.0
        entry: Dict[str, Any] = {"target_date": target, "bar_date": bars[j]["date"],
                                 "return": ret, "benchmark": None, "excess": None}
        if not self_benchmark and b0 is not None and bench and bench[-1]["date"] >= target:
            bj = index_on_or_before(bench, target)
            if bj is not None and bench[b0]["close"] > 0:
                b_ret = bench[bj]["close"] / bench[b0]["close"] - 1.0
                entry["benchmark"] = b_ret
                entry["excess"] = ret - b_ret
        horizons[label] = entry
    # v15: an index (^GSPC, 000001.SS) is a price index: its "adjusted"
    # closes carry no dividends, so its return is a price return.
    price_only = sorted({sym for sym in (ticker, None if self_benchmark else benchmark)
                         if sym and _is_index_symbol(sym)})
    return {
        "benchmark": None if self_benchmark else benchmark,
        "benchmark_unavailable": bool(not self_benchmark and b0 is None),
        "return_basis": (PRICE_RETURN_BASIS if ticker and _is_index_symbol(ticker)
                         else TOTAL_RETURN_BASIS),
        "benchmark_basis": (None if self_benchmark else
                            PRICE_RETURN_BASIS if _is_index_symbol(benchmark)
                            else TOTAL_RETURN_BASIS),
        "price_only": price_only,
        "horizons": horizons,
    }


TOTAL_RETURN_BASIS = "total return (adjusted closes)"
PRICE_RETURN_BASIS = "price return (index level, no dividends)"


def _is_index_symbol(symbol: str) -> bool:
    from augur.datasources.fund_profile import is_index_symbol
    return is_index_symbol(symbol)


# ---- data access (patch points for tests) ---------------------------------

def _download_bars(ticker: str, start: str, end: str) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Daily rows ``start``..``end`` (end exclusive) from yfinance, unadjusted
    with dividends/splits, plus the chart metadata (instrumentType, currency).
    Raises on a network/provider failure; an unknown ticker gives ``[]``."""
    from augur.data import _get_yfinance, quiet_yfinance_warnings

    yf = _get_yfinance()
    quiet_yfinance_warnings()
    stock = yf.Ticker(ticker)
    hist = stock.history(start=start, end=end, auto_adjust=False, actions=True,
                         raise_errors=False)
    try:
        meta = dict(stock.get_history_metadata() or {})
    except Exception:
        meta = {}
    rows: List[Dict[str, Any]] = []
    if hist is None or getattr(hist, "empty", True):
        return rows, meta
    for ts, row in hist.iterrows():
        rows.append({
            "date": ts.strftime("%Y-%m-%d"),
            "open": row.get("Open"), "high": row.get("High"), "low": row.get("Low"),
            "close": row.get("Close"), "adj_close": row.get("Adj Close"),
            "volume": row.get("Volume"), "split": row.get("Stock Splits", 0),
        })
    return rows, meta


def _fetch_profile(ticker: str) -> Dict[str, str]:
    """Today's static classification (sector / industry / quoteType). Not
    point-in-time; the result is labelled ``current_profile``."""
    from augur.data import _get_yfinance, quiet_yfinance_warnings

    yf = _get_yfinance()
    quiet_yfinance_warnings()
    info = yf.Ticker(ticker).info or {}
    return {"sector": str(info.get("sector") or ""), "industry": str(info.get("industry") or ""),
            "quote_type": str(info.get("quoteType") or ""),
            "name": str(info.get("longName") or info.get("shortName") or "")}


def _macro(day: str) -> Dict[str, Any]:
    """VIX/SPY regime as of ``day`` (cached per process; a failed fetch's
    fallback defaults are not cached)."""
    from augur.consensus.macro_features import fetch_macro_features

    now = time.time()
    with _CACHE_LOCK:
        hit = _MACRO_CACHE.get(day)
        if hit and now - hit[0] < _CACHE_TTL:
            return dict(hit[1])
    feats = fetch_macro_features(day)
    if not _macro_observed(feats) and not os.environ.get("AUGUR_SKIP_MACRO_FETCH"):
        # One retry: the first yfinance calls of a fresh process can fail
        # while several threads initialise its session at once.
        logger.info("time machine: macro fetch for %s unobserved, retrying once", day)
        feats = fetch_macro_features(day)
    if _macro_observed(feats):
        with _CACHE_LOCK:
            _MACRO_CACHE[day] = (now, dict(feats))
    return feats


def _macro_observed(feats: Dict[str, Any]) -> bool:
    """False for the fallback defaults (VIX 20 / SIDEWAYS on a failed fetch or
    under AUGUR_SKIP_MACRO_FETCH): those are not an observation."""
    from augur.consensus.macro_features import _DEFAULT_MACRO
    return bool(feats) and dict(feats) != dict(_DEFAULT_MACRO)


@dataclass
class SecStatus:
    """What SEC EDGAR can say about a ticker (independent of the date)."""

    status: str                      # "ok" | "not_filer" | "fetch_failed" | "non_sec" | "skipped"
    facts: Optional[Dict[str, Any]] = None


def _sec_status(ticker: str, proceed: Optional[Callable[[], bool]] = None) -> SecStatus:
    """Tell "no SEC filer" apart from "SEC unreachable" (fetch_edgar_fundamentals
    turns both into ``insufficient``).

    ``proceed`` (v15.0.1) is asked after the ticker map is loaded, before the
    companyfacts download: False (the price history says the symbol is a
    fund, whose reading never uses SEC data) stops there with ``skipped``.
    """
    if is_non_sec_ticker(ticker):
        return SecStatus("non_sec")
    try:
        from augur.consensus.edgar_fundamentals import _get_client
        client = _get_client()
        tmap = client._load_ticker_map()
        if not tmap:
            # The download failed (the client retries it after a short wait).
            return SecStatus("fetch_failed")
        if tmap.get(ticker.upper()) is None:
            # v15.1: a stale map is served at once; get_cik waits for the
            # refreshed one before calling a ticker "not a filer".
            get_cik = getattr(client, "get_cik", None)
            if not callable(get_cik) or get_cik(ticker) is None:
                return SecStatus("not_filer")
        if proceed is not None and not proceed():
            return SecStatus("skipped")
        facts = client.get_company_facts(ticker)
        if not facts or "facts" not in facts:
            return SecStatus("fetch_failed")
        return SecStatus("ok", facts)
    except Exception:
        logger.debug("SEC status lookup failed for %s", ticker, exc_info=True)
        return SecStatus("fetch_failed")


def _sec_filing(facts: Optional[Dict[str, Any]], as_of: str) -> Optional[Dict[str, str]]:
    """The 10-K fetch_edgar_fundamentals reads on ``as_of``: its fiscal
    period end and the first date it was filed."""
    if not facts:
        return None
    try:
        from augur.consensus.edgar_fundamentals import (
            _CONCEPT_TAGS, _annual_records, _available_periods,
        )
        fact_data = facts["facts"]
        records = (_annual_records(fact_data, _CONCEPT_TAGS["net_income"])
                   or _annual_records(fact_data, _CONCEPT_TAGS["revenue"]))
        periods = _available_periods(records, datetime.strptime(as_of, "%Y-%m-%d"))
        if not periods:
            return None
        end = periods[-1]
        filed = min(r["filed"] for r in records if r.get("end") == end)
        return {"period_end": end, "filed": filed, "form": "10-K"}
    except Exception:
        logger.debug("sec_filing lookup failed", exc_info=True)
        return None


# ---- in-process caches (a second date for the same ticker reuses them) ----

_CACHE_LOCK = threading.Lock()
_BARS_CACHE: Dict[str, Dict[str, Any]] = {}
_PROFILE_CACHE: Dict[str, Dict[str, str]] = {}
_SEC_CACHE: Dict[str, Tuple[float, str]] = {}
_MACRO_CACHE: Dict[str, Tuple[float, Dict[str, Any]]] = {}
_CACHE_TTL = 6 * 3600


def clear_caches() -> None:
    """Drop the in-process caches (tests)."""
    with _CACHE_LOCK:
        _BARS_CACHE.clear()
        _PROFILE_CACHE.clear()
        _SEC_CACHE.clear()
        _MACRO_CACHE.clear()


@dataclass
class PriceSeries:
    """Bars from ``start`` to the latest bar, or why there are none."""

    bars: List[Dict[str, Any]] = field(default_factory=list)
    instrument_type: str = ""
    currency: str = ""
    error: str = ""                  # "" | "fetch_failed"
    intraday_excluded: str = ""      # date of a dropped, still-trading session bar


def _now() -> float:
    return time.time()


def _epoch(value: Any) -> Optional[float]:
    """Seconds since the epoch from an int/float or a pandas/datetime value."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    ts = getattr(value, "timestamp", None)
    try:
        return float(ts()) if callable(ts) else None
    except Exception:
        return None


def _session_end(meta: Dict[str, Any]) -> Optional[float]:
    try:
        return _epoch(((meta.get("currentTradingPeriod") or {}).get("regular") or {}).get("end"))
    except AttributeError:
        return None


def session_in_progress(last_date: str, meta: Dict[str, Any], now: Optional[float] = None) -> bool:
    """True when the latest daily bar is a session still trading.

    During market hours Yahoo's daily history ends with today's partial bar,
    whose "close" is the last trade. ``currentTradingPeriod.regular`` in the
    chart metadata gives the current (or last) regular session: the bar is
    incomplete when it falls on that session's day and the session has not
    ended. Without that metadata the bar is kept.
    """
    try:
        regular = (meta.get("currentTradingPeriod") or {}).get("regular") or {}
    except AttributeError:
        return False
    start, end = _epoch(regular.get("start")), _epoch(regular.get("end"))
    if start is None or end is None:
        return False
    now = _now() if now is None else now
    if now >= end:
        return False
    tz_name = meta.get("exchangeTimezoneName") or regular.get("timezone") or "UTC"
    try:
        from zoneinfo import ZoneInfo
        session_day = datetime.fromtimestamp(start, ZoneInfo(str(tz_name))).date().isoformat()
    except Exception:
        return False
    return last_date == session_day


def load_series(ticker: str, start: str) -> PriceSeries:
    """Bars covering ``start``..today (cached per ticker per process)."""
    now = time.time()
    with _CACHE_LOCK:
        hit = _BARS_CACHE.get(ticker)
        if (hit and hit["start"] <= start and now - hit["ts"] < _CACHE_TTL
                and not (hit["session_end"] and _now() >= hit["session_end"])):
            # A series that left out a session still trading is refetched
            # once that session has closed, to pick up its close.
            return hit["series"]
    end = (date.today() + timedelta(days=1)).isoformat()
    rows, meta, error = [], {}, None
    for attempt in range(2):
        # One retry: yfinance occasionally answers empty or fails under
        # concurrent first requests; an unknown ticker costs one extra call.
        try:
            rows, meta = _download_bars(ticker, start, end)
            error = None
        except Exception as exc:
            error = exc
        if rows:
            break
    if error is not None:
        logger.warning("time machine: price history failed for %s: %s", ticker, error)
        return PriceSeries(error="fetch_failed")
    bars = prepare_bars(rows)
    excluded, session_end = "", None
    if bars and session_in_progress(bars[-1]["date"], meta):
        # Every price in the time machine is a close: a session still
        # trading is left out ("today" is then the previous close).
        excluded = bars.pop()["date"]
        session_end = _session_end(meta)
    series = PriceSeries(bars=bars,
                         instrument_type=str(meta.get("instrumentType") or ""),
                         currency=str(meta.get("currency") or ""),
                         intraday_excluded=excluded)
    with _CACHE_LOCK:
        _BARS_CACHE[ticker] = {"start": start, "ts": now, "series": series,
                               "session_end": session_end}
    return series


def load_profile(ticker: str) -> Dict[str, str]:
    with _CACHE_LOCK:
        hit = _PROFILE_CACHE.get(ticker)
    if hit is not None:
        return hit
    try:
        prof = _fetch_profile(ticker)
    except Exception:
        logger.debug("profile lookup failed for %s", ticker, exc_info=True)
        return {}
    with _CACHE_LOCK:
        _PROFILE_CACHE[ticker] = prof
    return prof


def load_sec_status(ticker: str, proceed: Optional[Callable[[], bool]] = None) -> SecStatus:
    """SEC status of ``ticker``. Only a "not a filer" answer is cached in
    process (with a TTL); companyfacts themselves stay in the EDGAR client's
    disk cache, so a long-lived server neither pins them in memory nor
    misses a newly filed 10-K."""
    now = time.time()
    with _CACHE_LOCK:
        hit = _SEC_CACHE.get(ticker)
    if hit is not None and now - hit[0] < _CACHE_TTL:
        return SecStatus(hit[1])
    st = _sec_status(ticker, proceed) if proceed is not None else _sec_status(ticker)
    if st.status in ("not_filer", "non_sec"):
        with _CACHE_LOCK:
            _SEC_CACHE[ticker] = (now, st.status)
    return st


# ---- context -----------------------------------------------------------------

@dataclass
class AsOfContext:
    """One replayed day."""

    ticker: str
    requested_date: str
    as_of: Optional[str]
    coverage: str
    ctx: Any = None                  # MarketContext (None when withheld)
    idx: Optional[int] = None        # bar index of as_of in ``bars``
    bars: List[Dict[str, Any]] = field(default_factory=list)
    price_traded: Optional[float] = None
    asset_type: str = "equity"
    field_availability: Dict[str, str] = field(default_factory=dict)
    missing_key_fields: List[str] = field(default_factory=list)
    sec_filing: Optional[Dict[str, str]] = None
    currency: str = ""
    sector: str = ""
    industry: str = ""


def _asset_type(ticker: str, instrument_type: str, profile: Dict[str, str]) -> str:
    from augur.datasources.fund_profile import asset_type_for
    return asset_type_for(ticker, instrument_type or profile.get("quote_type", ""))


def _rebased_window(bars: Sequence[Dict[str, Any]], idx: int) -> List[Dict[str, Any]]:
    """The last <= 252 bars up to ``idx``, rescaled so bar ``idx`` closes at
    its traded price (uniform factor: ratios unchanged)."""
    from augur.backtest import LONG_WINDOW_52W

    start = max(0, idx - LONG_WINDOW_52W + 1)
    factor = bars[idx]["traded_close"] / bars[idx]["close"] if bars[idx]["close"] > 0 else 1.0
    vol_factor = 1.0 / (bars[idx].get("split_factor_after") or 1.0)
    out = []
    for b in bars[start:idx + 1]:
        out.append({"date": b["date"], "open": b["open"] * factor, "high": b["high"] * factor,
                    "low": b["low"] * factor, "close": b["close"] * factor,
                    "volume": b["volume"] * vol_factor})
    return out


def _price_record(bars: Sequence[Dict[str, Any]], idx: int) -> Dict[str, Any]:
    """Price-derived context fields for bar ``idx`` from bars ``<= idx`` only."""
    from augur.backtest import (
        _change_pct_as_of, _long_window_fields, _range_volume_fields, _technicals_as_of,
    )

    window = _rebased_window(bars, idx)
    j = len(window) - 1
    rec: Dict[str, Any] = {"price": bars[idx]["traded_close"]}
    rec.update(_technicals_as_of(window, j))
    rec.update(_long_window_fields(window, j))
    rec.update(_change_pct_as_of(window, j))
    # Same helper as the backtest replay (v15).
    rec.update(_range_volume_fields(window, j))
    return rec


def _ctx_field_names() -> set:
    from augur.personas.base import MarketContext
    return {f.name for f in dc_fields(MarketContext)}


def build_context_as_of(ticker: str, requested: Any, *, series: PriceSeries,
                        sec: Optional[SecStatus] = None,
                        profile: Optional[Dict[str, str]] = None,
                        lang: Optional[str] = None) -> AsOfContext:
    """Point-in-time context of ``ticker`` on ``requested`` (or the last bar
    before it). Uses only bars ``<= as_of`` and the 10-K filed on or before
    it; ``series`` may extend past ``as_of`` (for the outcomes), which the
    context never reads."""
    from augur.personas.base import MarketContext

    req = parse_date(requested).isoformat()
    t = ticker.upper()
    if series.error:
        return AsOfContext(t, req, None, COVERAGE_FETCH_FAILED)
    bars = series.bars
    idx = index_on_or_before(bars, req) if bars else None
    if idx is None:
        return AsOfContext(t, req, None, COVERAGE_NO_DATA, bars=list(bars))
    as_of = bars[idx]["date"]
    profile = profile or {}
    asset_type = _asset_type(t, series.instrument_type, profile)
    out = AsOfContext(t, req, as_of, COVERAGE_FULL, idx=idx, bars=list(bars),
                      price_traded=bars[idx]["traded_close"], asset_type=asset_type,
                      currency=series.currency)
    rec = _price_record(bars, idx)
    avail: Dict[str, str] = {"price": STATUS_AVAILABLE}
    for k in TECHNICAL_FIELDS:
        avail[k] = STATUS_AVAILABLE if rec.get(k) is not None else STATUS_MISSING
    for k in LONG_WINDOW_FIELDS:
        avail[k] = STATUS_APPROX if k in rec else STATUS_MISSING

    # v15: indices and crypto have no company financials either; they take
    # the technical-only fund path (company masters abstain), like a live
    # analysis of the same asset.
    from augur.etf import NON_COMPANY_ASSET_TYPES
    fund = asset_type in NON_COMPANY_ASSET_TYPES
    if fund:
        out.coverage = COVERAGE_FUND
        rec["asset_type"] = asset_type
        for k in ALWAYS_MISSING_FUND:
            if k == "etf" and asset_type not in ("etf", "fund"):
                continue  # an index or crypto has no ETF profile to miss
            avail[k] = STATUS_MISSING
    elif (t.endswith(".HK") and not series.instrument_type
          and not profile.get("quote_type")):
        # v15.1: Yahoo did not say whether this HK listing is a fund or a
        # company (an HK ETF has no code rule). Withheld rather than read as
        # a stock half panel.
        out.coverage = COVERAGE_TYPE_UNKNOWN
    elif is_non_sec_ticker(t):
        # v15.1: A-share / HK company: technical half panel. The SEC fields
        # are listed as not visible; sector / industry are not fetched
        # (today's classification would leak into dalio's reading).
        out.coverage = COVERAGE_TECH_HALF
        for k in SEC_FIELDS + SEC_DERIVED_FIELDS + ALWAYS_MISSING_EQUITY + ("sector", "industry"):
            avail[k] = STATUS_MISSING
    else:
        sec = sec or SecStatus("non_sec")
        if sec.status in ("non_sec", "not_filer"):
            out.coverage = COVERAGE_NO_PIT
        elif sec.status != "ok":
            out.coverage = COVERAGE_FETCH_FAILED
        else:
            from augur.consensus.edgar_fundamentals import fetch_edgar_fundamentals
            # The traded close (not the dividend-adjusted one) for pe / pb / mcap.
            pit = fetch_edgar_fundamentals(t, as_of, price=out.price_traded)
            if not pit or pit.get("insufficient"):
                out.coverage = COVERAGE_NO_PIT
            else:
                out.sec_filing = _sec_filing(sec.facts, as_of)
                names = _ctx_field_names()
                for k in SEC_FIELDS + SEC_DERIVED_FIELDS:
                    v = pit.get(k)
                    ok = (k in names and not isinstance(v, bool)
                          and _finite(v) is not None and float(v) != 0.0)
                    if ok:
                        rec[k] = float(v)
                        avail[k] = STATUS_AVAILABLE if k in SEC_FIELDS else STATUS_APPROX
                    else:
                        # 0 stays in the context (None crashes most personas);
                        # the availability table says it is missing.
                        avail[k] = STATUS_MISSING
                for k in pit:
                    if (k not in rec and k in names and k not in avail
                            and _finite(pit.get(k)) is not None and not isinstance(pit[k], bool)):
                        rec[k] = float(pit[k])
                        avail[k] = STATUS_APPROX
                out.missing_key_fields = [k for k in PARTIAL_KEY_FIELDS
                                          if avail.get(k) == STATUS_MISSING]
                if out.missing_key_fields:
                    out.coverage = COVERAGE_PARTIAL
        if out.coverage in READING_COVERAGES:
            for k in ("sector", "industry"):
                if profile.get(k):
                    rec[k] = profile[k]
                    setattr(out, k, profile[k])
                    avail[k] = STATUS_CURRENT_PROFILE
                else:
                    avail[k] = STATUS_MISSING
            for k in ALWAYS_MISSING_EQUITY:
                avail[k] = STATUS_MISSING

    if out.coverage not in READING_COVERAGES:
        # Price and what happened afterwards only: no reading is built.
        out.field_availability = {"price": STATUS_AVAILABLE}
        return out

    names = _ctx_field_names()
    kw = {k: v for k, v in rec.items() if k in names and v is not None}
    kw["ticker"] = t
    kw["institutional_ownership"] = None
    kw["insider_ownership"] = None
    kw["lang"] = resolve_lang(lang)
    if series.currency:
        kw["currency"] = series.currency
    ctx = MarketContext(**kw)
    ctx.as_of_date = as_of
    ctx.field_availability = dict(avail)
    ctx.data_source = "replay"
    if out.coverage == COVERAGE_TECH_HALF:
        from augur.etf import TECHNICAL_HALF_PANEL
        ctx.reading_scope = TECHNICAL_HALF_PANEL
    out.ctx = ctx
    out.field_availability = avail
    return out


# ---- reading -------------------------------------------------------------

class _ReadRecorder:
    """Mixin recording which public attributes a persona reads."""

    def __getattribute__(self, name):
        if not name.startswith("_"):
            reads = object.__getattribute__(self, "__dict__").get("_tm_reads")
            if reads is not None:
                reads.add(name)
        return object.__getattribute__(self, name)


_RECORDER_CLASSES: Dict[type, type] = {}


def _recording_copy(ctx: Any) -> Any:
    cls = type(ctx)
    rec_cls = _RECORDER_CLASSES.get(cls)
    if rec_cls is None:
        rec_cls = type(f"_Recording{cls.__name__}", (_ReadRecorder, cls), {})
        _RECORDER_CLASSES[cls] = rec_cls
    copy = object.__new__(rec_cls)
    copy.__dict__.update(ctx.__dict__)
    copy.__dict__["_tm_reads"] = set()
    return copy


def _agents() -> list:
    from augur.registry import get_registry
    return get_registry().get_all()


def run_as_of(asof: AsOfContext, regime_features: Optional[Dict[str, Any]] = None
              ) -> Tuple[Dict[str, Dict[str, Any]], Any]:
    """Run every persona and the as-of consensus on ``asof.ctx``.

    Returns ``(personas, consensus_response)``. Each persona entry lists the
    fields it read that were missing on ``D`` (``fields_missing``).
    """
    from augur.consensus.engine import ConsensusEngine
    from augur.persona_names import localized_agent_name
    from augur.personas.base import AgentResponse, SignalType

    missing = {k for k, v in asof.field_availability.items() if v == STATUS_MISSING}
    results: Dict[str, Any] = {}
    personas: Dict[str, Dict[str, Any]] = {}
    for agent in sorted(_agents(), key=lambda a: a.agent_id):
        rc = _recording_copy(asof.ctx)
        try:
            resp = agent.analyze(rc)
        except Exception as exc:
            resp = AgentResponse(agent_id=agent.agent_id, agent_name=agent.name,
                                 signal=SignalType.ERROR, confidence=0, score=0,
                                 reasoning=f"Analysis failed: {str(exc).splitlines()[0][:200]}")
        reads = rc.__dict__.get("_tm_reads") or set()
        results[agent.agent_id] = resp
        meta = getattr(resp, "metadata", None) or {}
        applicable = not meta.get("not_applicable") and resp.signal != SignalType.ERROR
        fm = sorted(reads & missing)
        abstained = bool(meta.get("not_applicable"))
        personas[agent.agent_id] = {
            # v15: Chinese names in zh, like the other CLI / MCP surfaces.
            "name": localized_agent_name(
                agent.agent_id, asof.ctx.lang,
                agent.display_name(asof.ctx.lang) if hasattr(agent, "display_name") else agent.name),
            # v15.1: an abstention is not a neutral reading.
            "signal": "abstain" if abstained else resp.signal.value,
            "score": float(resp.score) if applicable else None,
            "confidence": float(resp.confidence) if applicable else None,
            "applicable": bool(applicable),
            "fields_missing": fm if applicable else [],
            "reading_incomplete": bool(applicable and set(fm) & set(SEC_FIELDS)),
            "abstain_reason": str(meta.get("reason") or "") if abstained else None,
            "abstain_text": abstain_label(meta.get("reason"), asof.ctx.lang) if abstained else None,
        }
    consensus = ConsensusEngine().compute(results, ticker=asof.ticker, date_str=asof.as_of,
                                          context=asof.ctx, as_of=True,
                                          regime_features=regime_features)
    return personas, consensus


def abstain_label(reason: Any, lang: Any = None) -> str:
    """Short label of a persona abstention (v15.1): "弃权：没有时点财报"
    for ``no_pit_filings``, "弃权：技术指标不足" for ``fund_data_missing``,
    "不适用" otherwise."""
    lang = resolve_lang(lang)
    if reason == "no_pit_filings":
        return _t("timemachine.abstain_no_pit", lang)
    if reason == "fund_data_missing":
        return _t("timemachine.abstain_data_missing", lang)
    return _t("timemachine.not_applicable", lang)


def _consensus_json(consensus: Any, regime_observed: bool,
                    regime_not_applied: bool = False) -> Dict[str, Any]:
    from augur.consensus_display import consensus_withheld, withheld_reason

    meta = getattr(consensus, "metadata", None) or {}
    withheld = consensus_withheld(consensus)
    weighting = meta.get("weighting") or {}
    regime = weighting.get("regime") or (meta.get("regime_features") or {}).get("regime")
    return {
        "signal": None if withheld else consensus.signal.value,
        "score": None if withheld else float(consensus.score),
        "confidence": None if withheld else float(consensus.confidence),
        "withheld": bool(withheld),
        "withheld_reason": withheld_reason(consensus) if withheld else None,
        "regime": regime if regime_observed and not regime_not_applied else None,
        # v15.1: A-share / HK: the US VIX / SPY regime is not used.
        "regime_not_applied": bool(regime_not_applied),
        "weights_basis": "default",
        "industry": weighting.get("industry"),
    }


@dataclass
class _Day:
    asof: AsOfContext
    personas: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    consensus: Optional[Dict[str, Any]] = None


def _read_day(asof: AsOfContext, macro_by_day: Dict[str, Dict[str, Any]]) -> _Day:
    day = _Day(asof)
    if asof.coverage not in READING_COVERAGES:
        return day
    if not regime_applies(asof.ticker):
        feats = dict(REGIME_NOT_APPLIED)
        personas, consensus = run_as_of(asof, regime_features=feats)
        day.personas = personas
        day.consensus = _consensus_json(consensus, False, regime_not_applied=True)
        return day
    feats = macro_by_day.get(asof.as_of)
    if feats is None:
        feats = _macro(asof.as_of)
    personas, consensus = run_as_of(asof, regime_features=feats)
    day.personas = personas
    day.consensus = _consensus_json(consensus, _macro_observed(feats))
    return day


def _day_json(day: _Day, lang: str) -> Dict[str, Any]:
    a = day.asof
    return {
        "requested_date": a.requested_date,
        "as_of": a.as_of,
        "coverage": a.coverage,
        "coverage_label": coverage_label(a.coverage, lang, a.missing_key_fields,
                                         asset_type=a.asset_type),
        "missing_key_fields": list(a.missing_key_fields),
        "price_traded": a.price_traded,
        "sec_filing": a.sec_filing,
        "sector": a.sector or None,
        "industry": a.industry or None,
        "field_availability": dict(a.field_availability),
        "consensus": day.consensus,
        "personas": day.personas,
    }


def weights_note(coverage: str, lang: Any = None) -> str:
    """Footnote on the consensus weights. v15.1: a technical reading (fund
    path or technical half panel) weights the applicable masters equally and
    uses no sector, so the equity note ("sector is today's") does not fit."""
    lang = resolve_lang(lang)
    if coverage in (COVERAGE_FUND, COVERAGE_TECH_HALF):
        return _t("timemachine.weights_note_technical", lang)
    return _t("timemachine.weights_note", lang)


def coverage_label(coverage: str, lang: Any = None, missing: Sequence[str] = (),
                   asset_type: str = "") -> str:
    lang = resolve_lang(lang)
    if coverage == COVERAGE_PARTIAL:
        return _t("timemachine.coverage_partial", lang, fields=", ".join(missing))
    if coverage == COVERAGE_FUND and asset_type in ("index", "crypto"):
        # Same coverage code (pages key on it); the label names the asset.
        return _t(f"timemachine.coverage_fund_technical_{asset_type}", lang)
    return _t(f"timemachine.coverage_{coverage}", lang)


def compare_days(base: Dict[str, Any], other: Dict[str, Any]) -> Dict[str, Any]:
    """Persona signal flips and score changes from ``base`` to ``other``."""
    flips, delta = [], {}
    for aid, p in sorted((base.get("personas") or {}).items()):
        q = (other.get("personas") or {}).get(aid)
        if not q or not p.get("applicable") or not q.get("applicable"):
            continue
        if p["signal"] != q["signal"]:
            flips.append({"agent": aid, "from": p["signal"], "to": q["signal"]})
        if p.get("score") is not None and q.get("score") is not None:
            delta[aid] = q["score"] - p["score"]
    return {"flips": flips, "score_delta": delta}


def timemachine(ticker: str, date_str: Any, compare: Any = None, *, benchmark: str = "",
                lang: Any = None) -> Dict[str, Any]:
    """The time-machine view of ``ticker`` on ``date_str`` (schema
    ``augur.timemachine/1``). ``compare`` defaults to the latest bar ("today",
    on the same point-in-time basis, never the live analysis).

    Raises ``TimeMachineError`` for a bad ticker or date, or a future date.
    """
    from augur import __version__
    from augur.data import _normalize_ticker
    # Import in this thread before the pool starts so the workers do not pay
    # (or race on) first imports. Since v15.0.1 augur, augur.personas,
    # augur.datasources and augur.consensus resolve exports lazily, so
    # concurrent first imports no longer raise _DeadlockError either way.
    import augur.consensus.edgar_fundamentals  # noqa: F401
    import augur.consensus.engine  # noqa: F401
    import augur.consensus.macro_features  # noqa: F401
    import augur.datasources.fund_profile  # noqa: F401
    try:
        import pandas  # noqa: F401
        import yfinance  # noqa: F401
    except ImportError:
        pass

    t0 = time.perf_counter()
    lang = resolve_lang(lang)
    try:
        t = _normalize_ticker(ticker)
    except ValueError as exc:
        raise TimeMachineError("invalid_ticker", str(exc), ticker) from None
    today = date.today()
    d = parse_date(date_str)
    if d > today:
        raise TimeMachineError("future_date", f"{d.isoformat()} is in the future", d.isoformat())
    c = parse_date(compare) if compare not in (None, "") else None
    if c is not None and c > today:
        raise TimeMachineError("future_date", f"{c.isoformat()} is in the future", c.isoformat())
    bench = (benchmark or "").strip().upper() or benchmark_for(t)
    try:
        bench = _normalize_ticker(bench)
    except ValueError as exc:
        raise TimeMachineError("invalid_ticker", str(exc), bench) from None

    start = (min(d, c or d) - timedelta(days=WARMUP_DAYS)).isoformat()
    timings: Dict[str, float] = {}
    us = not is_non_sec_ticker(t) and not _symbol_is_non_company(t)
    with ThreadPoolExecutor(max_workers=6) as pool:
        f_bars = pool.submit(load_series, t, start)

        def _company() -> bool:
            # v15.0.1: a fund's reading never uses SEC data, and SPY & co.
            # are not recognisable by symbol; the price history's
            # instrumentType (usually back before the ticker map) says so.
            # Skipping companyfacts/submissions saved ~6-9 s cold for SPY.
            sr = f_bars.result()
            return _asset_type(t, sr.instrument_type, {}) not in _non_company_types()

        # The ticker map download starts at once (it is the long pole for a
        # US company); companyfacts waits for the answer above. It runs on a
        # daemon thread so a fund's result (which never reads it) does not
        # wait for the ticker map, in a server or at CLI exit.
        f_sec = _daemon_submit(load_sec_status, t, _company) if us else None
        f_bench = pool.submit(load_series, bench, start) if bench != t else None
        f_prof = pool.submit(load_profile, t) if us else None
        series = f_bars.result()
        if us and _asset_type(t, series.instrument_type, {}) not in _non_company_types():
            # v15.1: the SEC ratios need Yahoo's split history, which
            # fetch_edgar_fundamentals used to download only after
            # companyfacts (serially, ~1 s cold). Start it now; it is cached
            # per process and on disk, so that later call reads the result.
            from augur.consensus.edgar_fundamentals import fetch_split_history
            pool.submit(fetch_split_history, t)
        # The regime is taken on each replayed bar's own date; fetched while
        # the (slower) SEC download is still running. v15.1: A-share / HK
        # listings get a reading (technical half panel, or the fund path)
        # but not the US VIX / SPY regime (REGIME_NOT_APPLIED).
        bars = series.bars
        days = []
        reading_possible = regime_applies(t)
        for req in (d.isoformat(), (c.isoformat() if c else None)):
            i = index_on_or_before(bars, req) if bars and req else None
            if i is not None:
                days.append(bars[i]["date"])
        if bars and c is None:
            days.append(bars[-1]["date"])
        if not reading_possible:
            days = []
        f_macro = {day: pool.submit(_macro, day) for day in dict.fromkeys(days)}
        bench_series = f_bench.result() if f_bench else series
        profile = f_prof.result() if f_prof else {}
        macro_by_day = {day: f.result() for day, f in f_macro.items()}
    is_fund = _asset_type(t, series.instrument_type, profile) in _non_company_types()
    sec = (f_sec.result() if f_sec and not is_fund else SecStatus("non_sec"))
    timings["fetch_s"] = time.perf_counter() - t0

    main_asof = build_context_as_of(t, d, series=series, sec=sec, profile=profile, lang=lang)
    main = _read_day(main_asof, macro_by_day)
    other_req = c or (date.fromisoformat(series.bars[-1]["date"]) if series.bars else today)
    other_asof = build_context_as_of(t, other_req, series=series, sec=sec, profile=profile,
                                     lang=lang)
    other = _read_day(other_asof, macro_by_day)
    timings["total_s"] = time.perf_counter() - t0

    out: Dict[str, Any] = {
        "schema": SCHEMA,
        "augur_version": __version__,
        "ticker": t,
        "lang": lang,
        "currency": series.currency or None,
        "asset_type": main_asof.asset_type,
        "price_basis": "unadjusted close on as_of",
        "rules_note": "today's rules applied to the data known on as_of",
        "rules_note_text": _t("timemachine.rules_note", lang),
        "weights_note": weights_note(main_asof.coverage, lang),
        # A session still trading is not a close and is left out of the bars.
        "intraday_excluded": series.intraday_excluded or None,
    }
    out.update(_day_json(main, lang))
    if main_asof.idx is not None and main_asof.coverage != COVERAGE_FETCH_FAILED:
        self_bench = bench == t
        if bench_series.error and not self_bench:
            bench_bars: List[Dict[str, Any]] = []
        else:
            bench_bars = bench_series.bars
        out["outcomes"] = outcomes(main_asof.bars, main_asof.idx, bench_bars, bench, self_bench,
                                   today=today, ticker=t)
    else:
        out["outcomes"] = None
    other_json = _day_json(other, lang)
    other_json["kind"] = "date" if c is not None else "today_pit"
    other_json.update(compare_days(out, other_json) if main.consensus and other.consensus
                      else {"flips": [], "score_delta": {}})
    out["compare"] = other_json
    out["timing"] = {k: round(v, 3) for k, v in timings.items()}
    return out


# ---- consensus over time (dashboard strip) -----------------------------------

STRIP_SCHEMA = "augur.timemachine.strip/1"
#: At most this many points; longer ranges are thinned to every n-th month.
STRIP_MAX_POINTS = 60
#: Trailing calendar days of VIX/SPY that fetch_macro_features reads per day.
_MACRO_WINDOW_DAYS = 95


def _download_macro_range(start: str, end: str) -> Tuple[List[str], List[float], List[float]]:
    """Aligned (dates, VIX closes, SPY closes) for ``start``..``end`` (end
    exclusive), with the same yfinance calls fetch_macro_features makes for
    one day. Raises on a provider failure."""
    from augur.data import _get_yfinance, quiet_yfinance_warnings

    yf = _get_yfinance()
    quiet_yfinance_warnings()
    vix = yf.Ticker("^VIX").history(start=start, end=end)
    spy = yf.Ticker("SPY").history(start=start, end=end)
    if vix is None or spy is None or len(vix) == 0 or len(spy) == 0:
        return [], [], []
    v = {ts.strftime("%Y-%m-%d"): float(c) for ts, c in vix["Close"].items()}
    sp = {ts.strftime("%Y-%m-%d"): float(c) for ts, c in spy["Close"].items()}
    dates = sorted(set(v) & set(sp))
    return dates, [v[d] for d in dates], [sp[d] for d in dates]


def macro_on(day: str, rng: Tuple[List[str], List[float], List[float]]) -> Optional[Dict[str, Any]]:
    """The regime fetch_macro_features(day) computes, from one range download:
    the same trailing window (``day + 1 - 95`` days .. ``day``) through
    classify_regime. None when the range has no bar in that window."""
    from augur.consensus.macro_features import classify_regime

    dates, vix, spy = rng
    end = (parse_date(day) + timedelta(days=1)).isoformat()
    start = (parse_date(end) - timedelta(days=_MACRO_WINDOW_DAYS)).isoformat()
    idx = [i for i, d in enumerate(dates) if start <= d < end]
    if not idx:
        return None
    lo, hi = idx[0], idx[-1] + 1
    return classify_regime(vix[lo:hi], spy[lo:hi], end_idx=hi - lo - 1)


def strip_points(bars: Sequence[Dict[str, Any]], start: str, end: str,
                 max_points: int = STRIP_MAX_POINTS) -> List[str]:
    """The first trading day on or after ``start``, then the first trading
    day of each later month up to ``end``; thinned to every n-th point when
    there are more than ``max_points``."""
    days, seen = [], set()
    for b in bars:
        d = b["date"]
        if d < start or d > end or d[:7] in seen:
            continue
        seen.add(d[:7])
        days.append(d)
    if len(days) > max_points:
        step = -(-len(days) // max_points)
        days = days[::step]
    return days


def timemachine_strip(ticker: str, start: Any, end: Any = None, *,
                      benchmark: str = "") -> Dict[str, Any]:
    """Consensus on ``start`` and the first trading day of each later month
    up to ``end`` (default: the latest close), plus the price line.

    Each point is the same replay as ``timemachine(ticker, that_day)``
    (same context, today's rules, default weights) with the VIX/SPY regime
    taken from one range download instead of one fetch per point. Only the
    consensus is returned: no outcomes, no hit/miss marks.

    ``benchmark`` (v15.1, CLI ``--strip --benchmark``): also return that
    symbol's split-adjusted closes over the same range (``benchmark_prices``),
    for reading the price line next to it. No excess return is computed.
    """
    from augur.data import _normalize_ticker
    import augur.consensus.edgar_fundamentals  # noqa: F401
    import augur.consensus.engine  # noqa: F401
    import augur.datasources.fund_profile  # noqa: F401

    t0 = time.perf_counter()
    try:
        t = _normalize_ticker(ticker)
    except ValueError as exc:
        raise TimeMachineError("invalid_ticker", str(exc), ticker) from None
    today = date.today()
    a = parse_date(start)
    b = parse_date(end) if end not in (None, "") else today
    if a > today or b > today:
        bad = a if a > today else b
        raise TimeMachineError("future_date", f"{bad.isoformat()} is in the future", bad.isoformat())
    if a > b:
        a, b = b, a
    bench = (benchmark or "").strip().upper()
    if bench:
        try:
            bench = _normalize_ticker(bench)
        except ValueError as exc:
            raise TimeMachineError("invalid_ticker", str(exc), bench) from None
    us = not is_non_sec_ticker(t) and not _symbol_is_non_company(t)
    series = load_series(t, (a - timedelta(days=WARMUP_DAYS)).isoformat())
    out: Dict[str, Any] = {"schema": STRIP_SCHEMA, "ticker": t, "from": a.isoformat(),
                           "to": b.isoformat(), "points": [], "prices": [],
                           "price_basis": "split-adjusted close",
                           "regime_unavailable": False,
                           # v15.1: A-share / HK: the US VIX / SPY regime is not used.
                           "regime_not_applied": not regime_applies(t),
                           "intraday_excluded": series.intraday_excluded or None}
    if bench:
        out["benchmark"] = bench
        out["benchmark_prices"] = []
    if series.error or not series.bars:
        out["error"] = "fetch_failed" if series.error else "no_data"
        return out
    bars = series.bars
    # A fund's reading never uses SEC data (v15.0.1: no companyfacts for SPY).
    company = us and _asset_type(t, series.instrument_type, {}) not in _non_company_types()
    sec = load_sec_status(t) if company else SecStatus("non_sec")
    profile = load_profile(t) if us else {}
    days = strip_points(bars, a.isoformat(), b.isoformat())
    rng: Tuple[List[str], List[float], List[float]] = ([], [], [])
    if days and regime_applies(t) and not os.environ.get("AUGUR_SKIP_MACRO_FETCH"):
        m_start = (parse_date(days[0]) + timedelta(days=1 - _MACRO_WINDOW_DAYS)).isoformat()
        m_end = (parse_date(days[-1]) + timedelta(days=1)).isoformat()
        try:
            rng = _download_macro_range(m_start, m_end)
        except Exception:
            logger.warning("time machine strip: VIX/SPY range download failed", exc_info=True)
    from augur.consensus.macro_features import _DEFAULT_MACRO
    for day in days:
        asof = build_context_as_of(t, day, series=series, sec=sec, profile=profile)
        point: Dict[str, Any] = {"date": day, "coverage": asof.coverage,
                                 "consensus_signal": None, "consensus_score": None,
                                 "withheld": True}
        if asof.coverage in READING_COVERAGES:
            feats = macro_on(day, rng) if regime_applies(t) else dict(REGIME_NOT_APPLIED)
            if feats is None:
                out["regime_unavailable"] = True
                feats = dict(_DEFAULT_MACRO)
            _, consensus = run_as_of(asof, regime_features=feats)
            cj = _consensus_json(consensus, True)
            point.update(consensus_signal=cj["signal"], consensus_score=cj["score"],
                         withheld=cj["withheld"])
        out["points"].append(point)
    lo, hi = a.isoformat(), b.isoformat()
    out["prices"] = [{"date": x["date"], "close": round(x["split_close"], 4)}
                     for x in bars if lo <= x["date"] <= hi]
    if bench:
        bseries = series if bench == t else load_series(bench, lo)
        if bseries.error:
            out["benchmark_error"] = "fetch_failed"
        out["benchmark_prices"] = [{"date": x["date"], "close": round(x["split_close"], 4)}
                                   for x in bseries.bars if lo <= x["date"] <= hi]
    out["timing"] = {"total_s": round(time.perf_counter() - t0, 3)}
    return out


# ---- text rendering (CLI and MCP) -------------------------------------------

def render_strip_text(result: Dict[str, Any], lang: Any = None) -> str:
    """``timemachine_strip`` as plain text (``augur timemachine --strip``)."""
    from augur.cli_format import format_table
    from augur.consensus_display import score_text

    lang = resolve_lang(lang)
    out = [_t("timemachine.strip_heading", lang, ticker=result.get("ticker", ""),
              start=result.get("from", ""), end=result.get("to", ""))]
    if result.get("error") or not result.get("points"):
        out.append(_t("timemachine.strip_no_data", lang))
        return "\n".join(out) + "\n"
    closes = {p["date"]: p["close"] for p in result.get("prices") or []}
    bench = result.get("benchmark")
    bcloses = {p["date"]: p["close"] for p in result.get("benchmark_prices") or []}
    rows = []
    for p in result["points"]:
        if p.get("withheld") or p.get("consensus_score") is None:
            sig, score = _t("timemachine.strip_withheld", lang), "--"
        else:
            sig = _signal_label(p.get("consensus_signal"), lang)
            score = score_text(p["consensus_score"], p.get("consensus_signal"))
        close = closes.get(p["date"])
        row = [p["date"], sig, score, "-" if close is None else f"{close:,.2f}"]
        if bench:
            bclose = bcloses.get(p["date"])
            row.append("-" if bclose is None else f"{bclose:,.2f}")
        rows.append(row)
    headers = [_t("timemachine.strip_col_date", lang), _t("timemachine.col_signal", lang),
               _t("timemachine.col_score", lang), _t("timemachine.strip_col_close", lang)]
    if bench:
        headers.append(_t("timemachine.strip_col_benchmark", lang, benchmark=bench))
    out.append(format_table(headers, rows))
    if bench and result.get("benchmark_error"):
        out.append(_t("timemachine.strip_benchmark_failed", lang, benchmark=bench))
    if result.get("regime_not_applied"):
        out.append(_t("timemachine.strip_regime_not_applied", lang))
    elif result.get("regime_unavailable"):
        out.append(_t("timemachine.strip_regime_unavailable", lang))
    out.append("")
    out.append(_t("timemachine.strip_note", lang))
    return "\n".join(out) + "\n"


def exit_code(result: Dict[str, Any]) -> int:
    """3 when there is no price for D (no data / fetch failed), else 0."""
    return 3 if result.get("coverage") in NO_PRICE_COVERAGES else 0


def _pct(v: Optional[float]) -> str:
    return "-" if v is None else f"{v * 100:+.1f}%"


def _signal_label(signal: Optional[str], lang: str) -> str:
    if not signal:
        return "-"
    return _t(f"timemachine.signal_{signal}", lang)


def _consensus_lines(cons: Optional[Dict[str, Any]], lang: str) -> List[str]:
    if not cons:
        return []
    if cons.get("withheld"):
        return [_t("timemachine.consensus_withheld", lang, reason=cons.get("withheld_reason") or "")]
    from augur.consensus_display import score_text
    lines = [_t("timemachine.consensus_line", lang, signal=_signal_label(cons["signal"], lang),
                score=score_text(cons["score"], cons.get("signal")),
                confidence=cons["confidence"] or 0.0)]
    if cons.get("regime_not_applied"):
        lines.append(_t("timemachine.regime_not_applied", lang))
    elif cons.get("regime"):
        from augur.i18n import has
        key = f"consensus.regime_{cons['regime']}"
        regime = _t(key, lang) if has(key, lang) else cons["regime"]
        lines.append(_t("timemachine.regime_line", lang, regime=regime))
    else:
        lines.append(_t("timemachine.regime_unavailable", lang))
    return lines


def render_text(result: Dict[str, Any], lang: Any = None) -> str:
    """The time-machine view as plain text (CLI default output, MCP tool)."""
    from augur.cli_format import format_table

    lang = resolve_lang(lang or result.get("lang"))
    out: List[str] = []
    t = result["ticker"]
    if result.get("as_of"):
        price = result.get("price_traded")
        price_s = f"{price:,.2f}" + (f" {result['currency']}" if result.get("currency") else "")
        out.append(_t("timemachine.headline", lang, ticker=t, as_of=result["as_of"], price=price_s))
        if result.get("intraday_excluded") and result["requested_date"] >= result["intraday_excluded"]:
            out.append(_t("timemachine.intraday_note", lang, date=result["intraday_excluded"]))
        elif result["requested_date"] != result["as_of"]:
            out.append(_t("timemachine.requested_note", lang, requested=result["requested_date"]))
    else:
        out.append(f"{t} @ {result['requested_date']}")
    out.append(result.get("coverage_label") or "")
    if result.get("sec_filing"):
        out.append(_t("timemachine.sec_filing", lang, **result["sec_filing"]))
    out.append("")

    personas = result.get("personas") or {}
    if result.get("consensus"):
        out.extend(_consensus_lines(result["consensus"], lang))
        fa = result.get("field_availability") or {}
        if fa.get("sector") == STATUS_CURRENT_PROFILE and result.get("sector"):
            out.append(_t("timemachine.sector_line", lang, sector=result["sector"]))
        out.append("")
        applicable = [a for a, p in personas.items() if p.get("applicable")]
        out.append(_t("timemachine.personas_heading", lang, n=len(applicable)))
        from augur.consensus_display import score_fixed
        rows = []
        for aid, p in sorted(personas.items()):
            if p.get("applicable"):
                score = score_fixed(p['score'])
                sig = _signal_label(p["signal"], lang)
                miss = ", ".join(p.get("fields_missing") or [])
                if p.get("reading_incomplete"):
                    miss = f"{_t('timemachine.reading_incomplete', lang)}: {miss}"
            else:
                score, miss = "-", ""
                sig = p.get("abstain_text") or _t("timemachine.not_applicable", lang)
            rows.append([p.get("name") or aid, sig, score, miss])
        out.append(format_table([_t("timemachine.col_master", lang), _t("timemachine.col_signal", lang),
                                 _t("timemachine.col_score", lang), _t("timemachine.col_missing", lang)],
                                rows))
        missing = [k for k, v in (result.get("field_availability") or {}).items()
                   if v == STATUS_MISSING]
        if missing:
            out.append("")
            out.append(_t("timemachine.missing_heading", lang) + ": " + ", ".join(missing))
    elif result.get("coverage") not in NO_PRICE_COVERAGES:
        out.append(_t("timemachine.no_reading", lang))

    oc = result.get("outcomes")
    if oc:
        out.append("")
        if oc.get("benchmark"):
            out.append(_t("timemachine.outcomes_heading", lang, benchmark=oc["benchmark"]))
        else:
            out.append(_t("timemachine.outcomes_heading_self", lang))
        if oc.get("price_only"):
            out.append(_t("timemachine.price_only_note", lang, symbols=", ".join(oc["price_only"])))
        rows = []
        for label, h in oc["horizons"].items():
            if h.get("status") == "pending":
                rows.append([label, _t("timemachine.pending", lang, date=h["available_on"]), "", ""])
            elif h.get("status") == "no_data":
                rows.append([label, _t("timemachine.history_ended", lang, date=h["last_bar"]), "", ""])
            else:
                rows.append([label, _pct(h["return"]), _pct(h.get("benchmark")), _pct(h.get("excess"))])
        out.append(format_table([_t("timemachine.col_horizon", lang), _t("timemachine.col_stock", lang),
                                 _t("timemachine.col_benchmark", lang), _t("timemachine.col_excess", lang)],
                                rows))
        if oc.get("benchmark_unavailable"):
            out.append(_t("timemachine.benchmark_unavailable", lang, benchmark=oc["benchmark"]))
        if oc.get("benchmark") == "510300.SS":
            out.append(_t("timemachine.cny_note", lang))

    cmp_ = result.get("compare") or {}
    if cmp_.get("as_of") and result.get("consensus"):
        out.append("")
        key = "timemachine.compare_today" if cmp_.get("kind") == "today_pit" else "timemachine.compare_date"
        out.append(_t(key, lang, as_of=cmp_["as_of"]))
        if result.get("intraday_excluded") and (cmp_.get("kind") == "today_pit" or (
                cmp_.get("requested_date") or "") >= result["intraday_excluded"]):
            out.append(_t("timemachine.intraday_note", lang, date=result["intraday_excluded"]))
        out.append(cmp_.get("coverage_label") or "")
        out.extend(_consensus_lines(cmp_.get("consensus"), lang)[:1])
        flips = cmp_.get("flips") or []
        if cmp_.get("consensus"):
            if flips:
                out.append(_t("timemachine.flips_heading", lang, n=len(flips)))
                for f in flips:
                    name = (personas.get(f["agent"]) or {}).get("name") or f["agent"]
                    out.append("  " + _t("timemachine.flip_line", lang, name=name,
                                         before=_signal_label(f["from"], lang),
                                         after=_signal_label(f["to"], lang),
                                         delta=(cmp_.get("score_delta") or {}).get(f["agent"], 0.0)))
            else:
                out.append(_t("timemachine.no_flips", lang))
        if cmp_.get("kind") == "today_pit":
            out.append(_t("timemachine.live_hint", lang, ticker=t))

    out.append("")
    if result.get("consensus"):
        out.append(result.get("weights_note") or weights_note(result.get("coverage", ""), lang))
    out.append(_t("timemachine.rules_note", lang))
    return "\n".join(out).rstrip() + "\n"
