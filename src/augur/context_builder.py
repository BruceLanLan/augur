# -*- coding: utf-8 -*-
"""augur.context_builder - the one way a surface gets a ``MarketContext``.

v14.5.2. Every surface (CLI, MCP, REST, dashboard, bots, cron) used to build
its own context: some fetched, some built an empty untagged context when no
metrics were given, and a fetch that raised often fell back to an untagged
empty context that the consensus engine then scored as data. This module
gives them one contract:

- no metrics -> fetch; a fetch that raises becomes a context tagged
  ``data_source="none"`` with the error (never an untagged empty one);
- metrics given -> a manual context, with the ticker in canonical form
  (``600519`` -> ``600519.SS``) so records and industry weights key on the
  same symbol the data layer would fetch;
- the result is a copy in the requested language (the fetch cache may share
  the fetched object across requests).

Whether the context holds anything to analyse is decided downstream, in one
place: ``augur.consensus_display.context_lacks_analysis_data`` (see
docs/NO_DATA.md).
"""

from typing import Any, Dict, Mapping, Optional

from augur.consensus_display import canonical_ticker, no_data_context


def fetch_or_no_data(ticker: str, lang: Any = None) -> Any:
    """Fetched context for ``ticker`` in ``lang``; never raises.

    A failed fetch (exception, missing dependency) returns an empty context
    tagged ``data_source="none"`` with ``data_error`` set.
    """
    from augur.i18n import with_lang

    try:
        from augur.data import fetch_market_context
        ctx = fetch_market_context(ticker)
    except Exception as exc:  # network, missing yfinance, invalid symbol
        ctx = no_data_context(canonical_ticker(ticker), f"fetch failed: {exc}")
    return with_lang(ctx, lang)


def manual_context(ticker: str, lang: Any = None, **fields: Any) -> Any:
    """Context from user-supplied numbers; the ticker is canonicalised.

    Unknown field names are ignored (bots accept free-form ``key=value``).
    """
    import dataclasses

    from augur.i18n import resolve_lang
    from augur.personas.base import MarketContext

    names = {f.name for f in dataclasses.fields(MarketContext)}
    kwargs = {k: v for k, v in fields.items() if k in names and k not in ("ticker", "lang")}
    return MarketContext(ticker=canonical_ticker(ticker), lang=resolve_lang(lang), **kwargs)


def build_context(ticker: str, metrics: Optional[Mapping[str, Any]] = None,
                  lang: Any = None, field_map: Optional[Dict[str, str]] = None) -> Any:
    """Manual context when ``metrics`` has any value, else a fetched one.

    ``field_map`` maps short metric names (``gm``, ``mc``) to field names.
    """
    field_map = field_map or {}
    given = {field_map.get(k, k): v for k, v in (metrics or {}).items() if v not in (None, "")}
    if not given:
        return fetch_or_no_data(ticker, lang)
    return manual_context(ticker, lang, **given)


# ---------------------------------------------------------------------------
# Manual metrics from REST query strings (v15)
# ---------------------------------------------------------------------------

#: Numeric fields a REST caller may pass to analyse with its own numbers.
MANUAL_METRIC_FIELDS = (
    "price", "pe", "pb", "revenue_growth", "gross_margins", "operating_margins",
    "roe", "debt_ratio", "fcf", "market_cap", "institutional_ownership",
    "insider_ownership", "current_ratio", "earnings_growth",
)

#: Fields that cannot be negative. A loss-making company has no P/E: the data
#: layer leaves ``pe`` at 0 ("n/a"), so a negative P/E is rejected rather than
#: scored as a cheap stock.
NON_NEGATIVE_METRICS = (
    "price", "pe", "pb", "debt_ratio", "market_cap", "institutional_ownership",
    "insider_ownership", "current_ratio",
)


def provided_metrics(values: Mapping[str, Any]) -> Dict[str, float]:
    """The manual metrics a REST caller actually provided.

    The dashboard form sends ``0`` for an empty field, so on the REST
    surfaces a metric counts as provided when it is present and non-zero.
    Any one provided metric (``?roe=0.3`` alone) switches the request to
    manual data -- the same rule for ``augur api`` and the dashboard.
    """
    out: Dict[str, float] = {}
    for name in MANUAL_METRIC_FIELDS:
        value = values.get(name)
        if value is None or isinstance(value, bool):
            continue
        try:
            num = float(value)
        except (TypeError, ValueError):
            continue
        if num != 0:
            out[name] = num
    return out


def manual_metrics_error(values: Mapping[str, Any]) -> Optional[str]:
    """Why the provided metrics are unusable, or ``None`` when they are fine."""
    import math

    for name, num in provided_metrics(values).items():
        if not math.isfinite(num):
            return f"{name} must be a finite number"
        if name in NON_NEGATIVE_METRICS and num < 0:
            hint = " (omit pe for a loss-making company)" if name == "pe" else ""
            return f"{name} must not be negative{hint}"
    return None
