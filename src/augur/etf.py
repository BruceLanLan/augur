"""
ETF / fund contract
===================
Shared contract for fund-native analysis (v14). This module only defines the
shape of the data; data population lives in the datasources layer and the
persona abstention guard lives in ``augur.personas.base``.

``MarketContext.etf`` profile keys (all optional; missing = unknown):

    aum_usd_bn         float  total net assets, billions of USD
    expense_ratio      float  net expense ratio, 0-1 decimal (0.0009 = 0.09%)
    yield              float  distribution yield, 0-1 decimal
    category           str    fund category, e.g. "Large Blend"
    nav                float  net asset value per share, trading currency
    nav_date           str    ISO date the NAV refers to
    nav_date_inferred  bool   True when nav_date was guessed (previous session)
    premium_pct        float  (close on nav_date / nav - 1) * 100
    top10_weight       float  combined weight of top-10 holdings, 0-1 decimal
    hhi                float  Herfindahl index of holding weights, 0-1
    sector_weights     dict   sector -> weight (0-1 decimal)
    asset_classes      dict   asset class -> weight (0-1 decimal)
    turnover           float  annual portfolio turnover, 0-1 decimal
    spread_pct         float  bid/ask spread as percent of mid
    dollar_volume      float  average daily dollar volume, USD
    portfolio_pe       float  look-through P/E of holdings
    portfolio_pb       float  look-through P/B of holdings
    source             str    where the profile came from, e.g. "yfinance"

v14.2 premium/discount history (A-share ETFs: Eastmoney NAV history vs
unadjusted closes on the same dates, about the last 60 sessions)::

    premium_hist_days         int    sessions with both a NAV and a close
    premium_hist_start        str    ISO date of the first such session
    premium_hist_end          str    ISO date of the last such session
    premium_hist_mean_pct     float  mean premium, percent (+ = premium)
    premium_hist_max_abs_pct  float  largest |premium|, percent
    premium_hist_days_above   int    sessions with |premium| > 1%

v14.2 trailing total returns (yfinance funds; Yahoo ``fundPerformance``
overview, dividends reinvested; no NAV history or tracking figure exists for
these)::

    return_ytd_pct     float  year-to-date total return, percent
    return_1y_pct      float  1-year total return, percent
    return_3y_ann_pct  float  3-year total return, annualised, percent
    return_5y_ann_pct  float  5-year total return, annualised, percent
    returns_as_of      str    ISO date the returns refer to

For funds, company valuation fields (``ctx.pe`` / ``ctx.pb``) stay 0 and the
look-through ratios go to ``portfolio_pe`` / ``portfolio_pb`` instead.
"""

import math
from typing import Any, Dict, List, Optional

ETF_PROFILE_KEYS = (
    "aum_usd_bn", "expense_ratio", "yield", "category", "nav", "nav_date",
    "nav_date_inferred", "premium_pct", "top10_weight", "hhi",
    "sector_weights", "asset_classes", "turnover", "spread_pct",
    "dollar_volume", "portfolio_pe", "portfolio_pb", "source",
    # v14.2
    "premium_hist_days", "premium_hist_start", "premium_hist_end",
    "premium_hist_mean_pct", "premium_hist_max_abs_pct", "premium_hist_days_above",
    "return_ytd_pct", "return_1y_pct", "return_3y_ann_pct", "return_5y_ann_pct",
    "returns_as_of",
)

# v15: indices ("index") take the fund path too: no company financials, so
# company-rule personas abstain and the technical readers vote.
FUND_ASSET_TYPES = frozenset({"etf", "fund", "index"})
#: v15: crypto has no company financials either. It takes the fund path in
#: the persona guard and the consensus engine (company-rule personas
#: abstain, technical / market readers vote, no position, no learning
#: record) but is labelled crypto, not fund, and gets no ETF profile.
CRYPTO_ASSET_TYPES = frozenset({"crypto"})
NON_COMPANY_ASSET_TYPES = FUND_ASSET_TYPES | CRYPTO_ASSET_TYPES

