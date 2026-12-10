"""Backtest API routes: demo backtester and IC leaderboard."""

import re

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse

from dashboard.deps import get_registry, request_lang, templates

router = APIRouter()


@router.get("/backtest", response_class=HTMLResponse, summary="历史回测页面")
async def backtest_page(request: Request):
    return templates.TemplateResponse(request=request, name="backtest.html", context={
        "title": "历史回测 - Agent IC",
    })


@router.get("/api/backtest/run", summary="运行历史回测")
async def api_run_backtest(
    request: Request,
    ticker: str = "AAPL",
    days: int = 30,
    initial_capital: float = 100000,
    strategy: str = "equal_weight",
    mode: str = "live",
    cost_bps: float = 5.0,
    bearish: str = "flat",
    risk_free: float = 0.0,
    rule: str = "majority",
    lang: str = "",
):
    """Run a backtest, return results with metrics and signals timeline.

    mode=live (default): real historical prices + point-in-time fundamentals
    via yfinance. Requires network and the 'data' extra; failures are
    reported as errors, never silently swapped for synthetic data.
    mode=demo: hash-seeded synthetic data, for offline/no-network use —
    response is flagged data_source=demo so it's never mistaken for a real
    backtest result.

    The P&L block (``pnl``; fractions, 0.05 = 5%) trades the replayed
    consensus signal at the next bar: long when bullish, flat when neutral,
    ``bearish=flat|short``, ``cost_bps`` per unit of turnover, Sharpe with an
    annual ``risk_free`` rate, against buy-and-hold over the same window.
    ``strategy`` / ``initial_capital`` do not change the position rule (it is
    stated in ``pnl.position_rule``); initial_capital only scales the final
    equity shown. Method: docs/BACKTEST_METRICS.md.

    ``rule`` (v14.4) picks how the day's readings become a position:
    ``majority`` (default, the rule above), or the fractional-exposure rules
    ``mean_score`` / ``net_vote`` / ``agreement`` pre-registered in
    docs/research/SIGNAL_STUDY_2026-12.md; ``pnl.rule`` and
    ``pnl.position_rule`` state which one ran.
    ``summary`` (the IC / hit-rate text) follows ``lang`` (``?lang=``, the
    ``augur_lang`` cookie, ``AUGUR_LANG``; zh by default).
    """
    if not re.match(r'^[A-Za-z0-9.\-]{1,15}$', ticker):
        raise HTTPException(status_code=400, detail="Invalid ticker format. Use 1-15 alphanumeric characters, dots, or hyphens.")
    if mode not in ("live", "demo"):
        raise HTTPException(status_code=400, detail="mode must be 'live' or 'demo'")

    from augur.backtest import Backtester
    from augur.backtest_pnl import PnLConfig

    try:
        pnl_config = PnLConfig(cost_bps=cost_bps, bearish=bearish, risk_free=risk_free, rule=rule)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    if cost_bps > 1000:
        raise HTTPException(status_code=400, detail="cost_bps must be <= 1000")

    if days < 5:
        days = 5
    if days > 365:
        days = 365

    backtester = Backtester()

    if mode == "demo":
        from augur.backtest import generate_sample_data
        historical_data, forward_returns = generate_sample_data(ticker, days)
        result = backtester.run_backtest(ticker, historical_data, forward_returns, data_source="demo",
                                         pnl_config=pnl_config)
        data_source = "demo"
    else:
        from augur.optional_deps import is_available
        if not is_available("augur.data"):
            raise HTTPException(
                status_code=501,
                detail="Real historical data requires the 'data' extra (pip install 'augur-agents[data]'). "
                       "Pass mode=demo to use offline synthetic data instead.",
            )
        try:
            result = backtester.run_live_backtest(ticker, days=days, pnl_config=pnl_config)
        except ImportError as e:
            raise HTTPException(status_code=501, detail=str(e))
        except ValueError as e:
            raise HTTPException(status_code=500, detail=f"Insufficient live data for {ticker.upper()}: {e}")
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Failed to fetch live data for {ticker.upper()}: {e}")
        data_source = "live"

    agent_ics = result.agent_ics
    avg_hit_rate = 0.0
    if agent_ics:
        avg_hit_rate = sum(a.hit_rate for a in agent_ics) / len(agent_ics)

    # Return, drawdown and Sharpe come from the P&L simulation of the
    # replayed consensus signal on real daily bars (augur.backtest_pnl), never
    # from the hit rate. Without replayed signals they stay null and are
    # listed in ``not_measured``.
    pnl = result.pnl or {}
    strat = pnl.get("strategy") if pnl.get("status") == "ok" else None
    strat = strat or {}
    metrics = {
        "annualized_return": strat.get("annualized_return"),
        "total_return": strat.get("total_return"),
        "max_drawdown": strat.get("max_drawdown"),
        "sharpe_ratio": strat.get("sharpe_ratio"),
        "volatility": strat.get("volatility"),
        "exposure": strat.get("exposure"),
        "avg_position": strat.get("avg_position"),
        "trades": strat.get("trades"),
        "excess_return": pnl.get("excess_return"),
        "win_rate": round(avg_hit_rate, 4),
        "n_bars": pnl.get("n_bars", 0),
        "low_sample": bool(pnl.get("low_sample", True)),
    }
    # Not measured = no strategy run at all. A measured run can still have a
    # null Sharpe (returns never varied, e.g. always flat): sharpe_note says why.
    metrics["not_measured"] = (
        [] if strat else ["annualized_return", "max_drawdown", "sharpe_ratio"]
    )
    if strat.get("sharpe_note"):
        metrics["sharpe_note"] = strat["sharpe_note"]
    if strat and strat.get("final_equity") is not None:
        metrics["final_capital"] = round(initial_capital * strat["final_equity"], 2)

    signals_timeline = []
    for rec in result.records[:50]:
        signals_timeline.append({
            "date": rec.date,
            "ticker": rec.ticker,
            "signal": rec.signal,
            "score": round(rec.score, 1),
            "agent_id": rec.agent_id,
        })
    signals_timeline.sort(key=lambda x: x["date"], reverse=True)

    return {
        "status": "ok",
        "ticker": result.ticker,
        "days": days,
        "initial_capital": initial_capital,
        "strategy": strategy,
        "data_source": data_source,
        "total_records": len(result.records),
        "consensus_ic": result.consensus_ic,
        "agent_ics": [a.to_dict() for a in result.agent_ics],
        "metrics": metrics,
        "pnl": result.pnl,
        "signals_timeline": signals_timeline,
        "summary": _summary_in(result, request_lang(request, lang)),
        "lang": request_lang(request, lang),
    }


