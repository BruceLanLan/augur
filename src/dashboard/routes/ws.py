"""WebSocket routes: analyze, committee, prices, workflow."""

import json
import re
import time as _time
from typing import Any, Dict, List, Optional

from fastapi import WebSocket, WebSocketDisconnect
from fastapi.concurrency import run_in_threadpool

from augur.rounding import round_half_up
from augur.auth import authenticate_websocket
from augur.consensus_display import (
    consensus_record,
    consensus_withheld,
    context_lacks_analysis_data,
    count_votes,
    persona_abstained,
    persona_row,
    withheld_code,
    withheld_fields,
    withheld_reason,
)
from dashboard.deps import _save_history_safe, get_coordinator, get_registry
from dashboard.routes.personas import localized_agent_name

from fastapi import APIRouter

router = APIRouter()


def _ws_api_token_ok(websocket: WebSocket) -> bool:
    """WebSocket handshake bypasses HTTP middleware; enforce auth here."""
    return authenticate_websocket(websocket)


# ============ Price streamer singleton ============

_price_streamer = None


def _get_price_streamer():
    global _price_streamer
    if _price_streamer is None:
        from augur.streaming import PriceStreamer
        _price_streamer = PriceStreamer(interval=60.0)
    return _price_streamer


# ============ WebSocket handlers ============

async def _stream_personas(websocket: WebSocket, coord, ctx, agents, extra=None) -> dict:
    """Run ``agents`` one at a time through the coordinator's persona entry
    (``analyze_selected``) and stream one ``agent`` message per reading.

    A context without data runs nobody (v14.5.2): no ``agent`` message is
    sent and ``{}`` comes back, so the consensus that follows is withheld.
    Abstainers (fund) are sent with ``signal="abstain"`` and no score.
    """
    from augur.consensus_display import persona_row

    total = len(agents)
    responses = {}
    for i, agent in enumerate(agents, 1):
        aid = agent.agent_id
        try:
            got = await run_in_threadpool(coord.analyze_selected, ctx, [aid])
        except Exception as e:
            got = {"__error__": e}
        if not got:
            return {}  # no analysable data: nobody runs
        result = got.get(aid)
        if result is None:
            name = localized_agent_name(aid, ctx.lang, agent.display_name(ctx.lang) if hasattr(agent, "display_name") else getattr(agent, "name", aid))
            await websocket.send_json({"type": "agent", "agent_id": aid, "agent_name": name,
                                       "signal": "error", "score": None, "confidence": None,
                                       "progress": f"{i}/{total}"})
            continue
        responses[aid] = result
        row = persona_row(result)
        await websocket.send_json({
            "type": "agent",
            "agent_id": aid,
            "agent_name": localized_agent_name(aid, ctx.lang, result.agent_name),
            "signal": row["signal"],
            "score": None if row["score"] is None else round_half_up(row["score"], 1),
            "confidence": None if row["confidence"] is None else round(row["confidence"], 2),
            "not_applicable": row["not_applicable"],
            **(extra(result) if extra else {}),
            "progress": f"{i}/{total}",
        })
    return responses


@router.websocket("/ws/analyze/{ticker}")
async def ws_analyze(websocket: WebSocket, ticker: str):
    if not _ws_api_token_ok(websocket):
        await websocket.close(code=1008, reason="Unauthorized")
        return
    if not re.match(r'^\^?[A-Za-z0-9.\-]{1,15}$', ticker):
        await websocket.close(code=1008, reason="Invalid ticker format")
        return
    await websocket.accept()
    try:
        # ``?lang=en`` (or the UI cookie) picks the analysis language.
        from augur.context_builder import fetch_or_no_data
        from dashboard.deps import request_lang
        ctx = await run_in_threadpool(fetch_or_no_data, ticker, request_lang(websocket))
        ticker = ctx.ticker  # canonical: 600519 -> 600519.SS
        coord = get_coordinator()
        agent_responses = await _stream_personas(websocket, coord, ctx, get_registry().get_all(),
                                                 extra=lambda r: {"reasoning": r.reasoning})
        consensus_resp = coord.get_consensus(agent_responses, ticker=ticker, context=ctx)
        consensus_dict = consensus_resp.to_dict()
        consensus_dict["type"] = "consensus"
        consensus_dict["lang"] = ctx.lang
        consensus_dict.update(withheld_fields(consensus_resp, ctx))
        await websocket.send_json(consensus_dict)
        _save_history_safe(ticker, {"ticker": ticker, "consensus": consensus_resp.to_dict(), "agents": [r.to_dict() for r in agent_responses.values()], "agent_count": len(agent_responses)})
    except WebSocketDisconnect:
        pass
    except Exception as e:
        try:
            await websocket.send_json({"type": "error", "message": str(e)})
        except Exception:
            pass