# Personas whose rules stay meaningful on a fund. Decided by the
# score-invariance test (tests/test_etf_consensus.py): on an ETF context, a
# persona is applicable only if perturbing company fields (pe, pb, roe,
# margins, revenue growth, fcf, debt ratio, market cap, institutional
# ownership) leaves its score and signal unchanged. v14.0: only dalio passed.
# v14.1: marks, soros and arps gained fund paths (``analyze_fund``) that read
# only technical / market / ETF-profile fields, and pass the same test.
FUND_APPLICABLE_PERSONAS: frozenset = frozenset({"dalio", "marks", "soros", "arps"})

# Below this many applicable personas a fund gets no consensus signal.
MIN_APPLICABLE_FOR_CONSENSUS = 3

# Fixed signal cut-offs for the personas' fund paths (``analyze_fund``). They
# are deliberately separate from each persona's ``thresholds``, which are
# tuned on equities and can be overlaid by saved hyper-parameters.
FUND_BULLISH_CUTOFF = 6.5
FUND_BEARISH_CUTOFF = 4.0

# What a fund reading may look at: technicals, market/macro state and the
# ETF profile. Never company fields (pe, pb, roe, margins, growth, fcf, debt,
# market_cap, institutional ownership).
FUND_READING_BASIS = "technical + market + ETF profile fields only (no company fundamentals)"
CRYPTO_READING_BASIS = "technical + market fields only (crypto: no company fundamentals)"
INDEX_READING_BASIS = "technical + market fields only (index: no company fundamentals)"
TECHNICAL_HALF_READING_BASIS = ("technical + market fields only (company with no point-in-time "
                                "filings: company rules abstain)")

#: v15.1: ``reading_scope`` of a company context replayed without
#: point-in-time filings (time machine, A-share / Hong Kong listings). The
#: company is still an equity; the persona guard and the consensus engine
#: treat it like a fund (company-rule personas abstain with reason
#: ``no_pit_filings``, the technical readers vote, equal weights). Only
#: ``augur.timemachine`` sets it; a live analysis never does.
TECHNICAL_HALF_PANEL = "technical_half_panel"


def is_technical_half(ctx: Any) -> bool:
    """A company context read on technicals only because it has no
    point-in-time filings (v15.1, time machine A-share / HK)."""
    return (getattr(ctx, "reading_scope", "") == TECHNICAL_HALF_PANEL
            and not is_non_company(ctx))


def reading_kind(ctx: Any) -> str:
    """``"crypto"``, ``"index"``, ``"equity_technical"`` (v15.1) or
    ``"fund"``: what a persona's fund path is reading (v15), for its wording
    and its ``fund_basis`` metadata."""
    asset = str(getattr(ctx, "asset_type", "") or "").lower()
    if asset in CRYPTO_ASSET_TYPES:
        return "crypto"
    if asset == "index":
        return "index"
    if is_technical_half(ctx):
        return "equity_technical"
    return "fund"


def reading_basis(ctx: Any) -> str:
    """``fund_basis`` metadata string for a fund-path reading of ``ctx``."""
    return {"crypto": CRYPTO_READING_BASIS, "index": INDEX_READING_BASIS,
            "equity_technical": TECHNICAL_HALF_READING_BASIS}.get(
        reading_kind(ctx), FUND_READING_BASIS)

# ---- ETF health-check thresholds (assess_etf) ----
EXPENSE_RATIO_HIGH = 0.005       # 0.50%
EXPENSE_RATIO_VERY_HIGH = 0.01   # 1.00%
AUM_CLOSURE_RISK_USD_BN = 0.05   # $50M
PREMIUM_ABS_MAX_PCT = 1.0        # |premium| > 1%
TOP10_CONCENTRATION = 0.5        # top-10 holdings > 50%
SPREAD_WIDE_PCT = 0.5            # bid/ask spread > 0.5% of mid
# Persistent premium/discount: |premium| > PREMIUM_ABS_MAX_PCT on at least
# half of the sessions, judged only with at least 20 sessions of history.
PERSISTENT_PREMIUM_MIN_DAYS = 20
PERSISTENT_PREMIUM_SHARE = 0.5


def is_fund(ctx: Any) -> bool:
    """True when the context describes an ETF or other fund."""
    return str(getattr(ctx, "asset_type", "") or "").lower() in FUND_ASSET_TYPES


