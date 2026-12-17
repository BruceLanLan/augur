# -*- coding: utf-8 -*-
"""Industry-aware agent weight matrix."""

import re
from typing import Any, Dict, Optional, Tuple

from augur.personas.base import has_word

# Base boosts by GICS-like sector keyword → agent_id multipliers
_SECTOR_WEIGHTS: Dict[str, Dict[str, float]] = {
    "technology": {
        "cathie_wood": 1.45, "aschenbrenner": 1.35, "thiel": 1.25, "lynch": 1.15,
        "arps": 1.1, "buffett": 0.88, "graham": 0.82,
    },
    "financial": {
        "buffett": 1.35, "graham": 1.3, "marks": 1.25, "munger": 1.15, "lynch": 1.05,
        "cathie_wood": 0.82, "aschenbrenner": 0.85,
    },
    "healthcare": {
        "fisher": 1.35, "lynch": 1.2, "buffett": 1.08, "munger": 1.05,
        "cathie_wood": 0.9, "aschenbrenner": 0.88,
    },
    "consumer": {
        "buffett": 1.25, "munger": 1.2, "lynch": 1.25, "duan_yongping": 1.15,
        "fisher": 1.05,
    },
    "energy": {
        "dalio": 1.25, "soros": 1.2, "marks": 1.15, "buffett": 1.05,
    },
    "industrials": {
        "buffett": 1.15, "munger": 1.12, "lynch": 1.1, "marks": 1.08, "fisher": 1.05,
    },
    "materials": {
        "dalio": 1.15, "marks": 1.12, "soros": 1.1, "buffett": 1.05,
    },
    "utilities": {
        "graham": 1.2, "buffett": 1.15, "marks": 1.1, "munger": 1.05,
    },
    "real_estate": {
        "graham": 1.2, "buffett": 1.15, "marks": 1.12, "munger": 1.08,
    },
    "communication": {
        "lynch": 1.15, "buffett": 1.1, "thiel": 1.08, "munger": 1.05,
    },
    "china": {
        "duan_yongping": 1.45, "zhang_lei": 1.35, "li_lu": 1.3, "dan_bin": 1.22,
        "dayu": 1.18, "munger": 1.05,
    },
}

_CHINA_TICKER_SUFFIXES = (".HK", ".SS", ".SZ", ".SH")


def classify_industry(
    sector: str = "",
    industry: str = "",
    ticker: str = "",
) -> Tuple[str, str]:
    """Map sector/industry/ticker strings to an internal industry key and label."""
    sector_l = (sector or "").lower()
    industry_l = (industry or "").lower()
    ticker_u = (ticker or "").upper()

    if any(ticker_u.endswith(s) for s in _CHINA_TICKER_SUFFIXES):
        return "china", sector or "China"
    if has_word(sector_l, "china") or has_word(sector_l, "hong kong"):
        return "china", sector or "China"

    if (
        has_word(sector_l, "tech")
        or has_word(sector_l, "information technology")
        or any(has_word(industry_l, k) for k in ("software", "semiconductor", "cloud", "internet"))
        or any(
            has_word(industry_l, k)
            for k in ("artificial intelligence", "machine learning", "data processing")
        )
    ):
        return "technology", sector or "Technology"

    if has_word(sector_l, "financ") or any(has_word(industry_l, k) for k in ("bank", "insurance", "capital markets")):
        return "financial", sector or "Financials"

    if (
        has_word(sector_l, "health")
        or any(has_word(industry_l, k) for k in ("pharma", "biotech", "medical", "drug", "life sciences"))
    ):
        return "healthcare", sector or "Healthcare"

    if has_word(sector_l, "consumer") or any(has_word(industry_l, k) for k in ("retail", "restaurant", "apparel")):
        return "consumer", sector or "Consumer"

    # v15.0.1: a utility is a utility before its fuel is looked at
    # ("Utilities - Regulated Gas", "Utilities - Renewable" were energy).
    if has_word(sector_l, "utilit") or has_word(industry_l, "utilit"):
        return "utilities", sector or "Utilities"

    if has_word(sector_l, "energy") or any(has_word(industry_l, k) for k in ("oil", "gas", "renewable")):
        return "energy", sector or "Energy"

    if (has_word(sector_l, "industrial") or has_word(industry_l, "machinery")
            or has_word(industry_l, "aerospace") or has_word(industry_l, "electrical equipment")):
        return "industrials", sector or "Industrials"

    if has_word(sector_l, "material") or has_word(industry_l, "mining") or has_word(industry_l, "chemical"):
        return "materials", sector or "Materials"

    # Whole word: "Electric" utilities, not "Electrical Equipment" (v15.0.1).
    if re.search(r"\belectric\b", industry_l):
        return "utilities", sector or "Utilities"

    if has_word(sector_l, "real estate") or has_word(industry_l, "reit"):
        return "real_estate", sector or "Real Estate"

    if has_word(sector_l, "communication") or has_word(industry_l, "media") or has_word(industry_l, "telecom"):
        return "communication", sector or "Communication Services"

    return "general", sector or "General"