@router.websocket("/ws/committee")
async def ws_committee(websocket: WebSocket):
    if not _ws_api_token_ok(websocket):
        await websocket.close(code=1008, reason="Unauthorized")
        return
    await websocket.accept()
    try:
        from datetime import datetime, timezone
        msg = await websocket.receive_json()
        ticker = (msg.get("ticker") or "").upper()
        from augur.i18n import t as _t
        from dashboard.deps import request_lang
        lang = request_lang(websocket, msg.get("lang"))
        question = msg.get("question") or _t("dashboard.committee_default_question", lang, ticker=ticker)
        agent_ids = msg.get("agents") or []

        if not ticker or not re.match(r'^\^?[A-Za-z0-9.\-]{1,15}$', ticker):
            await websocket.send_json({"type": "error", "message": "Invalid ticker"})
            return

        from augur.context_builder import fetch_or_no_data
        ctx = await run_in_threadpool(fetch_or_no_data, ticker, lang)
        ticker = ctx.ticker  # canonical: 600519 -> 600519.SS

        coord = get_coordinator()
        registry = get_registry()

        if agent_ids:
            all_agents_map = {a.agent_id: a for a in registry.get_all()}
            agents = [all_agents_map[aid] for aid in agent_ids if aid in all_agents_map]
        else:
            agents = registry.get_all()

        responses = await _stream_personas(
            websocket, coord, ctx, agents,
            extra=lambda r: {"key_findings": [] if persona_abstained(r) else r.key_findings[:2],
                             "risks": [] if persona_abstained(r) else r.risks[:1]})

        consensus = coord.get_consensus(responses, ticker=ticker, context=ctx)
        from dashboard.routes.committee import committee_verdict
        opinions_sorted, verdict = committee_verdict(responses, consensus, ctx.lang)

        await websocket.send_json({"type": "verdict", "verdict": verdict, "opinions": opinions_sorted,
                                   **withheld_fields(consensus, ctx), "lang": ctx.lang})

        try:
            from augur.history import save_analysis
            save_analysis(ticker, {
                "ticker": ticker,
                "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "session_type": "committee",
                "question": question,
                "consensus": consensus_record(consensus),
                "agents": [op["agent_name"] for op in opinions_sorted],
                "opinions": opinions_sorted,
            })
        except Exception:
            pass

    except WebSocketDisconnect:
        pass
    except Exception as e:
        try:
            await websocket.send_json({"type": "error", "message": str(e)})
        except Exception:
            pass


@router.websocket("/ws/prices")
async def ws_prices(websocket: WebSocket):
    if not _ws_api_token_ok(websocket):
        await websocket.close(code=1008, reason="Unauthorized")
        return
    streamer = _get_price_streamer()
    if not await streamer.connect(websocket):
        await websocket.close(code=1008, reason="Too many connections")
        return
    registered = True
    try:
        await websocket.accept()
        if not streamer.is_running:
            await streamer.start()
        try:
            initial = {"type": "price_update", "prices": streamer.get_current_prices(), "timestamp": _time.time()}
            await websocket.send_text(json.dumps(initial))
        except Exception:
            pass
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        if registered:
            await streamer.disconnect(websocket)


