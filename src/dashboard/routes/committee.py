"""Committee, compare, debate API routes and HTML pages."""

import re
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from augur.consensus_display import shown_score
from augur.rounding import round_half_up
from augur.consensus_display import (
    consensus_record, count_votes, persona_row, withheld_code, withheld_fields, withheld_reason,
)
from augur.consensus_display import field_value as _field_value
from augur.context_builder import fetch_or_no_data
from dashboard.deps import (
    _i18n_context,
    consume_endpoint_token,
    get_coordinator,
    get_registry,
    request_lang,
    templates,
)
from augur.i18n import t
from dashboard.routes.personas import _persona_meta, localize_agent_dicts, localized_agent_name

router = APIRouter()



def _abstained(resp) -> bool:
    """True when a persona abstained because its rules do not apply (e.g. a fund)."""
    return bool((getattr(resp, "metadata", None) or {}).get("not_applicable"))


def committee_opinion(agent_id: str, resp, lang: Optional[str] = None) -> dict:
    """One persona's committee card payload (``agent_name`` localized to
    ``lang`` when given)."""
    name = resp.agent_name if lang is None else localized_agent_name(agent_id, lang, resp.agent_name)
    return {
        "agent_id": agent_id,
        "agent_name": name,
        # An abstainer is not a neutral 5.0 reading: no signal, no score.
        "signal": "abstain" if _abstained(resp) else resp.signal.value,
        "score": None if _abstained(resp) else round_half_up(resp.score, 1),
        "confidence": None if _abstained(resp) else round(resp.confidence, 2),
        "key_findings": [] if _abstained(resp) else resp.key_findings[:2],
        "risks": [] if _abstained(resp) else resp.risks[:1],
        "not_applicable": _abstained(resp),
    }


def committee_verdict(responses: dict, consensus, lang: Optional[str] = None) -> tuple:
    """(opinions, verdict) shared by POST /api/committee and /ws/committee.

    Personas that abstained on a fund are listed last, flagged
    ``not_applicable`` and left out of the vote. When the engine withheld
    the consensus (too few applicable personas) the verdict says so instead
    of reporting the neutral placeholder score as a real reading.
    """
    meta = consensus.metadata or {}
    opinions = sorted(
        (committee_opinion(aid, r, lang) for aid, r in responses.items()),
        key=lambda o: (o["not_applicable"], -(o["score"] or 0.0)),
    )
    voting = [r for r in responses.values() if not _abstained(r)]
    withheld = bool(meta.get("consensus_withheld"))
    position = 0 if withheld else (meta.get("position_sizing", {}) or {}).get("position_pct", 0)
    votes = count_votes(responses)
    verdict = {
        "signal": "withheld" if withheld else consensus.signal.value,
        # Withheld: the engine's 5.0 is a placeholder, not a score.
        "score": None if withheld else shown_score(consensus.score, consensus.signal)[0],
        "confidence": None if withheld else round(consensus.confidence, 2),
        "position_pct": round(position, 1) if position else 0,
        # Deprecated alias (v15), same value; removed in v16.
        "kelly_pct": round(position, 1) if position else 0,
        "vote": {
            "bullish": votes["bullish"],
            "neutral": votes["neutral"],
            "bearish": votes["bearish"],
            "abstained": votes["abstain"],
        },
        "withheld": withheld,
        # "no_data" / "no_personas" / "fund_too_few_applicable"; "" when not withheld.
        "withheld_code": withheld_code(consensus),
        "withheld_reason": withheld_reason(consensus),
        "applicable_count": len(voting),
        "abstained_count": len(responses) - len(voting),
    }
    return opinions, verdict


class CompareBody(BaseModel):
    ticker: str
    agent_ids: List[str]
    lang: str = ""


class DebateBody(BaseModel):
    ticker: str
    agent_ids: List[str]
    lang: str = ""


@router.get("/compare", response_class=HTMLResponse)
async def compare_page(request: Request):
    ctx = {"title": "大师对决", "personas": _persona_meta(request_lang(request))}
    ctx.update(_i18n_context(request=request))
    return templates.TemplateResponse(request=request, name="compare.html", context=ctx)


@router.get("/debate", response_class=HTMLResponse)
async def debate_page(request: Request):
    ctx = {"title": "投资辩论", "personas": _persona_meta(request_lang(request))}
    ctx.update(_i18n_context(request=request))
    return templates.TemplateResponse(request=request, name="debate.html", context=ctx)


@router.get("/hermes-setup", response_class=HTMLResponse)
async def hermes_setup_page(request: Request):
    ctx = {"title": "Hermes Agent 接入指南"}
    ctx.update(_i18n_context(request=request))
    return templates.TemplateResponse(request=request, name="hermes_setup.html", context=ctx)