def detect_industry(
    ticker: str,
    context: Any = None,
    live_lookup: bool = True,
) -> Tuple[str, str]:
    """Detect sector/industry from context or market data.

    ``live_lookup=False`` never fetches: a context without a sector is
    classified from the ticker alone (as-of replays must not read today's
    profile through this path)."""
    if context is not None:
        sector = getattr(context, "sector", "") or ""
        industry = getattr(context, "industry", "") or ""
        if sector or industry:
            return classify_industry(sector, industry, ticker)
    if not live_lookup:
        return classify_industry("", "", ticker)

    try:
        from augur.data import fetch_market_context

        ctx = fetch_market_context(ticker)
        return classify_industry(ctx.sector or "", ctx.industry or "", ticker)
    except Exception:
        return classify_industry("", "", ticker)


def _mean_one(raw: Dict[str, float]) -> Dict[str, float]:
    """``raw`` rescaled so its mean over the listed agents is 1.0 (ratios
    unchanged); ``{}`` when empty or all zero."""
    total = sum(raw.values())
    if not raw or total <= 0:
        return {}
    mean = total / len(raw)
    return {k: v / mean for k, v in raw.items()}


def get_industry_multipliers(industry: str, trained: Optional[Dict] = None) -> Dict[str, float]:
    """Industry multipliers with mean 1.0 for the given industry key (v15).

    This is what the consensus applies: ``w_i = base_i * m_i``, where
    ``base_i`` is the equal base weight ``1/N`` (or the agent's
    ``weights.json`` value) and ``m_i`` the multiplier returned here; agents
    not listed (and every agent in "general") get 1.0.

    Both sources are put on the same scale: the listed agents' multipliers
    are rescaled so their mean is 1.0 (relative order and ratios unchanged).
    The built-in ``_SECTOR_WEIGHTS`` rows are mostly boosts (raw means
    1.08-1.26), so without the rescale a sector row tilted the whole
    consensus toward its listed agents and away from the unlisted ones;
    a trained ``feedback/industry_matrix.json`` gets the same treatment.
    """
    trained = trained or {}
    if industry in trained and isinstance(trained[industry], dict):
        raw = {
            str(k): float(v)
            for k, v in trained[industry].items()
            if isinstance(v, (int, float)) and not isinstance(v, bool) and float(v) >= 0
        }
        scaled = _mean_one(raw)
        if scaled:
            return scaled
    return _mean_one(dict(_SECTOR_WEIGHTS.get(industry, {})))


def get_agent_weights(industry: str, trained: Optional[Dict] = None) -> Dict[str, float]:
    """Return normalized agent_id → weight over the agents listed for the
    given industry key (sums to 1 over 4-7 agents).

    Display / diagnostics only. v15: the consensus no longer uses this (it
    put the listed agents on a different scale from everyone else, who got
    1/18); it applies ``get_industry_multipliers`` to equal base weights.
    """
    trained = trained or {}
    if industry in trained and isinstance(trained[industry], dict):
        raw = {
            str(k): float(v)
            for k, v in trained[industry].items()
            if isinstance(v, (int, float)) and float(v) > 0
        }
        if raw:
            total = sum(raw.values())
            if total > 0:
                return {k: v / total for k, v in raw.items()}
            return raw

    base = _SECTOR_WEIGHTS.get(industry, {})
    if not base:
        return {}
    total = sum(base.values())
    if total <= 0:
        return base
    return {k: v / total for k, v in base.items()}