def is_index(ctx: Any) -> bool:
    """True when the context describes a market index (v15)."""
    return str(getattr(ctx, "asset_type", "") or "").lower() == "index"


def is_crypto(ctx: Any) -> bool:
    """True when the context describes a crypto asset (v15)."""
    return str(getattr(ctx, "asset_type", "") or "").lower() in CRYPTO_ASSET_TYPES


def is_non_company(ctx: Any) -> bool:
    """Fund or crypto: company-financial rules do not apply (v15)."""
    return str(getattr(ctx, "asset_type", "") or "").lower() in NON_COMPANY_ASSET_TYPES


def _num(profile: Dict[str, Any], key: str) -> Optional[float]:
    """Finite float value of ``profile[key]`` or None when missing/invalid."""
    value = (profile or {}).get(key)
    if isinstance(value, bool) or value is None:
        return None
    try:
        value = float(value)
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) else None


def profile_num(ctx: Any, key: str) -> Optional[float]:
    """Finite numeric ETF-profile value of a context, or None when unknown."""
    return _num(dict(getattr(ctx, "etf", None) or {}), key)


def fund_signal(score: float) -> str:
    """Signal value for a fund-path score on the fixed fund cut-offs."""
    if score >= FUND_BULLISH_CUTOFF:
        return "bullish"
    if score <= FUND_BEARISH_CUTOFF:
        return "bearish"
    return "neutral"


def assess_etf(profile: Dict[str, Any], lang: Optional[str] = None) -> List[str]:
    """Deterministic ETF health checklist; returns findings, never a score.

    Only problems are reported. A check whose input is missing is skipped
    (see :func:`unchecked_items`), so an empty list means "nothing flagged",
    not "everything verified".

    ``lang`` picks the catalog language (``augur/locales/etf.py``); None
    resolves via ``AUGUR_LANG`` and defaults to "zh" (the report / engine
    metadata wording). The English CLI / MCP text passes ``lang="en"``.
    """
    from augur.i18n import Translator

    _ = Translator(lang, "etf")
    profile = profile or {}
    findings: List[str] = []

    er = _num(profile, "expense_ratio")
    if er is not None:
        if er > EXPENSE_RATIO_VERY_HIGH:
            findings.append(_("er_very_high", er=er * 100, limit=EXPENSE_RATIO_VERY_HIGH * 100))
        elif er > EXPENSE_RATIO_HIGH:
            findings.append(_("er_high", er=er * 100, limit=EXPENSE_RATIO_HIGH * 100))

    aum = _num(profile, "aum_usd_bn")
    if aum is not None and 0 < aum < AUM_CLOSURE_RISK_USD_BN:
        findings.append(_("aum_small", aum_m=aum * 1000))

    prem = _num(profile, "premium_pct")
    if prem is not None and abs(prem) > PREMIUM_ABS_MAX_PCT:
        note = _("nav_date_inferred") if profile.get("nav_date_inferred") else ""
        findings.append(_("premium_large" if prem > 0 else "discount_large",
                          prem=prem, limit=PREMIUM_ABS_MAX_PCT, note=note))

    days, above = _num(profile, "premium_hist_days"), _num(profile, "premium_hist_days_above")
    if (days is not None and above is not None and days >= PERSISTENT_PREMIUM_MIN_DAYS
            and above >= PERSISTENT_PREMIUM_SHARE * days):
        mean = _num(profile, "premium_hist_mean_pct") or 0.0
        span = f"{profile.get('premium_hist_start', '?')}..{profile.get('premium_hist_end', '?')}"
        findings.append(_("persistent_premium" if mean > 0 else "persistent_discount",
                          days=days, above=above, limit=PREMIUM_ABS_MAX_PCT, span=span, mean=mean))

    top10 = _num(profile, "top10_weight")
    if top10 is not None and top10 > TOP10_CONCENTRATION:
        findings.append(_("top10_concentrated", top10=top10 * 100, limit=TOP10_CONCENTRATION * 100))

    spread = _num(profile, "spread_pct")
    if spread is not None and spread > SPREAD_WIDE_PCT:
        findings.append(_("spread_wide", spread=spread, limit=SPREAD_WIDE_PCT))

    return findings


