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
