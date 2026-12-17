"""Portfolio Optimizer routes and I18n API."""

import json
import re
from pathlib import Path
from typing import List

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel

from dashboard.deps import _i18n_context, consume_endpoint_token, request_lang, templates

router = APIRouter()

_I18N_DIR = Path(__file__).parent.parent / "i18n"


# ============ Portfolio Optimizer ============

class OptimizeBody(BaseModel):
    tickers: List[str]
    risk_free_rate: float = 0.02


@router.get("/optimizer", response_class=HTMLResponse)
async def optimizer_page(request: Request):
    ctx = {"title": "Portfolio Optimizer"}
    ctx.update(_i18n_context(request=request))
    return templates.TemplateResponse(request=request, name="optimizer.html", context=ctx)


@router.post("/api/optimize")
async def api_optimize(body: OptimizeBody, request: Request):
    if not consume_endpoint_token("api_optimize"):
        raise HTTPException(
            status_code=429,
            detail="Optimize rate limit exceeded. Please wait and retry.",
        )
    from augur.i18n import t
    from augur.optimizer import MIN_COMMON_RETURNS, PortfolioOptimizer, fetch_aligned_returns
    if not body.tickers or len(body.tickers) > 10:
        raise HTTPException(status_code=400, detail="需要1-10个股票代码")
    for tk in body.tickers:
        if not re.match(r'^\^?[A-Za-z0-9.\-]{1,15}$', tk):
            raise HTTPException(status_code=400, detail=f"Invalid ticker: {tk}")

    lang = request_lang(request)
    requested = list(dict.fromkeys(tk.upper() for tk in body.tickers))
    # v15: closes are inner-joined on date (US/CN/HK calendars differ) and a
    # ticker without data is dropped and reported, never filled with
    # simulated returns.
    returns_data, no_data, common_dates = fetch_aligned_returns(requested, period="3mo")
    if not returns_data:
        if no_data and len(no_data) == len(requested):
            detail = t("dashboard.optimize_no_data", lang,
                       tickers=", ".join(d["ticker"] for d in no_data))
        else:
            detail = t("dashboard.optimize_short_overlap", lang,
                       days=max(len(common_dates) - 1, 0), need=MIN_COMMON_RETURNS)
        raise HTTPException(status_code=422, detail=detail)
    data_source = "partial" if no_data else "live"

    optimizer = PortfolioOptimizer()
    result = optimizer.optimize(returns_data, risk_free_rate=body.risk_free_rate)

    _TRADING_DAYS = 252
    frontier_raw = optimizer.efficient_frontier(
        returns_data, risk_free_rate=body.risk_free_rate, n_points=40
    )
    frontier_points = [
        {
            "risk": round(fp.volatility * (_TRADING_DAYS ** 0.5) * 100, 4),
            "return": round(fp.expected_return * _TRADING_DAYS * 100, 4),
        }
        for fp in frontier_raw
    ]

    opt_dict = result.to_dict()
    opt_dict["expected_return_annual"] = round(opt_dict["expected_return"] * _TRADING_DAYS, 6)
    opt_dict["volatility_annual"] = round(opt_dict["volatility"] * (_TRADING_DAYS ** 0.5), 6)
    opt_dict["sharpe_ratio_annual"] = round(opt_dict["sharpe_ratio"] * (_TRADING_DAYS ** 0.5), 4)

    tickers_list = list(returns_data.keys())
    asset_points = []
    for ticker in tickers_list:
        rets = returns_data[ticker]
        if len(rets) < 2:
            continue
        mean_r = sum(rets) / len(rets)
        var_r = sum((r - mean_r) ** 2 for r in rets) / (len(rets) - 1)
        vol_r = var_r ** 0.5
        asset_points.append({
            "ticker": ticker,
            "risk": round(vol_r * (_TRADING_DAYS ** 0.5) * 100, 4),
            "return": round(mean_r * _TRADING_DAYS * 100, 4),
        })

    return {
        "status": "ok",
        "portfolio": opt_dict,
        "tickers": tickers_list,
        "requested_tickers": requested,
        "data_source": data_source,
        "no_data": no_data,
        "no_data_message": (
            t("dashboard.optimize_no_data", lang,
              tickers=", ".join(d["ticker"] for d in no_data))
            if no_data else None
        ),
        "common_days": len(common_dates) - 1,
        "frontier_points": frontier_points,
        "asset_points": asset_points,
    }


# ============ I18n API ============

@router.get("/api/i18n/{lang}")
async def api_i18n(lang: str):
    if lang not in ("en", "zh"):
        raise HTTPException(status_code=400, detail="Supported languages: en, zh")
    filepath = _I18N_DIR / f"{lang}.json"
    if not filepath.exists():
        raise HTTPException(status_code=404, detail=f"Language file not found: {lang}")
    try:
        data = json.loads(filepath.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise HTTPException(status_code=500, detail=f"翻译文件格式错误: {e}")
    except UnicodeDecodeError as e:
        raise HTTPException(status_code=500, detail=f"翻译文件编码错误: {e}")
    except OSError as e:
        raise HTTPException(status_code=500, detail=f"翻译文件读取失败: {e}")
    return data


@router.post("/api/lang/{lang}")
async def api_set_lang(lang: str):
    if lang not in ("en", "zh"):
        raise HTTPException(status_code=400, detail="Supported languages: en, zh")
    response = JSONResponse(content={"status": "ok", "lang": lang})
    response.set_cookie(key="augur_lang", value=lang, max_age=365 * 24 * 3600, httponly=False, samesite="lax")
    return response