@router.get("/committee", response_class=HTMLResponse)
async def committee_page(request: Request):
    ctx = {"title": "投资委员会", "personas": _persona_meta(request_lang(request))}
    ctx.update(_i18n_context(request=request))
    return templates.TemplateResponse(request=request, name="committee.html", context=ctx)


@router.get("/performance", response_class=HTMLResponse)
async def performance_page(request: Request):
    ctx = {"title": "大师排行榜"}
    ctx.update(_i18n_context(request=request))
    return templates.TemplateResponse(request=request, name="performance.html", context=ctx)


@router.post("/api/committee")
def api_committee(body: dict, request: Request):
    """Run an investment committee session with selected masters.

    同步 def：fetch_market_context 同步调用 yfinance，且全部投资人的 analyze()
    也是同步执行，async def 会阻塞事件循环——这是「投委会」体验卡死的根因之一。
    """
    ticker = body.get("ticker", "").upper()
    question = body.get("question", "")
    agent_ids = body.get("agents", [])

    if not ticker or not re.match(r'^\^?[A-Za-z0-9.\-]{1,15}$', ticker):
        raise HTTPException(status_code=400, detail="Invalid ticker")
    if not question:
        raise HTTPException(status_code=400, detail="Question is required")

    ctx = fetch_or_no_data(ticker, request_lang(request, body.get("lang")))
    ticker = ctx.ticker  # canonical: 600519 -> 600519.SS

    coord = get_coordinator()
    registry = get_registry()

    if agent_ids:
        responses = coord.analyze_selected(ctx, list(agent_ids))
    else:
        responses = coord.analyze_with_all(ctx)
    consensus = coord.get_consensus(responses, ticker=ticker, context=ctx)

    opinions, verdict = committee_verdict(responses, consensus, ctx.lang)

    result = {
        "status": "ok",
        "ticker": ticker,
        "question": question,
        "opinions": opinions,
        "verdict": verdict,
        **withheld_fields(consensus, ctx),
        "market_data": {
            "price": ctx.price,
            "pe": _field_value(ctx, "pe"),  # v15: null when not reported
            "sector": ctx.sector,
        },
        "session_type": "committee",
        "lang": ctx.lang,
        "agents_used": agent_ids or [a.agent_id for a in registry.get_all()],
    }

    try:
        from augur.history import save_analysis
        history_payload = {
            "ticker": ticker,
            "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "session_type": "committee",
            "question": question,
            "consensus": consensus_record(consensus),
            "agents": [op["agent_name"] for op in opinions],
            "opinions": opinions,
        }
        history_id = save_analysis(ticker, history_payload)
        result["history_id"] = history_id
    except Exception:
        pass

    return result


@router.post("/api/compare")
def api_compare(body: CompareBody, request: Request):
    """同步 def：fetch_market_context 同步调用 yfinance，async def 会阻塞事件循环。"""
    lang = request_lang(request, body.lang)
    if not consume_endpoint_token("api_compare"):
        raise HTTPException(
            status_code=429,
            detail="Compare rate limit exceeded. Please wait and retry.",
        )
    ticker = body.ticker.strip().upper()
    if not re.match(r'^\^?[A-Za-z0-9.\-]{1,15}$', ticker):
        raise HTTPException(status_code=400, detail="Invalid ticker format")
    if len(body.agent_ids) < 2 or len(body.agent_ids) > 5:
        raise HTTPException(status_code=400, detail=t("dashboard.need_2_to_5", lang))
    if len(body.agent_ids) != len(set(body.agent_ids)):
        raise HTTPException(status_code=400, detail=t("dashboard.duplicate_personas", lang))
    registry = get_registry()
    for aid in body.agent_ids:
        if not registry.get(aid):
            raise HTTPException(status_code=404, detail=f"Agent '{aid}' not found")
    ctx = fetch_or_no_data(ticker, lang)
    coord = get_coordinator()
    results = coord.analyze_selected(ctx, list(body.agent_ids))
    if not results:
        # v14.5.2: no data -> no persona readings, only the withheld answer.
        consensus = coord.get_consensus(results, ticker=ctx.ticker, context=ctx)
        return {"ticker": ctx.ticker, "agent_count": 0, "agents": [],
                **withheld_fields(consensus, ctx),
                "lang": ctx.lang, "timestamp": datetime.utcnow().isoformat() + "Z"}
    agents_results = []
    for aid in body.agent_ids:
        result = results.get(aid)
        if result is None:
            agent = registry.get(aid)
            agents_results.append({"agent_id": aid, "agent_name": localized_agent_name(aid, lang, agent.display_name(lang) if hasattr(agent, "display_name") else getattr(agent, "name", aid)), "signal": "error", "score": 0, "confidence": 0, "reasoning": "analysis failed", "key_findings": [], "risks": []})
            continue
        row = localize_agent_dicts([result.to_dict()], lang)[0]
        if persona_row(result)["not_applicable"]:
            # An abstainer (fund) is not a neutral 5.0 reading.
            row.update({"signal": "abstain", "score": None, "confidence": None,
                        "not_applicable": True})
        agents_results.append(row)
    return {"ticker": ctx.ticker, "agent_count": len(agents_results), "agents": agents_results,
            "consensus_withheld": False, "lang": ctx.lang,
            "timestamp": datetime.utcnow().isoformat() + "Z"}


