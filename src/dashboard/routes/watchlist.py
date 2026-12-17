"""Watchlist API routes: get, add, remove, run analysis."""

import logging
import re
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from augur.consensus_display import consensus_record, consensus_withheld, persona_abstained
from augur.workspace import get_enabled_personas
from augur.i18n import t, with_lang
from dashboard.deps import _get_rules_engine, get_coordinator, request_lang

logger = logging.getLogger(__name__)

router = APIRouter()


class WatchlistAddBody(BaseModel):
    """Request body for adding ticker to watchlist."""
    ticker: str
    pe: Optional[float] = None
    pb: Optional[float] = None
    roe: Optional[float] = None
    gross_margins: Optional[float] = None
    revenue_growth: Optional[float] = None
    debt_ratio: Optional[float] = None
    fcf: Optional[float] = None
    market_cap: Optional[float] = None
    price: Optional[float] = None
    lang: str = ""


@router.get("/api/watchlist", summary="获取自选股列表")
async def api_get_watchlist(request: Request, lang: str = ""):
    """Get current watchlist from ~/.augur/watchlist.yaml"""
    from augur.cron import load_watchlist
    try:
        config = load_watchlist()
    except FileNotFoundError:
        return {"watchlist": [], "schedule": {}}
    except Exception as e:
        logger.warning("watchlist load failed: %s", e)
        return {
            "watchlist": [],
            "schedule": {},
            "error": "watchlist_unavailable",
            "message": t("dashboard.watchlist_read_failed", request_lang(request, lang), error=e),
        }
    return {
        "watchlist": config.get("watchlist", []),
        "schedule": config.get("schedule", {}),
    }