@router.websocket("/ws/workflow")
async def ws_workflow(websocket: WebSocket):
    """Stream workflow step progress to the client.

    Client sends: ``{"ticker": "NVDA", "steps": "fetch,analyze,consensus", "agents": "", "lang": "en"}``
    (``lang`` optional: persona / consensus text language, default zh or the UI cookie)
    Server sends one message per step:
      ``{"type": "step_start", "step": "fetch", "step_index": 0, "total": 3}``
      ``{"type": "step_done",  "step": "fetch", "result": {...}, "elapsed_ms": 120}``
    Final message: ``{"type": "done", "results": {...}, "step_status": {...}}``
    """
    if not _ws_api_token_ok(websocket):
        await websocket.close(code=1008, reason="Unauthorized")
        return
    await websocket.accept()
    try:
        raw = await websocket.receive_json()
        ticker = str(raw.get("ticker", "")).upper().strip()
        steps_str = str(raw.get("steps", "")).strip()
        agents_str = str(raw.get("agents", "")).strip()
        from dashboard.deps import request_lang
        lang = request_lang(websocket, raw.get("lang"))

        if not ticker or not re.match(r'^\^?[A-Za-z0-9.\-]{1,15}$', ticker):
            await websocket.send_json({"type": "error", "message": "Invalid ticker"})
            return

        from augur.workflow import parse_steps, _record_step_status
        from augur.registry import AgentRegistry, DecisionCoordinator

        try:
            step_list = parse_steps(steps_str)
        except ValueError as e:
            await websocket.send_json({"type": "error", "message": str(e)})
            return

        registry = AgentRegistry()
        coordinator = DecisionCoordinator(registry)
        output: Dict[str, Any] = {"ticker": ticker, "steps": step_list, "results": {}}
        total = len(step_list)

        ctx = None
        responses = None
        consensus_result = None

        # ---------- fetch ----------
        if "fetch" in step_list:
            idx = step_list.index("fetch")
            await websocket.send_json({"type": "step_start", "step": "fetch", "step_index": idx, "total": total})
            t0 = _time.perf_counter()
            from augur.context_builder import fetch_or_no_data
            ctx = await run_in_threadpool(fetch_or_no_data, ticker, lang)
            if context_lacks_analysis_data(ctx):
                # No price / PE zeros shown as data (v14.5.2).
                result = {"data_available": False,
                          "data_source": str(getattr(ctx, "data_source", "") or "none"),
                          "data_error": str(getattr(ctx, "data_error", "") or "")}
            else:
                from augur.consensus_display import field_value
                result = {"price": ctx.price, "pe": field_value(ctx, "pe"),
                          "sector": ctx.sector, "industry": ctx.industry}
            output["results"]["fetch"] = result
            elapsed = round((_time.perf_counter() - t0) * 1000, 1)
            await websocket.send_json({"type": "step_done", "step": "fetch", "result": result, "elapsed_ms": elapsed})
        elif any(s in step_list for s in ("analyze", "consensus", "committee", "debate")):
            from augur.context_builder import fetch_or_no_data
            ctx = await run_in_threadpool(fetch_or_no_data, ticker, lang)

        # ---------- agent filter ----------
        from augur.workspace import get_enabled_personas
        persona_filter: Optional[List[str]] = None
        selected_agents = None
        if agents_str:
            selected_ids = [a.strip() for a in agents_str.split(",") if a.strip()]
            all_agents_map = {a.agent_id: a for a in registry.get_all()}
            selected_agents = {aid: all_agents_map[aid] for aid in selected_ids if aid in all_agents_map}
        else:
            persona_filter = get_enabled_personas() or None

        # ---------- analyze ----------
        if "analyze" in step_list:
            idx = step_list.index("analyze")
            await websocket.send_json({"type": "step_start", "step": "analyze", "step_index": idx, "total": total})
            t0 = _time.perf_counter()
            if ctx is None:
                result = {"error": "market data unavailable"}
                output["results"]["analyze"] = result
            else:
                try:
                    if selected_agents:
                        responses = await run_in_threadpool(
                            coordinator.analyze_selected, ctx, list(selected_agents)
                        )
                    else:
                        responses = await run_in_threadpool(
                            coordinator.analyze_with_all, ctx, enabled_personas=persona_filter
                        )
                    result = {
                        aid: {**persona_row(r), "agent_name": localized_agent_name(aid, lang, r.agent_name)}
                        for aid, r in responses.items()
                    }
                    output["results"]["analyze"] = result
                except Exception as e:
                    result = {"error": str(e)[:200]}
                    output["results"]["analyze"] = result
            elapsed = round((_time.perf_counter() - t0) * 1000, 1)
            await websocket.send_json({"type": "step_done", "step": "analyze", "result": result, "elapsed_ms": elapsed})

        # ---------- consensus ----------
        if "consensus" in step_list or ("committee" in step_list and responses is not None):
            if responses is not None and "consensus" in step_list:
                idx = step_list.index("consensus")
                await websocket.send_json({"type": "step_start", "step": "consensus", "step_index": idx, "total": total})
            t0 = _time.perf_counter()
            if responses is not None:
                try:
                    consensus_result = await run_in_threadpool(
                        coordinator.get_consensus, responses, ticker=ticker, context=ctx
                    )
                    meta = consensus_result.metadata or {}
                    cons_dict = {
                        "signal": consensus_result.signal.value,
                        "score": consensus_result.score,
                        "confidence": consensus_result.confidence,
                        "reasoning": consensus_result.reasoning,
                        "position_pct": meta.get("position_sizing", {}).get("position_pct"),
                        # Deprecated alias (v15), same value; removed in v16.
                        "kelly_pct": meta.get("position_sizing", {}).get("position_pct"),
                        "regime": (meta.get("regime_features") or {}).get("regime"),
                    }
                    if consensus_withheld(consensus_result):
                        # Same shape as augur.workflow: no signal, no size.
                        cons_dict.update({
                            "withheld": True,
                            "withheld_reason": withheld_reason(consensus_result),
                            "withheld_code": withheld_code(consensus_result),
                            "position_pct": 0.0,
                            "kelly_pct": 0.0,
                        })
                    if "consensus" in step_list:
                        output["results"]["consensus"] = cons_dict
                except Exception as e:
                    cons_dict = {"error": str(e)[:200]}
                    if "consensus" in step_list:
                        output["results"]["consensus"] = cons_dict
                    consensus_result = None
            else:
                cons_dict = {"error": "no agent responses available"}
                if "consensus" in step_list:
                    output["results"]["consensus"] = cons_dict
            if "consensus" in step_list:
                elapsed = round((_time.perf_counter() - t0) * 1000, 1)
                await websocket.send_json({"type": "step_done", "step": "consensus", "result": cons_dict, "elapsed_ms": elapsed})

        # ---------- committee ----------
        if "committee" in step_list and responses is not None:
            idx = step_list.index("committee")
            await websocket.send_json({"type": "step_start", "step": "committee", "step_index": idx, "total": total})
            t0 = _time.perf_counter()
            try:
                consensus = consensus_result or await run_in_threadpool(
                    coordinator.get_consensus, responses, ticker=ticker, context=ctx
                )
                voting = [r for r in responses.values() if not persona_abstained(r)]
                votes = count_votes(responses)
                withheld = consensus_withheld(consensus)
                result = {
                    "verdict": "withheld" if withheld else consensus.signal.value,
                    "score": None if withheld else consensus.score,
                    "withheld": withheld,
                    **({"withheld_code": withheld_code(consensus)} if withheld else {}),
                    "abstained": votes["abstain"],
                    "vote": {"bullish": votes["bullish"], "neutral": votes["neutral"],
                             "bearish": votes["bearish"]},
                    # Abstainers are counted above, not listed as readings.
                    "opinions": [
                        {"agent": localized_agent_name(r.agent_id, lang, r.agent_name), "signal": r.signal.value, "score": r.score}
                        for r in sorted(voting, key=lambda x: -x.score)
                    ],
                }
                output["results"]["committee"] = result
            except Exception as e:
                result = {"error": str(e)[:200]}
                output["results"]["committee"] = result
            elapsed = round((_time.perf_counter() - t0) * 1000, 1)
            await websocket.send_json({"type": "step_done", "step": "committee", "result": result, "elapsed_ms": elapsed})

        # ---------- sentiment ----------
        if "sentiment" in step_list:
            idx = step_list.index("sentiment")
            await websocket.send_json({"type": "step_start", "step": "sentiment", "step_index": idx, "total": total})
            t0 = _time.perf_counter()
            try:
                from augur.sentiment import SentimentAnalyzer
                sentiment = await run_in_threadpool(SentimentAnalyzer().get_sentiment, ticker)
                result = sentiment.to_dict()
                output["results"]["sentiment"] = result
            except Exception as e:
                result = {"error": str(e)[:200]}
                output["results"]["sentiment"] = result
            elapsed = round((_time.perf_counter() - t0) * 1000, 1)
            await websocket.send_json({"type": "step_done", "step": "sentiment", "result": result, "elapsed_ms": elapsed})

        _record_step_status(output, step_list)
        await websocket.send_json({"type": "done", "results": output["results"], "step_status": output["step_status"],
                                   "lang": lang})

    except WebSocketDisconnect:
        pass
    except Exception as e:
        try:
            await websocket.send_json({"type": "error", "message": str(e)[:300]})
        except Exception:
            pass
