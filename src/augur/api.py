# -*- coding: utf-8 -*-
"""
augur.api - REST API (FastAPI)

Provides endpoints:
  GET /api/personas - list all personas
  GET /api/analyze/{ticker} - analyze with all agents
  GET /api/persona/{agent_id} - get single persona info
  POST /api/workflow - run multi-step agentic pipeline
  GET /health - health check
"""

import re
import logging
from datetime import datetime, timezone
from typing import Optional

try:
    from fastapi import FastAPI, HTTPException, Request
    from fastapi.responses import JSONResponse
    from fastapi.middleware.cors import CORSMiddleware
    from pydantic import BaseModel, Field
    from starlette.exceptions import HTTPException as StarletteHTTPException
except ImportError:
    raise ImportError("fastapi is required: pip install fastapi uvicorn")

from augur import __version__
from augur.auth import auth_required, authenticate_request

# Ticker pattern: 1-15 alphanumeric, dot, hyphen, or colon (e.g. BRK.B, 0700.HK, BTC-USD)
_TICKER_PATTERN = re.compile(r'^\^?[A-Za-z0-9.\-:]{1,15}$')

from augur.registry import AgentRegistry, DecisionCoordinator
from augur.personas.base import MarketContext
from augur.consensus_display import canonical_ticker, persona_dict
from augur.errors import HTTP_ERROR_ENVELOPE, api_error_response

app = FastAPI(
    title="Augur API",
    description="Multi-agent investment analysis API",
    version=__version__,  # was a stale hard-coded "10.15.1"
)


# Global exception handler: catch unhandled exceptions, return consistent JSON
@app.exception_handler(Exception)
async def global_exception_handler(request, exc: Exception):
    """Catch all unhandled exceptions and return consistent JSON error response."""
    logger = logging.getLogger("augur.api")
    logger.error(f"Unhandled exception on {request.url.path}: {type(exc).__name__}: {exc}")

    code, suggestion = HTTP_ERROR_ENVELOPE[500]
    return JSONResponse(
        status_code=500,
        content=api_error_response(
            detail="Internal server error",
            code=code,
            suggestion=suggestion,
            path=request.url.path,
        ),
    )


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    """Return the standard JSON error envelope for HTTP errors."""
    code, suggestion = HTTP_ERROR_ENVELOPE.get(
        exc.status_code,
        (f"HTTP_{exc.status_code}", "Check the request and try again."),
    )
    detail_text = str(exc.detail) if exc.detail else (
        "Not found" if exc.status_code == 404 else f"HTTP {exc.status_code}"
    )
    return JSONResponse(
        status_code=exc.status_code,
        content=api_error_response(
            detail=detail_text,
            code=code,
            suggestion=suggestion,
            path=request.url.path,
        ),
    )


# CORS: local origins only by default (v15.0.1; was "*"). AUGUR_CORS_ORIGINS
# (shared with the dashboard; AUGUR_CORS_ALLOW_ORIGINS is a deprecated
# fallback) replaces the default, "*" only when set explicitly.
from augur.cors import cors_settings as _cors_settings  # noqa: E402

