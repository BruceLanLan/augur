"""Analysis API routes: scanner, analyze, report.

All heavy-LLM routes are sync ``def`` so Starlette dispatches them to the
thread-pool instead of blocking the event loop.
"""

import re
import threading
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from augur.consensus_display import shown_score
from augur.rounding import round_half_up
from augur.consensus_display import (
    NO_DATA_SOURCES, canonical_ticker, consensus_withheld, field_value, no_data_context,
    persona_abstained, persona_dict, withheld_code, withheld_reason,
)
from augur.i18n import resolve_lang, with_lang
from augur.personas.base import MarketContext
from augur.report import generate_report
from augur.workspace import get_enabled_personas
from dashboard.etf_overview import build_etf_overview
from dashboard.deps import _check_rate_limit, _get_rules_engine, get_coordinator
from dashboard.routes.personas import localize_agent_dicts

router = APIRouter()


def _build_api_provenance(
    ticker: str,
    data_source: str,
    personas_enabled: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Build a lightweight provenance dict for REST API responses."""
    from augur import __version__
    from datetime import datetime, timezone

    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    source_map = {
        "yfinance": "live",
        "finnhub": "live",
        "alphavantage": "live",
        "stooq": "live",
        # v15.0.1: numbers the caller typed in are manual input, not demo data.
        "manual": "manual",
        "fallback": "demo",
        "cached": "replay",
        "none": "unavailable",
        "error": "unavailable",
    }
    if data_source in NO_DATA_SOURCES:
        freshness = "unavailable"
    elif data_source in ("fallback", "cached"):
        freshness = "stale"
    else:
        freshness = "fresh"

    return {
        "analysis_as_of": now,
        "data_source": source_map.get(data_source, data_source),
        "freshness": freshness,
        "schema_version": __version__,
        "code_version": __version__,
        "personas_enabled": personas_enabled or [],
        "personas_skipped": {},
        "missing_fields": {},
        "degraded_fields": {},
        "calibration_status": "raw",
    }


def _withheld_fields(consensus) -> Dict[str, Any]:
    """``consensus_withheld`` (always) plus ``withheld_code`` / ``withheld_reason``
    when withheld."""
    if not consensus_withheld(consensus):
        return {"consensus_withheld": False}
    return {
        "consensus_withheld": True,
        "withheld_code": withheld_code(consensus),
        "withheld_reason": withheld_reason(consensus),
    }


# ============ Scanner API ============

class ScannerRunBody(BaseModel):
    tickers: List[str] = []
    preset: Optional[str] = None


SCANNER_PRESETS = {
    "tech_giants": ["AAPL", "NVDA", "MSFT", "GOOGL", "TSLA", "META", "AMZN", "AMD"],
    "china_stocks": ["BABA", "PDD", "JD", "BIDU", "NIO", "LI", "XPEV"],
    "crypto": ["BTC-USD", "ETH-USD", "SOL-USD", "DOGE-USD"],
}


@router.post("/api/scanner/run", summary="批量扫描标的评分")
async def api_scanner_run(body: ScannerRunBody):
    """批量扫描标的，返回所有大师评分矩阵"""
    tickers = body.tickers
    if body.preset and body.preset in SCANNER_PRESETS:
        tickers = SCANNER_PRESETS[body.preset]

    if not tickers:
        raise HTTPException(status_code=400, detail="No tickers provided")

    seen_upper: set = set()
    deduped: List[str] = []
    for t in tickers:
        upper = t.upper()
        if upper not in seen_upper:
            seen_upper.add(upper)
            deduped.append(t)
    tickers = deduped

    if len(tickers) > 20:
        raise HTTPException(status_code=400, detail="Maximum 20 tickers per scan")

    for t in tickers:
        if not re.match(r'^\^?[A-Za-z0-9.\-]{1,15}$', t):
            raise HTTPException(status_code=400, detail=f"Invalid ticker: {t}")

    coord = get_coordinator()
    results = []
    error_tickers: List[str] = []
    for ticker in tickers:
        try:
            try:
                from augur.data import fetch_market_context
                ctx = fetch_market_context(ticker)
            except Exception as exc:
                ctx = no_data_context(ticker, f"fetch failed: {exc}")
            agent_responses = coord.analyze_with_all(ctx, enabled_personas=get_enabled_personas())
            consensus = coord.get_consensus(agent_responses, ticker=ctx.ticker, context=ctx)
            agents_data = []
            for agent_id, resp in agent_responses.items():
                abstained = persona_abstained(resp)
                agents_data.append({
                    "agent_id": agent_id,
                    # An abstainer (fund) has no reading: no signal, no score.
                    "signal": "abstain" if abstained else resp.signal.value,
                    "score": None if abstained else round_half_up(resp.score, 1),
                    "not_applicable": abstained,
                })
            results.append({
                "ticker": ctx.ticker,
                "consensus_signal": consensus.signal.value,
                "consensus_score": shown_score(consensus.score, consensus.signal)[0],
                # When set, consensus_score is the engine's 5.0 placeholder.
                "consensus_withheld": consensus_withheld(consensus),
                "withheld_code": withheld_code(consensus),
                "agents": agents_data,
            })
        except Exception as e:
            error_tickers.append(ticker.upper())
            results.append({
                "ticker": ticker.upper(),
                "consensus_signal": "error",
                "consensus_score": 0,
                "agents": [],
                "error": {
                    "status": "error",
                    "detail": f"Scanner failed for {ticker.upper()}: {e}",
                    "code": "SCAN_FAILED",
                    "suggestion": "Verify the ticker is valid and the data source is reachable, then retry.",
                },
            })

    response: Dict[str, Any] = {"status": "ok", "results": results, "count": len(results)}
    if error_tickers:
        response["errors"] = error_tickers
    return response


# ============ Analyze API ============

@router.get("/api/analyze/{ticker}", summary="分析指定标的")
def analyze_ticker(
    ticker: str,
    price: float = 0,
    pe: float = 0,
    pb: float = 0,
    revenue_growth: float = 0,
    gross_margins: float = 0,
    operating_margins: float = 0,
    roe: float = 0,
    debt_ratio: float = 0,
    fcf: float = 0,
    market_cap: float = 0,
    institutional_ownership: float = 0,
    insider_ownership: float = 0,
    current_ratio: float = 0,
    earnings_growth: float = 0,
    sector: str = "",
    industry: str = "",
    auto_fetch: bool = True,
    lang: str = "",
):
    """
    使用所有18位投资大师分析指定标的

    基本用法: GET /api/analyze/AAPL (自动获取实时数据)
    手动指标: GET /api/analyze/AAPL?price=210&pe=32&gross_margins=0.46

    同步 def：fetch_market_context 同步调用 yfinance，且 18 位投资大师的
    分析也是同步执行，async def 会在此期间阻塞事件循环——这正是「投委会」
    和「深度报告」体验卡死的根因之一。
    """
    if not re.match(r'^\^?[A-Za-z0-9.\-]{1,15}$', ticker):
        raise HTTPException(status_code=400, detail="Invalid ticker format. Use 1-15 alphanumeric characters, dots, or hyphens.")

    if len(sector) > 100:
        raise HTTPException(status_code=400, detail="Sector too long (max 100 characters).")
    if len(industry) > 100:
        raise HTTPException(status_code=400, detail="Industry too long (max 100 characters).")

    if not _check_rate_limit(ticker):
        raise HTTPException(status_code=429, detail="Rate limit exceeded. Max 30 requests per minute per ticker.")

    # v15: one rule with `augur api` -- any non-zero metric means manual data
    # (a lone current_ratio used to be ignored, and pe=-5 silently fell
    # through to a live fetch); negative price/pe/pb/... is a 400.
    from augur.context_builder import manual_metrics_error, provided_metrics
    _metrics = dict(
        price=price, pe=pe, pb=pb, revenue_growth=revenue_growth,
        gross_margins=gross_margins, operating_margins=operating_margins, roe=roe,
        debt_ratio=debt_ratio, fcf=fcf, market_cap=market_cap,
        institutional_ownership=institutional_ownership,
        insider_ownership=insider_ownership, current_ratio=current_ratio,
        earnings_growth=earnings_growth,
    )
    _bad = manual_metrics_error(_metrics)
    if _bad:
        raise HTTPException(status_code=400, detail=f"Invalid metric: {_bad}")
    has_user_metrics = bool(provided_metrics(_metrics))

    data_source = "manual"

    if not has_user_metrics and auto_fetch:
        try:
            from augur.data import fetch_market_context
            ctx = fetch_market_context(ticker)
            # The provider that actually served the data, or "none"/"error"
            # when nothing could be fetched (was always "yfinance").
            data_source = getattr(ctx, "data_source", None) or "yfinance"
        except (ImportError, Exception) as exc:
            # No user metrics on this path, so the fallback context is empty:
            # tag it so the engine withholds instead of scoring zeros.
            # (The response keeps data_source="fallback" for old clients.)
            data_source = "fallback"
            ctx = MarketContext(
                ticker=canonical_ticker(ticker),
                price=price, pe=pe, pb=pb,
                revenue_growth=revenue_growth, gross_margins=gross_margins,
                operating_margins=operating_margins, roe=roe,
                debt_ratio=debt_ratio, fcf=fcf, market_cap=market_cap,
                institutional_ownership=institutional_ownership,
                insider_ownership=insider_ownership,
                current_ratio=current_ratio, earnings_growth=earnings_growth,
                sector=sector, industry=industry,
            )
            ctx.data_source = "none"
            ctx.data_error = f"fetch failed: {exc}"
    else:
        ctx = MarketContext(
            ticker=canonical_ticker(ticker),
            price=price, pe=pe, pb=pb,
            revenue_growth=revenue_growth, gross_margins=gross_margins,
            operating_margins=operating_margins, roe=roe,
            debt_ratio=debt_ratio, fcf=fcf, market_cap=market_cap,
            institutional_ownership=institutional_ownership,
            insider_ownership=insider_ownership,
            current_ratio=current_ratio, earnings_growth=earnings_growth,
            sector=sector, industry=industry,
        )

    # UI language (zh/en; ja/ko fall back to en). Copy: never mutate a
    # context the fetch cache may share with other requests.
    ctx = with_lang(ctx, lang)
    # Canonical symbol from the data layer (600519 -> 600519.SS), so history
    # and learning records do not split between the two spellings.
    ticker = ctx.ticker or ticker.upper()
    coord = get_coordinator()
    agent_responses = coord.analyze_with_all(ctx, enabled_personas=get_enabled_personas())
    consensus_resp = coord.get_consensus(
        agent_responses,
        ticker=ticker.upper(),
        context=ctx,
    )

    response = {
        "status": "ok",
        "ticker": ticker.upper(),
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "data_source": data_source,
        "lang": ctx.lang,
        # v15: a field the source did not report is null, not 0
        # (field_availability; e.g. an ETF has no P/E, P/B or ROE).
        "market_data": {
            "price": ctx.price,
            "pe": field_value(ctx, "pe"),
            "pb": field_value(ctx, "pb"),
            "roe": field_value(ctx, "roe"),
            "gross_margins": field_value(ctx, "gross_margins"),
            "sector": ctx.sector,
            "industry": ctx.industry,
            "business_summary": ctx.business_summary,
            "market_cap": field_value(ctx, "market_cap"),
            "fcf": field_value(ctx, "fcf"),
            "revenue_growth": field_value(ctx, "revenue_growth"),
            "debt_ratio": field_value(ctx, "debt_ratio"),
            "asset_type": getattr(ctx, "asset_type", "equity") or "equity",
            # price is in the trading currency; market_cap/fcf are USD
            "currency": (getattr(ctx, "currency", "") or "USD").upper(),
            "company_name": getattr(ctx, "company_name", "") or "",
        },
        # None for equities; the stock page renders the ETF card only when set.
        "etf_overview": build_etf_overview(ctx),
        "consensus": consensus_resp.to_dict(),
        # v14.5: top-level withheld flags, so a client need not dig into
        # consensus.metadata. withheld_code is stable ("no_data" /
        # "fund_too_few_applicable"); withheld_reason is localized text.
        **_withheld_fields(consensus_resp),
        "divergence": consensus_resp.metadata.get("divergence"),
        # Localized display names (agent_id stays the stable key).
        "agents": localize_agent_dicts([persona_dict(r) for r in agent_responses.values()], ctx.lang),
        "agent_count": len(agent_responses),
    }

    if getattr(ctx, "data_error", None):
        response["data_error"] = ctx.data_error
    if data_source == "fallback":
        response["data_note"] = "Auto-fetch failed, using provided parameters"

    # Fire-and-forget rules evaluation (errors silently ignored)
    try:
        engine = _get_rules_engine()
        # A withheld consensus has no score for rules to compare.
        if not consensus_withheld(consensus_resp) and engine.get_rules():
            rule_data = {
                "ticker": ticker.upper(),
                "signal": consensus_resp.signal.value,
                "score": consensus_resp.score,
                "confidence": consensus_resp.confidence,
                # v15: AgentResponse never had ``kelly_fraction``; the
                # AttributeError was swallowed, so rules never ran here.
                "position_fraction": (consensus_resp.metadata or {}).get("position_pct", 0.0) / 100,
                "kelly_fraction": (consensus_resp.metadata or {}).get("position_pct", 0.0) / 100,
                "price": ctx.price,
                "sector": ctx.sector,
            }
            threading.Thread(target=engine.evaluate, args=(rule_data,), daemon=True).start()
    except Exception:
        pass

    # Attach provenance metadata
    try:
        personas = get_enabled_personas() or None
        response["provenance"] = _build_api_provenance(
            ticker,
            data_source,
            personas_enabled=personas,
        )
    except Exception:
        response["provenance"] = None

    return response


# ============ Report API ============

@router.get("/api/report/{ticker}", summary="生成深度分析报告 / 综合研究报告",
            operation_id="get_research_report")
def report_ticker(
    ticker: str,
    price: float = 0,
    pe: float = 0,
    pb: float = 0,
    revenue_growth: float = 0,
    gross_margins: float = 0,
    operating_margins: float = 0,
    roe: float = 0,
    debt_ratio: float = 0,
    fcf: float = 0,
    market_cap: float = 0,
    institutional_ownership: float = 0,
    insider_ownership: float = 0,
    current_ratio: float = 0,
    earnings_growth: float = 0,
    sector: str = "",
    industry: str = "",
    auto_fetch: bool = True,
    lang: str = "",
    format: Optional[str] = None,
):
    """
    生成深度分析报告（Markdown格式）

    基本用法: GET /api/report/AAPL (自动获取实时数据)
    手动指标: GET /api/report/AAPL?price=210&pe=32&auto_fetch=false

    ``format=markdown`` / ``format=json`` (v15): the aggregated research
    report (consensus, disagreement, change ledger, thesis updates,
    scorecard, provenance, open questions) built from saved records --
    ``{"ticker", "markdown"}`` or the report's JSON. Without ``format`` the
    live deep report the dashboard uses (``{"status", "report", ...}``).
    Until v15 a second handler for this path was documented in OpenAPI but
    never reached.

    同步 def：fetch_market_context 同步调用 yfinance，且 18 位投资大师的
    分析也是同步执行，async def 会阻塞事件循环——这是「深度报告」加载卡死的根因之一。
    """
    if not re.match(r'^\^?[A-Za-z0-9.\-]{1,15}$', ticker):
        raise HTTPException(status_code=400, detail="Invalid ticker format. Use 1-15 alphanumeric characters, dots, or hyphens.")

    if len(sector) > 100:
        raise HTTPException(status_code=400, detail="Sector too long (max 100 characters).")
    if len(industry) > 100:
        raise HTTPException(status_code=400, detail="Industry too long (max 100 characters).")

    if format is not None:
        return _research_report(ticker, format)

    if not _check_rate_limit(ticker):
        raise HTTPException(status_code=429, detail="Rate limit exceeded. Max 30 requests per minute per ticker.")

    # v15: one rule with `augur api` -- any non-zero metric means manual data
    # (a lone current_ratio used to be ignored, and pe=-5 silently fell
    # through to a live fetch); negative price/pe/pb/... is a 400.
    from augur.context_builder import manual_metrics_error, provided_metrics
    _metrics = dict(
        price=price, pe=pe, pb=pb, revenue_growth=revenue_growth,
        gross_margins=gross_margins, operating_margins=operating_margins, roe=roe,
        debt_ratio=debt_ratio, fcf=fcf, market_cap=market_cap,
        institutional_ownership=institutional_ownership,
        insider_ownership=insider_ownership, current_ratio=current_ratio,
        earnings_growth=earnings_growth,
    )
    _bad = manual_metrics_error(_metrics)
    if _bad:
        raise HTTPException(status_code=400, detail=f"Invalid metric: {_bad}")
    has_user_metrics = bool(provided_metrics(_metrics))

    data_source = "manual"

    if not has_user_metrics and auto_fetch:
        try:
            from augur.data import fetch_market_context
            ctx = fetch_market_context(ticker)
            # The provider that actually served the data, or "none"/"error"
            # when nothing could be fetched (was always "yfinance").
            data_source = getattr(ctx, "data_source", None) or "yfinance"
        except (ImportError, Exception) as exc:
            # No user metrics on this path, so the fallback context is empty:
            # tag it so the engine withholds instead of scoring zeros.
            # (The response keeps data_source="fallback" for old clients.)
            data_source = "fallback"
            ctx = MarketContext(
                ticker=canonical_ticker(ticker),
                price=price, pe=pe, pb=pb,
                revenue_growth=revenue_growth, gross_margins=gross_margins,
                operating_margins=operating_margins, roe=roe,
                debt_ratio=debt_ratio, fcf=fcf, market_cap=market_cap,
                institutional_ownership=institutional_ownership,
                insider_ownership=insider_ownership,
                current_ratio=current_ratio, earnings_growth=earnings_growth,
                sector=sector, industry=industry,
            )
            ctx.data_source = "none"
            ctx.data_error = f"fetch failed: {exc}"
    else:
        ctx = MarketContext(
            ticker=canonical_ticker(ticker),
            price=price, pe=pe, pb=pb,
            revenue_growth=revenue_growth, gross_margins=gross_margins,
            operating_margins=operating_margins, roe=roe,
            debt_ratio=debt_ratio, fcf=fcf, market_cap=market_cap,
            institutional_ownership=institutional_ownership,
            insider_ownership=insider_ownership,
            current_ratio=current_ratio, earnings_growth=earnings_growth,
            sector=sector, industry=industry,
        )

    # UI language (zh/en; ja/ko fall back to en). Copy: never mutate a
    # context the fetch cache may share with other requests.
    ctx = with_lang(ctx, lang)
    # Canonical symbol from the data layer (600519 -> 600519.SS), so history
    # and learning records do not split between the two spellings.
    ticker = ctx.ticker or ticker.upper()
    coord = get_coordinator()
    agent_responses = coord.analyze_with_all(ctx, enabled_personas=get_enabled_personas())
    consensus_resp = coord.get_consensus(
        agent_responses,
        ticker=ticker.upper(),
        context=ctx,
    )

    report = generate_report(ticker.upper(), ctx, agent_responses, consensus_resp)

    try:
        personas = get_enabled_personas() or None
        provenance = _build_api_provenance(
            ticker,
            data_source,
            personas_enabled=personas,
        )
    except Exception:
        provenance = None

    return {
        "status": "ok",
        "ticker": ticker.upper(),
        "report": report,
        "lang": ctx.lang,
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "data_source": data_source,
        "provenance": provenance,
        # lets the report page show WITHHELD instead of a parsed HOLD 5.0
        **_withheld_fields(consensus_resp),
        **({"data_error": ctx.data_error} if getattr(ctx, "data_error", None) else {}),
    }


def _research_report(ticker: str, fmt: str) -> Any:
    """Aggregated research report from saved records (``format=`` given)."""
    from fastapi.responses import JSONResponse
    import json as _json

    from augur.research_report import ResearchReportBuilder

    fmt = (fmt or "").strip().lower()
    if fmt not in ("markdown", "json"):
        raise HTTPException(status_code=400, detail="format must be 'markdown' or 'json'")
    t = canonical_ticker(ticker)
    report = ResearchReportBuilder().build(t)
    if fmt == "json":
        return JSONResponse(content=_json.loads(report.to_json()))
    return {"ticker": t, "markdown": report.to_markdown()}


@router.post("/api/report/{ticker}", summary="从已有数据生成报告")
async def generate_report_from_data(ticker: str, request: Request):
    """Generate report from pre-computed analysis data (avoids re-running agents)."""
    if not re.match(r'^\^?[A-Za-z0-9.\-]{1,15}$', ticker):
        raise HTTPException(status_code=400, detail="Invalid ticker format.")

    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON body")

    from augur.personas.base import AgentResponse, SignalType

    consensus_data = body.get("consensus", {})
    agents_data = body.get("agents", [])
    market_data = body.get("market_data", {})

    ctx = MarketContext(
        ticker=ticker.upper(),
        price=market_data.get("price", 0),
        pe=market_data.get("pe", 0),
        pb=market_data.get("pb", 0),
        roe=market_data.get("roe", 0),
        gross_margins=market_data.get("gross_margins", 0),
        operating_margins=market_data.get("operating_margins", 0),
        revenue_growth=market_data.get("revenue_growth", 0),
        debt_ratio=market_data.get("debt_ratio", 0),
        fcf=market_data.get("fcf", 0),
        market_cap=market_data.get("market_cap", 0),
        sector=market_data.get("sector", ""),
        industry=market_data.get("industry", ""),
        currency=market_data.get("currency", "") or "",
        company_name=market_data.get("company_name", "") or "",
        lang=resolve_lang(body.get("lang") or request.query_params.get("lang")),
    )
    # Funds: without asset_type/etf the report fell back to an "EQUITY"
    # header with every ETF field unknown. The overview card payload carries
    # the profile fields the report needs.
    asset_type = str(market_data.get("asset_type") or "").lower()
    if asset_type and asset_type != "equity":
        ctx.asset_type = asset_type
        overview = body.get("etf_overview") or {}
        ctx.etf = {k: v for k, v in overview.items()
                   if v is not None and k not in ("asset_type", "currency")}

    signal_map = {
        "bullish": SignalType.BULLISH,
        "neutral": SignalType.NEUTRAL,
        "bearish": SignalType.BEARISH,
        "error": SignalType.ERROR,
    }
    results = {}
    for agent_data in agents_data:
        agent_id = agent_data.get("agent_id", "")
        results[agent_id] = AgentResponse(
            agent_id=agent_id,
            agent_name=agent_data.get("agent_name", agent_id),
            signal=signal_map.get(agent_data.get("signal", "neutral"), SignalType.NEUTRAL),
            confidence=agent_data.get("confidence", 0),
            score=agent_data.get("score", 0),
            reasoning=agent_data.get("reasoning", ""),
            key_findings=agent_data.get("key_findings", []),
            risks=agent_data.get("risks", []),
            metadata=agent_data.get("metadata", {}),
        )

    consensus_resp = AgentResponse(
        agent_id="consensus",
        agent_name="Multi-Agent Consensus",
        signal=signal_map.get(consensus_data.get("signal", "neutral"), SignalType.NEUTRAL),
        confidence=consensus_data.get("confidence", 0),
        score=consensus_data.get("score", 0),
        reasoning=consensus_data.get("reasoning", ""),
        key_findings=consensus_data.get("key_findings", []),
        risks=consensus_data.get("risks", []),
        metadata=consensus_data.get("metadata", {}),
    )

    # Keep the no-data tag of the analysis this report is built from.
    if body.get("data_source") in NO_DATA_SOURCES:
        ctx.data_source = body["data_source"]
        if body.get("data_error"):
            ctx.data_error = str(body["data_error"])

    report_md = generate_report(ticker.upper(), ctx, results, consensus_resp)

    return {
        "status": "ok",
        "ticker": ticker.upper(),
        "report": report_md,
        "lang": ctx.lang,
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "data_source": "cached",
        **_withheld_fields(consensus_resp),
    }
