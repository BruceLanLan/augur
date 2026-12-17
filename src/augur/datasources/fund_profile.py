# -*- coding: utf-8 -*-
"""
augur.datasources.fund_profile - ETF / fund detection and profile building (v14)

Fills ``MarketContext.etf`` with the keys defined in ``augur.etf``. Kept apart
from the yfinance provider so the A-share suffix rule can also be applied to
contexts built by other providers (stooq etc.).

Detection
---------
* yfinance ``quoteType`` ``ETF`` / ``MUTUALFUND`` -> ``"etf"``.
* ``^`` symbols, ``000xxx.SS`` / ``399xxx.SZ`` and ``quoteType`` ``INDEX``
  -> ``"index"`` (v15; routed down the same fund path).
* yfinance reports A-share ETFs as ``EQUITY``, so a suffix + prefix fallback
  applies: ``.SS`` codes starting 51 / 56 / 58, ``.SZ`` codes starting 15.
  The suffix is required; a bare ``510300`` is not classified.

Premium / discount
------------------
yfinance's ``navPrice`` is the previous session's NAV and comes without a
date. Comparing it with today's price mixes two days (SPY: -0.25% raw vs
-0.04% aligned), so the premium uses the close of the bar *before* the
latest bar, ``nav_date`` is that bar's date and ``nav_date_inferred=True``.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

from augur.datasources.base import safe_num

logger = logging.getLogger(__name__)

FUND_QUOTE_TYPES = frozenset({"ETF", "MUTUALFUND"})
CRYPTO_QUOTE_TYPES = frozenset({"CRYPTOCURRENCY"})
#: Yahoo crypto pairs (BTC-USD, ETH-USDT); no equity ticker uses these suffixes.
_CRYPTO_RE = re.compile(r"^[A-Z0-9]{2,15}-(?:USD|USDT|USDC)$")

_CN_ETF_RE = re.compile(r"^(?:(5[168]\d{4})\.SS|(15\d{4})\.SZ)$")


def cn_etf_code(ticker: str) -> str:
    """Six-digit fund code for an A-share ETF ticker, else ``""``."""
    m = _CN_ETF_RE.match((ticker or "").strip().upper())
    if not m:
        return ""
    return m.group(1) or m.group(2)


# Mainland index codes (v15). On the Shanghai exchange every 000xxx code is
# an index (000001.SS Shanghai Composite, 000300.SS CSI 300, 000016.SS SSE 50,
# 000905.SS CSI 500); on Shenzhen every 399xxx code is (399001.SZ SZSE
# Component, 399006.SZ ChiNext). The suffix is required: 000001.SZ is Ping An
# Bank, a stock.
_CN_INDEX_RE = re.compile(r"^(?:000\d{3}\.SS|399\d{3}\.SZ)$")


def is_index_symbol(ticker: str, quote_type: str = "") -> bool:
    """True for index symbols: ``^GSPC``-style, a mainland index code, or
    yfinance ``quoteType == "INDEX"``."""
    t = (ticker or "").strip().upper()
    if str(quote_type or "").upper() == "INDEX":
        return True
    return t.startswith("^") or bool(_CN_INDEX_RE.match(t))


def asset_type_for(ticker: str, quote_type: str = "") -> str:
    """``"index"`` for indices, ``"etf"`` for funds (quoteType or A-share
    code rule), ``"crypto"`` for crypto pairs (quoteType CRYPTOCURRENCY or a
    ``-USD`` / ``-USDT`` / ``-USDC`` Yahoo pair, v15), else ``"equity"``.

    Indices go down the fund path (v15): company-rule personas abstain and
    the technical readers vote.
    """
    if is_index_symbol(ticker, quote_type):
        return "index"
    qt = str(quote_type or "").upper()
    if qt in FUND_QUOTE_TYPES:
        return "etf"
    if qt in CRYPTO_QUOTE_TYPES or _CRYPTO_RE.match((ticker or "").strip().upper()):
        return "crypto"
    if cn_etf_code(ticker):
        return "etf"
    return "equity"


def _date_str(value: Any) -> str:
    try:
        return value.strftime("%Y-%m-%d")
    except Exception:
        text = str(value or "")
        return text[:10]


def premium_on_nav_date(nav: float, dated_closes: Sequence[Tuple[str, float]],
                        nav_date: str = "") -> Dict[str, Any]:
    """Premium of the close on the NAV's date over the NAV.

    With ``nav_date`` given, the close of that date is used (no inference).
    Without it, the NAV is assumed to belong to the bar before the latest one.
    Returns ``{}`` when it cannot be computed.
    """
    if nav <= 0 or not dated_closes:
        return {}
    if nav_date:
        close = next((c for d, c in dated_closes if d == nav_date), 0.0)
        if close <= 0:
            return {"nav_date": nav_date, "nav_date_inferred": False}
        return {"nav_date": nav_date, "nav_date_inferred": False,
                "premium_pct": (close / nav - 1.0) * 100.0}
    if len(dated_closes) < 2:
        return {}
    d, close = dated_closes[-2]
    if close <= 0:
        return {}
    return {"nav_date": d, "nav_date_inferred": True,
            "premium_pct": (close / nav - 1.0) * 100.0}


def _safe_attr(obj: Any, name: str) -> Any:
    try:
        return getattr(obj, name)
    except Exception as exc:  # yfinance raises YFDataException for unsupported funds
        logger.debug("funds_data.%s unavailable: %s", name, exc)
        return None


def _frame_value(df: Any, row: str, col: str) -> float:
    try:
        if df is None or getattr(df, "empty", True):
            return 0.0
        if col in df.columns:
            return safe_num(df.loc[row, col])
        return safe_num(df.loc[row].iloc[0])
    except Exception:
        return 0.0


def _clean_weights(raw: Any) -> Dict[str, float]:
    if not isinstance(raw, dict):
        return {}
    out = {}
    for k, v in raw.items():
        w = safe_num(v)
        if w > 0:
            out[str(k)] = w
    return out


def _holding_weights(top: Any) -> List[float]:
    try:
        if top is None or getattr(top, "empty", True):
            return []
        col = "Holding Percent" if "Holding Percent" in top.columns else top.columns[-1]
        weights = [safe_num(w) for w in top[col].tolist()]
    except Exception:
        return []
    return [w for w in weights if w > 0]


def build_etf_profile(
    ticker: str,
    info: Dict[str, Any],
    funds_data: Any,
    dated_closes: Sequence[Tuple[str, float]],
    *,
    price: float,
    avg_volume: float,
    cap_rate: Optional[float],
    price_rate: Optional[float],
) -> Dict[str, Any]:
    """Build the ``MarketContext.etf`` dict from yfinance data.

    ``cap_rate`` / ``price_rate`` are USD per major / quoted currency unit, or
    ``None`` when FX is unknown (then the USD-denominated keys are omitted).
    ``funds_data`` may be ``None``; any attribute that fails is skipped.
    """
    etf: Dict[str, Any] = {"source": "yfinance"}

    aum = safe_num(info.get("totalAssets")) or safe_num(info.get("netAssets"))
    if aum > 0 and cap_rate:
        etf["aum_usd_bn"] = aum * cap_rate / 1e9

    ops = _safe_attr(funds_data, "fund_operations") if funds_data is not None else None
    sym = (info.get("symbol") or ticker or "").upper()
    expense = _frame_value(ops, "Annual Report Expense Ratio", sym)
    if expense <= 0:
        # info's netExpenseRatio is a percent (SPY 0.0945 = 0.0945%).
        pct = safe_num(info.get("netExpenseRatio")) or safe_num(info.get("annualReportExpenseRatio"))
        expense = pct / 100.0 if pct > 0 else 0.0
    if expense > 0:
        etf["expense_ratio"] = expense
    turnover = _frame_value(ops, "Annual Holdings Turnover", sym)
    if turnover > 0:
        etf["turnover"] = turnover

    fund_yield = safe_num(info.get("yield"))
    if fund_yield > 1:  # occasionally reported as percent
        fund_yield /= 100.0
    if fund_yield > 0:
        etf["yield"] = fund_yield

    category = info.get("category") or ""
    if not category and funds_data is not None:
        overview = _safe_attr(funds_data, "fund_overview")
        if isinstance(overview, dict):
            category = overview.get("categoryName") or ""
    if category:
        etf["category"] = str(category)

    nav = safe_num(info.get("navPrice"))
    if nav > 0:
        etf["nav"] = nav
        etf.update(premium_on_nav_date(nav, dated_closes))

    if funds_data is not None:
        weights = _holding_weights(_safe_attr(funds_data, "top_holdings"))
        if weights:
            etf["top10_weight"] = sum(weights[:10])
            # Lower bound: only the disclosed top holdings are known.
            etf["hhi"] = sum(w * w for w in weights)
        sectors = _clean_weights(_safe_attr(funds_data, "sector_weightings"))
        if sectors:
            etf["sector_weights"] = sectors
        classes = _clean_weights(_safe_attr(funds_data, "asset_classes"))
        if classes:
            etf["asset_classes"] = classes

    bid, ask = safe_num(info.get("bid")), safe_num(info.get("ask"))
    # ask == bid is a stale or missing quote (often both 0 after hours), not a
    # 0.000% spread: only a strictly positive spread is a reading.
    if bid > 0 and ask > bid:
        etf["spread_pct"] = (ask - bid) / ((ask + bid) / 2.0) * 100.0

    if avg_volume > 0 and price > 0 and price_rate:
        etf["dollar_volume"] = avg_volume * price * price_rate

    pe, pb = safe_num(info.get("trailingPE")), safe_num(info.get("priceToBook"))
    if pe > 0:
        etf["portfolio_pe"] = pe
    if pb > 0:
        etf["portfolio_pb"] = pb
    return etf


def dated_closes_from_history(hist: Any) -> List[Tuple[str, float]]:
    """``[(YYYY-MM-DD, close), ...]`` from a yfinance history frame; [] on any problem."""
    try:
        if hist is None or hist.empty:
            return []
        pairs = zip(list(hist.index), hist["Close"].tolist())
        out = [(_date_str(d), safe_num(c)) for d, c in pairs]
    except Exception:
        return []
    return [(d, c) for d, c in out if d and c > 0]


def nav_comparable_closes(raw_hist: Any, adjusted_hist: Any) -> List[Tuple[str, float]]:
    """Closes that compare with a raw NAV.

    ``raw_hist`` is Yahoo's ``auto_adjust=False`` frame: not dividend-adjusted,
    but still rescaled for splits, so sessions before its last split are
    dropped. Without it, the dividend-adjusted ``adjusted_hist`` is used only
    from its last distribution or split on (earlier closes were scaled)."""
    closes = dated_closes_from_history(raw_hist)
    if closes:
        after = last_event_date(raw_hist, ("Stock Splits",))
    else:
        closes = dated_closes_from_history(adjusted_hist)
        after = last_event_date(adjusted_hist)
    return [(d, c) for d, c in closes if not after or d >= after]


# ---- v14.2: premium/discount history (A-share ETFs) ----

PREMIUM_HISTORY_THRESHOLD_PCT = 1.0


def premium_history_stats(nav_rows: Sequence[Dict[str, Any]],
                          dated_closes: Sequence[Tuple[str, float]],
                          *, after: str = "",
                          threshold_pct: float = PREMIUM_HISTORY_THRESHOLD_PCT) -> Dict[str, Any]:
    """Premium/discount series statistics over the sessions with both a NAV and a close.

    ``nav_rows`` are ``{"date", "nav"}`` dicts (see
    ``cn_fund_nav_history.fetch_cn_nav_history``); ``dated_closes`` must be
    *unadjusted* closes, like the NAV. ``after`` drops every date on or before
    it (used when only dividend-adjusted closes are available: before the last
    distribution they no longer compare with the raw NAV).

    Returns the ``premium_hist_*`` profile keys documented in ``augur.etf``,
    or ``{}`` when no date lines up.
    """
    closes = {d: c for d, c in dated_closes if c > 0}
    premiums: List[Tuple[str, float]] = []
    for row in nav_rows:
        date, nav = str(row.get("date") or ""), safe_num(row.get("nav"))
        if nav <= 0 or date not in closes or (after and date <= after):
            continue
        premiums.append((date, (closes[date] / nav - 1.0) * 100.0))
    if not premiums:
        return {}
    premiums.sort()
    values = [p for _, p in premiums]
    return {
        "premium_hist_days": len(values),
        "premium_hist_start": premiums[0][0],
        "premium_hist_end": premiums[-1][0],
        "premium_hist_mean_pct": sum(values) / len(values),
        "premium_hist_max_abs_pct": max(abs(v) for v in values),
        "premium_hist_days_above": sum(1 for v in values if abs(v) > threshold_pct),
    }


def last_event_date(hist: Any, columns: Sequence[str] = ("Dividends", "Stock Splits")) -> str:
    """Latest date with a non-zero value in ``columns`` of a yfinance history frame, else ``""``."""
    try:
        if hist is None or hist.empty:
            return ""
        dates = []
        for col in columns:
            if col in hist.columns:
                for d, v in zip(list(hist.index), hist[col].tolist()):
                    if safe_num(v) > 0:
                        dates.append(_date_str(d))
        return max(dates) if dates else ""
    except Exception:
        return ""


# ---- v14.2: trailing total returns (yfinance funds) ----

# Only Yahoo's ``fundPerformance.performanceOverview`` block is used. Checked
# live (2026-12-08) against yfinance's dividend-adjusted closes for SPY, QQQ
# and 2800.HK: YTD, 1-year, 3-year and 5-year (annualised) all agree within
# 0.05 percentage points. Not used: ``trailingReturns`` / ``info["ytdReturn"]``
# (8.33% vs 6.58% YTD for SPY on the same as-of date, not reproducible) and the
# category blocks (Large Blend 1-year +27.7% against SPY +6.3%, implausible).
_RETURN_FIELDS = (
    ("ytdReturnPct", "return_ytd_pct"),
    ("oneYearTotalReturn", "return_1y_pct"),
    ("threeYearTotalReturn", "return_3y_ann_pct"),
    ("fiveYrAvgReturnPct", "return_5y_ann_pct"),
)


def parse_fund_performance(module: Any) -> Dict[str, Any]:
    """Trailing-return profile keys from a ``fundPerformance`` module dict.

    Yahoo reports 0-1 decimals; the profile keys are percent. ``{}`` when the
    block or its as-of date is missing.
    """
    overview = module.get("performanceOverview") if isinstance(module, dict) else None
    if not isinstance(overview, dict):
        return {}
    as_of = overview.get("asOfDate")
    try:
        import datetime as _dt

        as_of_str = _dt.datetime.fromtimestamp(int(as_of), tz=_dt.timezone.utc).strftime("%Y-%m-%d")
    except (TypeError, ValueError, OverflowError, OSError):
        return {}
    out: Dict[str, Any] = {}
    for src, key in _RETURN_FIELDS:
        value = overview.get(src)
        if isinstance(value, bool) or value is None:
            continue
        try:
            value = float(value)
        except (TypeError, ValueError):
            continue
        if value == value and abs(value) < 100:  # finite and a plausible decimal
            out[key] = value * 100.0
    if out:
        out["returns_as_of"] = as_of_str
    return out


def fetch_fund_performance(stock: Any, symbol: str) -> Dict[str, Any]:
    """``fundPerformance`` returns for a yfinance ``Ticker``; ``{}`` on any failure.

    yfinance has no public accessor for this module, so this goes through the
    same quoteSummary request its ``funds_data`` uses. A-share funds answer
    404 and fake tickers have no ``_data``; both return ``{}``.
    """
    try:
        from yfinance.scrapers import funds as _yf_funds

        url = getattr(_yf_funds, "_QUOTE_SUMMARY_URL_", "") + symbol
        params = {"modules": "fundPerformance", "corsDomain": "finance.yahoo.com",
                  "symbol": symbol, "formatted": "false"}
        raw = stock._data.get_raw_json(url, params=params)
        module = raw["quoteSummary"]["result"][0]["fundPerformance"]
    except Exception as exc:
        logger.debug("fundPerformance unavailable for %s: %s", symbol, exc)
        return {}
    try:
        return parse_fund_performance(module)
    except Exception as exc:  # pragma: no cover - parser is defensive already
        logger.debug("fundPerformance parse failed for %s: %s", symbol, exc)
        return {}
