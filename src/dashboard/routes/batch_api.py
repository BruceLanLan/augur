"""Batch analysis + freshness REST endpoints (data pipeline UI wiring)."""
from __future__ import annotations
from typing import Any, Dict, List

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

router = APIRouter()


class BatchRequest(BaseModel):
    tickers: List[str]
    max_workers: int = 5


def _fetch_batch(body: BatchRequest) -> Dict[str, Any]:
    if not body.tickers or len(body.tickers) > 50:
        raise HTTPException(status_code=400, detail="1-50 tickers required")
    from augur.data import fetch_market_context_batch
    return fetch_market_context_batch(body.tickers, max_workers=body.max_workers)


def _fetch_row(ctx: Any) -> Dict[str, Any]:
    from augur.consensus_display import context_lacks_analysis_data, field_value
    return {
        "ticker": ctx.ticker,
        "data_available": not context_lacks_analysis_data(ctx),
        "price": ctx.price,
        "currency": str(getattr(ctx, "currency", "") or "").upper(),
        "pe": field_value(ctx, "pe"),  # v15: null when not reported
        "sector": ctx.sector,
        "industry": ctx.industry,
        "asset_type": getattr(ctx, "asset_type", "equity") or "equity",
        "data_source": getattr(ctx, "data_source", "unknown"),
        "error": getattr(ctx, "data_error", None),
    }


@router.post("/api/batch/fetch")
def batch_fetch(body: BatchRequest) -> Dict[str, Any]:
    """Fetch market data for up to 50 tickers in parallel (no analysis).

    This is what ``/api/batch/analyze`` did before v15.
    """
    contexts = _fetch_batch(body)
    results = {t: _fetch_row(ctx) for t, ctx in contexts.items()}
    return {"results": results, "count": len(results)}


@router.post("/api/batch/analyze")
def batch_analyze(body: BatchRequest) -> Dict[str, Any]:
    """Fetch and analyse up to 50 tickers (v15: it used to only fetch).

    Each result keeps the fetch fields of ``/api/batch/fetch`` and adds the
    consensus: ``signal``, ``score`` (``null`` when withheld), ``confidence``,
    ``consensus_withheld`` and ``withheld_code``. No data -> withheld
    ``no_data``, never a score from placeholder zeros.
    """
    from augur.consensus_display import consensus_withheld, withheld_code
    from augur.workspace import get_enabled_personas
    from dashboard.deps import get_coordinator

    contexts = _fetch_batch(body)
    coord = get_coordinator()
    results = {}
    for t, ctx in contexts.items():
        row = _fetch_row(ctx)
        try:
            responses = coord.analyze_with_all(ctx, enabled_personas=get_enabled_personas())
            cons = coord.get_consensus(responses, ticker=ctx.ticker, context=ctx)
            withheld = consensus_withheld(cons)
            row.update({
                "signal": "withheld" if withheld else cons.signal.value,
                "score": None if withheld else round(cons.score, 2),
                "confidence": 0.0 if withheld else round(cons.confidence, 3),
                "consensus_withheld": withheld,
                "withheld_code": withheld_code(cons) if withheld else None,
            })
        except Exception as exc:  # one bad ticker must not sink the batch
            row.update({"signal": "error", "score": None, "consensus_withheld": True,
                        "withheld_code": None, "error": row.get("error") or str(exc)})
        results[t] = row
    return {"results": results, "count": len(results)}


@router.get("/api/freshness")
async def freshness_report() -> Dict[str, Any]:
    """Return data freshness report (stale cache entries)."""
    from augur.freshness import FreshnessTracker
    tracker = FreshnessTracker()
    stale = tracker.list_stale()
    return {
        "stale_count": len(stale),
        "stale_items": [
            {"key": r.key, "age_hours": r.age_hours, "max_age_hours": r.max_age_hours}
            for r in stale[:20]
        ],
    }


@router.get("/api/cache/health")
async def cache_health() -> Dict[str, Any]:
    """Return EDGAR cache health statistics."""
    from augur.cache_health import cache_size_report, check_edgar_cache_freshness
    report = cache_size_report()
    stale = check_edgar_cache_freshness()
    report["stale_files"] = len(stale)
    report["stale_sample"] = stale[:10]
    return report