@router.post("/api/debate")
def api_debate(body: DebateBody, request: Request):
    """同步 def：fetch_market_context 同步调用 yfinance，async def 会阻塞事件循环。"""
    lang = request_lang(request, body.lang)
    if not consume_endpoint_token("api_debate"):
        raise HTTPException(
            status_code=429,
            detail="Debate rate limit exceeded. Please wait and retry.",
        )
    ticker = body.ticker.strip().upper()
    if not re.match(r'^\^?[A-Za-z0-9.\-]{1,15}$', ticker):
        raise HTTPException(status_code=400, detail="Invalid ticker format")
    if len(body.agent_ids) < 2 or len(body.agent_ids) > 4:
        raise HTTPException(status_code=400, detail=t("dashboard.need_2_to_4", lang))
    if len(body.agent_ids) != len(set(body.agent_ids)):
        raise HTTPException(status_code=400, detail=t("dashboard.duplicate_personas", lang))
    registry = get_registry()
    for aid in body.agent_ids:
        if not registry.get(aid):
            raise HTTPException(status_code=404, detail=f"Agent '{aid}' not found")
    ctx = fetch_or_no_data(ticker, lang)
    coord = get_coordinator()
    results = coord.analyze_selected(ctx, list(body.agent_ids))
    if not results:
        # v14.5.2: no data -> no rounds, no "the masters are split".
        consensus = coord.get_consensus(results, ticker=ctx.ticker, context=ctx)
        return {"ticker": ctx.ticker, "rounds": [], "summary": withheld_reason(consensus),
                **withheld_fields(consensus, ctx),
                "lang": ctx.lang, "timestamp": datetime.utcnow().isoformat() + "Z"}
    rounds = []
    previous_reasoning = ""
    for i, aid in enumerate(body.agent_ids):
        agent = registry.get(aid)
        try:
            result = results.get(aid)
            if result is None:
                raise RuntimeError("analysis failed")
            if persona_row(result)["not_applicable"]:
                # Abstained (fund): listed, not a vote, no score.
                rounds.append({"agent_id": aid, "agent_name": localized_agent_name(aid, lang, result.agent_name), "signal": "abstain", "score": None, "confidence": None, "not_applicable": True, "reasoning": result.reasoning or "", "round": i + 1})
                continue
            reasoning = result.reasoning or ""
            if i > 0 and previous_reasoning:
                reasoning = t("dashboard.debate_reply_prefix", lang) + reasoning
            rounds.append({"agent_id": aid, "agent_name": localized_agent_name(aid, lang, result.agent_name), "signal": result.signal.value, "score": round_half_up(result.score, 1), "confidence": round(result.confidence, 2), "reasoning": reasoning, "round": i + 1})
            previous_reasoning = result.reasoning or ""
        except Exception as e:
            rounds.append({"agent_id": aid, "agent_name": localized_agent_name(aid, lang, agent.display_name(lang) if hasattr(agent, "display_name") else getattr(agent, "name", aid)), "signal": "error", "score": 0, "confidence": 0, "reasoning": str(e), "round": i + 1})
    signals = [r["signal"] for r in rounds if r["signal"] in ("bullish", "neutral", "bearish")]
    buy_count = sum(1 for s in signals if s == "bullish")
    sell_count = sum(1 for s in signals if s == "bearish")
    if buy_count > sell_count:
        summary = t("dashboard.debate_bullish", lang, n=buy_count, total=len(signals), ticker=ticker)
    elif sell_count > buy_count:
        summary = t("dashboard.debate_bearish", lang, n=sell_count, total=len(signals), ticker=ticker)
    else:
        summary = t("dashboard.debate_split", lang, ticker=ticker)
    return {"ticker": ctx.ticker, "rounds": rounds, "summary": summary, "consensus_withheld": False,
            "abstained": sum(1 for r in rounds if r["signal"] == "abstain"),
            "lang": ctx.lang, "timestamp": datetime.utcnow().isoformat() + "Z"}