def _summary_in(result, lang: str) -> str:
    """``result.summary`` (always zh) in ``lang``; non-IC messages pass through."""
    if lang == "zh" or not (result.agent_ics or result.records):
        return result.summary
    from augur.backtest import format_ic_summary

    return format_ic_summary(result.agent_ics, result.consensus_ic, result.ticker, lang)


@router.get("/api/backtest/leaderboard", summary="获取IC排行榜")
async def api_ic_leaderboard():
    """Get saved IC leaderboard, enriched with live LearningEngine accuracy when available."""
    from augur.backtest import Backtester

    backtester = Backtester()
    ics = backtester.get_leaderboard()

    # Fetch live per-agent accuracy from LearningEngine (outcomes resolved after 30+ days).
    # Silently skipped if no data exists yet.
    live_accuracy: dict = {}
    pending_count: int = 0
    last_resolution = None
    try:
        from augur.registry import _get_learning_engine
        le = _get_learning_engine()
        live_accuracy = le.get_accuracy()
        pending_count = le.pending_count
        last_resolution = le.last_resolution
    except Exception:
        pass

    registry = get_registry()
    def _enrich(d: dict) -> dict:
        agent = registry.get(d.get("agent_id", ""))
        if agent:
            d["agent_name"] = agent.name
        agent_id = d.get("agent_id", "")
        la = live_accuracy.get(agent_id)
        if la:
            d["accuracy"] = la["accuracy_rate"]
            d["total_predictions"] = la["total_predictions"]
            d["correct_predictions"] = la["correct_predictions"]
            d["live_accuracy"] = True
        return d

    leaderboard = [_enrich(a.to_dict()) for a in ics]

    # Agents that have real LearningEngine predictions/outcomes but were
    # never backtested (e.g. a newly added persona) previously had no row
    # at all here, even though has_live_accuracy was True for the response
    # as a whole. Synthesize a leaderboard-shaped entry for them so their
    # real track record is visible — flagged live_only so the frontend can
    # tell "no IC because never backtested" apart from "IC computed as 0".
    backtested_ids = {a.agent_id for a in ics}
    for agent_id, la in live_accuracy.items():
        if agent_id in backtested_ids:
            continue
        agent = registry.get(agent_id)
        leaderboard.append({
            "agent_id": agent_id,
            "agent_name": agent.name if agent else agent_id,
            "total_predictions": la["total_predictions"],
            "correct_predictions": la["correct_predictions"],
            "ic_5d": 0.0,
            "ic_20d": 0.0,
            "ic_60d": 0.0,
            "hit_rate": la["accuracy_rate"],
            "avg_score_when_right": 0.0,
            "avg_score_when_wrong": 0.0,
            "accuracy": la["accuracy_rate"],
            "live_accuracy": True,
            "live_only": True,
        })

    return {
        "status": "ok",
        "leaderboard": leaderboard,
        "count": len(leaderboard),
        "pending_count": pending_count,
        "has_live_accuracy": bool(live_accuracy),
        "last_resolution": last_resolution,
    }