app.add_middleware(
    CORSMiddleware,
    **_cors_settings(),
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def _refuse_cross_site_writes(request, call_next):
    """A page on another site may not change state here (v15.0.1, augur.cors)."""
    from augur.cors import cross_site_write_refused
    if cross_site_write_refused(request.method, request.headers):
        from fastapi.responses import JSONResponse as _JSON
        return _JSON(status_code=403, content={
            "error": "cross_site_request",
            "detail": "Cross-site write refused: this server only accepts state changes from its own "
                      "pages, allowed CORS origins (AUGUR_CORS_ORIGINS) or non-browser clients."})
    return await call_next(request)


_AUTH_EXEMPT_PATHS = {"/health"}


@app.middleware("http")
async def api_auth_middleware(request: Request, call_next):
    """Enforce Bearer token or JWT on /api/* when AUGUR_API_TOKEN or multi-user is set."""
    if request.url.path.startswith("/api/") and request.url.path not in _AUTH_EXEMPT_PATHS:
        if auth_required():
            ok, _mode = authenticate_request(request)
            if not ok:
                code, suggestion = HTTP_ERROR_ENVELOPE[401]
                return JSONResponse(
                    status_code=401,
                    content=api_error_response(
                        detail="Authentication required",
                        code=code,
                        suggestion=suggestion,
                        path=request.url.path,
                    ),
                )
    return await call_next(request)

_registry: Optional[AgentRegistry] = None
_coordinator: Optional[DecisionCoordinator] = None
_registry_key: Optional[tuple] = None


def _enabled_key() -> tuple:
    try:
        from augur.workspace import get_enabled_personas
        return tuple(get_enabled_personas())
    except Exception:
        return ()


def get_registry() -> AgentRegistry:
    """Registry for the active profile's ``enabled_personas``.

    ``AgentRegistry`` loads only the enabled personas, so a registry built
    once at startup kept the startup selection forever (v14.5.2): it is now
    rebuilt when the active profile's ``enabled_personas`` changes
    (``augur.workspace`` re-reads workspace.yaml when another process saves it).
    """
    global _registry, _coordinator, _registry_key
    key = _enabled_key()
    if _registry is None or key != _registry_key:
        _registry = AgentRegistry()
        _coordinator = None
        _registry_key = key
    return _registry


def get_coordinator() -> DecisionCoordinator:
    global _coordinator
    registry = get_registry()
    if _coordinator is None or _coordinator.registry is not registry:
        _coordinator = DecisionCoordinator(registry)
    return _coordinator


@app.get("/api/personas")
async def list_personas():
    """List all investor personas"""
    registry = get_registry()
    return {
        "status": "ok",
        "count": len(registry.get_all()),
        "personas": [agent.to_dict() for agent in registry.get_all()],
    }


@app.get("/api/analyze/{ticker}")
async def analyze_ticker(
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
    """Analyze a ticker with all agents and return consensus.

    Auto-fetches live data from yfinance when no metrics are provided. Any
    one non-zero metric (``?roe=0.3``) switches to manual data -- the same
    rule as the dashboard (v15; only six metrics counted before, and a
    negative P/E switched to manual and scored zeros). Negative values for
    price / pe / pb / market cap / ratios are rejected with 400.
    """
    if not _TICKER_PATTERN.match(ticker):
        raise HTTPException(status_code=400, detail="Invalid ticker format. Use 1-15 alphanumeric characters, dots, or hyphens.")

    from augur.context_builder import manual_metrics_error, provided_metrics
    from augur.i18n import with_lang

    metrics = dict(
        price=price, pe=pe, pb=pb, revenue_growth=revenue_growth,
        gross_margins=gross_margins, operating_margins=operating_margins, roe=roe,
        debt_ratio=debt_ratio, fcf=fcf, market_cap=market_cap,
        institutional_ownership=institutional_ownership,
        insider_ownership=insider_ownership, current_ratio=current_ratio,
        earnings_growth=earnings_growth,
    )
    bad = manual_metrics_error(metrics)
    if bad:
        raise HTTPException(status_code=400, detail=f"Invalid metric: {bad}")
    has_metrics = bool(provided_metrics(metrics))
    data_source = "manual"

    if not has_metrics and auto_fetch:
        from augur.context_builder import fetch_or_no_data
        ctx = fetch_or_no_data(ticker, lang)
        # "none"/"error" when nothing could be fetched (was always "yfinance").
        data_source = getattr(ctx, "data_source", None) or "yfinance"
    else:
        ctx = MarketContext(
            ticker=canonical_ticker(ticker),
            price=price,
            pe=pe,
            pb=pb,
            revenue_growth=revenue_growth,
            gross_margins=gross_margins,
            operating_margins=operating_margins,
            roe=roe,
            debt_ratio=debt_ratio,
            fcf=fcf,
            market_cap=market_cap,
            institutional_ownership=institutional_ownership,
            insider_ownership=insider_ownership,
            current_ratio=current_ratio,
            earnings_growth=earnings_growth,
            sector=sector,
            industry=industry,
        )
        ctx = with_lang(ctx, lang)

    coord = get_coordinator()
    agent_responses = coord.analyze_with_all(ctx)
    consensus_resp = coord.get_consensus(
        agent_responses,
        ticker=ctx.ticker,
        context=ctx,
    )

    return {
        "status": "ok",
        "ticker": ctx.ticker,
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "data_source": data_source,
        "lang": ctx.lang,
        "consensus": consensus_resp.to_dict(),
        **_withheld_fields(consensus_resp, ctx),
        "agents": [persona_dict(r) for r in agent_responses.values()],
        "agent_count": len(agent_responses),
    }


def _withheld_fields(consensus, ctx) -> dict:
    """Top-level withheld flags (v14.5), same keys as the dashboard API."""
    from augur.consensus_display import withheld_fields
    out = withheld_fields(consensus, ctx)
    out.pop("data_source", None)  # top-level data_source is set by the endpoint
    return out


@app.get("/api/persona/{agent_id}")
async def get_persona(agent_id: str):
    """Get single persona details"""
    agent = get_registry().get(agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail=f"Persona '{agent_id}' not found")
    return agent.to_dict()


class WorkflowRequest(BaseModel):
    ticker: str = Field(..., description="Stock ticker symbol (e.g. AAPL, NVDA)")
    steps: str = Field(
        default="",
        description=(
            "Comma-separated steps: fetch, analyze, consensus, committee, debate, sentiment. "
            "Empty follows the active terminal layout preset."
        ),
    )
    agents: str = Field(default="", description="Optional comma-separated agent IDs")
    question: str = Field(default="", description="Optional question for committee step")


@app.post("/api/workflow")
async def run_workflow_endpoint(body: WorkflowRequest):
    """Run a multi-step agentic analysis workflow."""
    if not _TICKER_PATTERN.match(body.ticker):
        raise HTTPException(
            status_code=400,
            detail="Invalid ticker format. Use 1-15 alphanumeric characters, dots, or hyphens.",
        )

    try:
        from augur.workflow import run_workflow
        result = run_workflow(
            body.ticker,
            steps=body.steps,
            agents=body.agents,
            question=body.question,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logging.exception("Workflow failed for %s", body.ticker)
        raise HTTPException(status_code=500, detail=f"Workflow failed: {e}")

    return {
        "status": "ok",
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        **result,
    }


@app.get("/health")
async def health():
    """Health check"""
    return {"status": "ok", "version": __version__, "agents": len(get_registry().get_all())}