@router.post("/api/watchlist/add", summary="添加自选股")
async def api_add_to_watchlist(body: WatchlistAddBody, request: Request):
    """Add ticker to watchlist"""
    lang = request_lang(request, body.lang)
    from augur.cron import add_to_watchlist
    if not re.match(r'^\^?[A-Za-z0-9.\-]+$', body.ticker):
        raise HTTPException(status_code=400, detail="Invalid ticker format")
    if len(body.ticker) > 15:
        raise HTTPException(status_code=400, detail="Ticker too long (max 15 characters)")
    metrics = {}
    for field in ["pe", "pb", "roe", "gross_margins", "revenue_growth", "debt_ratio", "fcf", "market_cap", "price"]:
        val = getattr(body, field, None)
        if val is not None:
            metrics[field] = val
    try:
        config = add_to_watchlist(body.ticker.upper(), metrics if metrics else None)
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=t("dashboard.no_write_permission", lang, error=e))
    except OSError as e:
        raise HTTPException(status_code=500, detail=t("dashboard.watchlist_write_failed", lang, error=e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=t("dashboard.watchlist_add_failed", lang, error=e))
    return {"status": "ok", "ticker": body.ticker.upper(), "watchlist": config.get("watchlist", [])}


@router.delete("/api/watchlist/{ticker}", summary="删除自选股")
async def api_remove_from_watchlist(ticker: str, request: Request, lang: str = ""):
    """Remove ticker from watchlist"""
    if not re.match(r'^\^?[A-Za-z0-9.\-]{1,15}$', ticker):
        raise HTTPException(
            status_code=400,
            detail="Invalid ticker format. Use 1-15 alphanumeric characters, dots, or hyphens.",
        )
    from augur.cron import remove_from_watchlist
    removed = remove_from_watchlist(ticker.upper())
    if not removed:
        raise HTTPException(status_code=404, detail=f"Ticker '{ticker.upper()}' not found in watchlist")
    return {"status": "ok", "ticker": ticker.upper(), "message": t("dashboard.watchlist_removed", request_lang(request, lang))}


@router.post("/api/watchlist/run", summary="批量分析自选股")
def api_run_watchlist_analysis(request: Request, lang: str = ""):
    """Run consensus analysis on all watchlist tickers

    ``lang`` (or the UI language cookie) sets the language of the persona /
    consensus text (v14.3); the default stays zh.

    同步 def：对自选股列表里的每个标的都要跑全部投资大师的同步分析，
    标的多时累积耗时不短，async def 会阻塞事件循环。
    """
    import time
    from augur.cron import load_watchlist
    from augur.personas.base import MarketContext

    lang = request_lang(request, lang)
    config = load_watchlist()
    watchlist = config.get("watchlist", [])

    if not watchlist:
        return {"status": "empty", "message": t("dashboard.watchlist_empty", lang), "results": [],
                "lang": lang}

    coordinator = get_coordinator()
    all_results = []
    start_time = time.time()

    for item in watchlist:
        ticker = item.get("ticker", "")
        if not ticker:
            continue

        manual_overrides = {}
        for key in ["pe", "pb", "roe", "gross_margins", "revenue_growth",
                    "debt_ratio", "fcf", "market_cap", "price"]:
            if key in item:
                manual_overrides[key] = item[key]

        # Live-base + manual-override
        try:
            from augur.data import fetch_market_context
            # Copy before the overrides and the language: the fetch cache
            # may hand the same context to other requests.
            ctx = with_lang(fetch_market_context(ticker), lang)
            for key, val in manual_overrides.items():
                setattr(ctx, key, val)
            if manual_overrides and getattr(ctx, "data_source", None) in ("none", "error"):
                # Pinned metrics are the only data: analyse them (same as cron).
                ctx.data_source = "manual"
        except Exception:
            from augur.consensus_display import canonical_ticker
            ctx_kwargs = {"ticker": canonical_ticker(ticker), **manual_overrides}
            # No overrides -> a blank context, withheld as no data (v14.5.2).
            ctx = MarketContext(**ctx_kwargs, lang=lang)
        ticker = ctx.ticker or ticker  # canonical: 600519 -> 600519.SS

        results = coordinator.analyze_with_all(ctx, enabled_personas=get_enabled_personas())
        consensus = coordinator.get_consensus(results, ticker=ticker, context=ctx)
        withheld = consensus_withheld(consensus)
        # Abstaining personas (rules not applicable to a fund) do not vote.
        voting = [r for r in results.values() if not persona_abstained(r)]

        result_item = {
            **consensus_record(consensus),
            "ticker": ticker,
            "consensus_withheld": withheld,
            "agent_count": len(results),
            "buy_count": sum(1 for r in voting if r.signal.value == "bullish"),
            "sell_count": sum(1 for r in voting if r.signal.value == "bearish"),
            "hold_count": sum(1 for r in voting if r.signal.value == "neutral"),
            "abstained_count": len(results) - len(voting),
            "last_run": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S") + "Z",
            "key_findings": consensus.key_findings[:2] if consensus.key_findings else [],
            "position_pct": (0.0 if withheld
                             else consensus.metadata.get("position_sizing", {}).get("position_pct")),
        }
        # Deprecated alias (v15), same value; removed in v16.
        result_item["kelly_pct"] = result_item["position_pct"]
        all_results.append(result_item)

        try:
            from augur.history import save_analysis
            save_analysis(ticker, {
                "consensus": {
                    **consensus_record(consensus),
                    "key_findings": result_item["key_findings"],
                },
                "agent_count": result_item["agent_count"],
                "source": "watchlist",
            })
        except Exception:
            pass

        try:
            engine = _get_rules_engine()
            # A withheld consensus has no score for rules to compare.
            if not withheld and engine.get_rules():
                rule_data = {
                    "ticker": ticker.upper(),
                    "signal": consensus.signal.value,
                    "score": result_item["score"],
                    "confidence": result_item["confidence"],
                    "position_fraction": (result_item.get("position_pct") or 0) / 100,
                    # Deprecated alias (v15) for rules written against it.
                    "kelly_fraction": (result_item.get("position_pct") or 0) / 100,
                    "price": ctx.price,
                    "sector": ctx.sector if hasattr(ctx, "sector") else "",
                }
                engine.evaluate(rule_data)
        except Exception:
            pass

        try:
            from augur.consensus_display import canonical_ticker
            from augur.cron import record_last_signal
            for w_item in watchlist:
                # Canonical match: a "600519" entry is analysed as 600519.SS.
                if canonical_ticker(w_item.get("ticker", "")) == canonical_ticker(ticker):
                    record_last_signal(w_item, consensus, score=result_item["score"])
                    w_item["last_run"] = result_item["last_run"]
                    break
        except Exception:
            pass

    try:
        from augur.cron import save_watchlist
        config["watchlist"] = watchlist
        save_watchlist(config)
    except Exception:
        pass

    return {"status": "ok", "results": all_results, "lang": lang,
            "processing_time_ms": round((time.time() - start_time) * 1000)}