_CHECK_INPUTS = ("expense_ratio", "aum_usd_bn", "premium_pct", "top10_weight", "spread_pct")


def unchecked_items(profile: Dict[str, Any], lang: Optional[str] = None) -> List[str]:
    """Labels of health checks skipped because their input is missing."""
    from augur.i18n import Translator

    _ = Translator(lang, "etf")
    return [_(f"label_{key}") for key in _CHECK_INPUTS if _num(profile or {}, key) is None]


def etf_overview_lines(ctx: Any) -> List[str]:
    """Plain-text "ETF profile + health check" block for the CLI and MCP text.

    English, like the rest of the CLI frame (Ticker / Price / RSI ...); the
    Chinese Markdown report has its own table in ``augur.report``. Values sit
    in the same column as the 18-wide labels of ``augur fetch``.
    """
    if is_index(ctx):
        # v15: an index has no fund profile (AUM, expense ratio, premium...).
        return []
    p = dict(getattr(ctx, "etf", None) or {})
    ccy = str(getattr(ctx, "currency", "") or "").upper()
    unknown = "unknown"
    lines: List[str] = ["ETF profile"]

    def row(label: str, value: str) -> None:
        lines.append(f"  {label:<17s}{value}")

    name = getattr(ctx, "company_name", "") or ""
    if name:
        row("Name", name)
    if p.get("category"):
        row("Category", str(p["category"]))
    aum = _num(p, "aum_usd_bn")
    row("AUM", f"${aum:,.2f}B" if aum is not None else unknown)
    er = _num(p, "expense_ratio")
    row("Expense ratio", f"{er * 100:.2f}%" if er is not None else unknown)
    yld = _num(p, "yield")
    if yld is not None:
        row("Yield", f"{yld * 100:.2f}%")
    nav = _num(p, "nav")
    if nav is not None:
        date = p.get("nav_date") or "date unknown"
        if p.get("nav_date_inferred"):
            date = f"{date}, inferred"
        row("NAV", f"{nav:,.4f} {ccy}".rstrip() + f" ({date})")
    prem = _num(p, "premium_pct")
    row("Premium/discount", f"{prem:+.2f}%" if prem is not None else unknown)
    days = _num(p, "premium_hist_days")
    if days:
        row(f"Premium {days:.0f}d", (
            f"mean {_num(p, 'premium_hist_mean_pct') or 0.0:+.2f}%, "
            f"max |{_num(p, 'premium_hist_max_abs_pct') or 0.0:.2f}|%, "
            f"{_num(p, 'premium_hist_days_above') or 0:.0f} days > {PREMIUM_ABS_MAX_PCT:.0f}% "
            f"({p.get('premium_hist_start', '?')}..{p.get('premium_hist_end', '?')})"))
    returns = [(label, _num(p, key)) for label, key in (
        ("YTD", "return_ytd_pct"), ("1y", "return_1y_pct"),
        ("3y ann.", "return_3y_ann_pct"), ("5y ann.", "return_5y_ann_pct"))]
    returns = [f"{label} {v:+.1f}%" for label, v in returns if v is not None]
    if returns:
        as_of = f" (as of {p['returns_as_of']})" if p.get("returns_as_of") else ""
        row("Total return", ", ".join(returns) + as_of)
    top10 = _num(p, "top10_weight")
    row("Top-10 weight", f"{top10 * 100:.1f}%" if top10 is not None else unknown)
    spread = _num(p, "spread_pct")
    if spread is not None:
        row("Bid/ask spread", f"{spread:.3f}%")
    ppe = _num(p, "portfolio_pe")
    if ppe:
        row("Holdings P/E", f"{ppe:.1f}")

    lines.append("ETF health check")
    findings = assess_etf(p, lang="en")
    if findings:
        lines.extend(f"  ! {f}" for f in findings)
    else:
        lines.append("  No issues flagged")
    missing = unchecked_items(p, lang="en")
    if missing:
        lines.append(f"  Not checked (no data): {', '.join(missing)}")
    return lines
