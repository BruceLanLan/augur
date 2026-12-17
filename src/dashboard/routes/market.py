"""Market data API routes — fetch, search, sparkline, overview widgets, sector performance.

Extracted from dashboard/app.py (router split R2).
Mounts via: app.include_router(market_router)
"""

import hashlib
import json
import logging
import math
import re
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse

from augur.optional_deps import get_install_hint, is_available as _is_available

logger = logging.getLogger(__name__)

_HAS_AUGUR_DATA = _is_available("augur.data")

router = APIRouter()


def _safe_float(value) -> float:
    try:
        f = float(value)
        if f != f or f in (float("inf"), float("-inf")):
            return 0.0
        return f
    except (TypeError, ValueError):
        return 0.0


# ---- Ticker fetch / search / sparkline ----

@router.get("/api/fetch/{ticker}", summary="获取实时行情数据")
def api_fetch_ticker(ticker: str):
    """Fetch real-time market data for a ticker via yfinance.

    同步 def：fetch_market_context 同步调用 yfinance，async def 会阻塞事件循环。
    """
    if not re.match(r'^\^?[A-Za-z0-9.\-]{1,15}$', ticker):
        raise HTTPException(
            status_code=400,
            detail="Invalid ticker format. Use 1-15 alphanumeric characters, dots, or hyphens.",
        )
    if not _HAS_AUGUR_DATA:
        feature, install_cmd = get_install_hint("augur.data")
        raise HTTPException(
            status_code=501,
            detail=f"Package 'yfinance' is required for {feature} but is not installed. Install with: {install_cmd}"
        )
    try:
        from augur.data import fetch_market_context
        ctx = fetch_market_context(ticker)
        source = getattr(ctx, "data_source", None) or "yfinance"
        # v14.5: "source" is the provider that served the data (was always
        # "yfinance"); "none"/"error" mean nothing could be fetched and every
        # field in "data" is a placeholder default.
        no_data = source in ("none", "error")
        payload = {
            "status": "ok",
            "ticker": ctx.ticker,
            "source": source,
            "data_available": not no_data,
            "data": ctx.to_dict(),
        }
        if getattr(ctx, "data_error", None):
            payload["data_error"] = ctx.data_error
        return payload
    except ImportError as e:
        raise HTTPException(status_code=501, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch data: {e}")


@router.get("/api/search", summary="搜索标的")
def api_search_tickers(q: str = ""):
    """Search for tickers by name/symbol.

    同步 def：search_ticker 同步调用 yfinance，async def 会阻塞事件循环。
    """
    if not q or len(q) < 1:
        return {"results": []}
    if len(q) > 64:
        raise HTTPException(status_code=400, detail="Search query too long (max 64 characters).")
    if any(ord(c) < 0x20 for c in q):
        raise HTTPException(status_code=400, detail="Search query contains invalid control characters.")
    if not _HAS_AUGUR_DATA:
        feature, install_cmd = get_install_hint("augur.data")
        raise HTTPException(
            status_code=501,
            detail=f"Package 'yfinance' is required for {feature} but is not installed. Install with: {install_cmd}"
        )
    try:
        from augur.data import search_ticker
        results = search_ticker(q)
        return {"status": "ok", "query": q, "results": results}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Search failed: {e}")


@router.get("/api/sparkline/{ticker}", summary="获取7日迷你走势数据")
def api_sparkline(ticker: str):
    """Return last 7 trading days close prices for sparkline rendering.

    同步 def：fetch_history 在缓存未命中时同步调用 yfinance，
    async def 会阻塞事件循环——首页一次要并发渲染多个标的的迷你走势图。
    """
    if not re.match(r'^\^?[A-Za-z0-9.\-]{1,15}$', ticker):
        raise HTTPException(status_code=400, detail="Invalid ticker format")
    try:
        from augur.data import fetch_history
        history = fetch_history(ticker, period="1mo")
        prices = [h["close"] for h in history[-7:]] if history else []
        trend = "flat"
        if len(prices) >= 2:
            trend = "up" if prices[-1] > prices[0] else "down" if prices[-1] < prices[0] else "flat"
        return {"status": "ok", "ticker": ticker.upper(), "prices": prices, "trend": trend}
    except Exception as e:
        return {"status": "error", "ticker": ticker.upper(), "prices": [], "trend": "flat", "error": str(e)}


# ---- Home dashboard market feeds ----

@router.get("/api/hot-tickers", summary="热门标的实时行情")
def api_hot_tickers(request: Request, refresh: bool = False):
    """热门标的实时行情：AAPL, NVDA, TSLA, MSFT, GOOGL, AMZN, BTC-USD, ETH-USD, META, AMD。

    供首页「热门标的实时行情」面板使用。无 yfinance 时优雅降级为空列表。

    同步 def：fetch_hot_tickers 在缓存未命中时会同步调用 yfinance，
    声明为 async def 会让那次阻塞 I/O 卡住整个事件循环。
    """
    try:
        if not _HAS_AUGUR_DATA:
            return {"status": "degraded", "tickers": [], "note": "yfinance 未安装，热门标的不可用。"}
        from augur.data import fetch_hot_tickers
        tickers = fetch_hot_tickers(force_refresh=refresh)
        data = {"status": "ok", "tickers": tickers}
        data_error = getattr(tickers, "data_error", None)
        if data_error:
            data["data_error"] = data_error
        data_source = getattr(tickers, "data_source", None)
        if data_source:
            data["data_source"] = data_source
        data_json = json.dumps(data, sort_keys=True, default=str)
        etag = hashlib.md5(data_json.encode()).hexdigest()
        if_none_match = request.headers.get("if-none-match")
        if if_none_match and if_none_match.strip('"') == etag:
            return JSONResponse(status_code=304, content=None, headers={"ETag": f'"{etag}"'})
        return JSONResponse(content=data, headers={"ETag": f'"{etag}"'})
    except Exception as e:
        logger.warning("hot tickers failed: %s", e)
        return {"status": "error", "tickers": [], "error": str(e)}


@router.get("/api/market-overview", summary="全球市场总览")
def api_market_overview(request: Request, refresh: bool = False):
    """市场总览快照：主要指数、VIX、利率、商品、加密的实时价与涨跌幅。

    供首页 Dashboard 的「全球市场总览」板块使用。无 yfinance 时优雅降级为空列表。

    同步 def：fetch_market_overview 在缓存未命中时同步调用 yfinance，
    async def 会阻塞事件循环。
    """
    if not _HAS_AUGUR_DATA:
        return {
            "status": "degraded",
            "as_of": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "items": [],
            "source": "none",
            "note": "yfinance 未安装，市场总览不可用。安装: pip install 'augur-agents[data]'",
        }
    try:
        from augur.data import fetch_market_overview
        overview = fetch_market_overview(force_refresh=refresh)
        data = {"status": "ok", **overview}
        if overview.get("data_error"):
            data["status"] = "partial" if overview.get("items") else "degraded"
        data_json = json.dumps(data, sort_keys=True, default=str)
        etag = hashlib.md5(data_json.encode()).hexdigest()
        if_none_match = request.headers.get("if-none-match")
        if if_none_match and if_none_match.strip('"') == etag:
            return JSONResponse(status_code=304, content=None, headers={"ETag": f'"{etag}"'})
        return JSONResponse(content=data, headers={"ETag": f'"{etag}"'})
    except Exception as e:
        logger.warning("market overview failed: %s", e)
        return {
            "status": "degraded",
            "as_of": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "items": [],
            "source": "none",
            "note": f"市场总览获取失败: {e}",
        }


@router.get("/api/market-movers", summary="涨跌幅领先")
def api_market_movers():
    """Top 5 gainers and top 5 losers extracted from hot tickers data.

    同步 def：fetch_hot_tickers 在缓存未命中时同步调用 yfinance，
    async def 会阻塞事件循环。
    """
    if not _HAS_AUGUR_DATA:
        return {"status": "degraded", "gainers": [], "losers": []}
    try:
        from augur.data import fetch_hot_tickers
        tickers = fetch_hot_tickers(force_refresh=False)
        if not tickers:
            return {"status": "degraded", "gainers": [], "losers": []}
        sorted_tickers = sorted(tickers, key=lambda t: t.get("change_pct", 0), reverse=True)
        gainers = sorted_tickers[:5]
        losers = sorted_tickers[-5:][::-1]
        return {"status": "ok", "gainers": gainers, "losers": losers}
    except Exception as e:
        logger.warning("market movers failed: %s", e)
        return {"status": "degraded", "gainers": [], "losers": [], "error": str(e)}


@router.get("/api/crypto-overview", summary="加密货币总览")
def api_crypto_overview():
    """Fetch BTC, ETH, SOL, DOGE, XRP prices and 24h change from yfinance.

    同步 def：内部已用 ThreadPoolExecutor + future.result(timeout) 抓取多个标的，
    若声明为 async def，future.result() 仍会阻塞事件循环本身；改成 def 后
    Starlette 会把整个函数丢进线程池执行，事件循环不受影响。
    """
    if not _HAS_AUGUR_DATA:
        return {"status": "degraded", "coins": []}

    CRYPTO_SYMBOLS = [
        ("BTC-USD", "Bitcoin"),
        ("ETH-USD", "Ethereum"),
        ("SOL-USD", "Solana"),
        ("DOGE-USD", "Dogecoin"),
        ("XRP-USD", "XRP"),
    ]

    try:
        yf = __import__("yfinance")
    except ImportError:
        return {"status": "degraded", "coins": []}

    def _fetch_crypto(entry):
        symbol, name = entry
        price = prev = market_cap = 0.0
        try:
            tk = yf.Ticker(symbol)
            fi = getattr(tk, "fast_info", None)
            if fi is not None:
                price = _safe_float(getattr(fi, "last_price", 0))
                prev = _safe_float(getattr(fi, "previous_close", 0))
                market_cap = _safe_float(getattr(fi, "market_cap", 0))
            if market_cap <= 0:
                # fast_info has no market cap for crypto (was always 0.0)
                from augur.data import _crypto_market_cap
                market_cap = _crypto_market_cap(tk)
            if price <= 0 or prev <= 0:
                hist = tk.history(period="5d")
                if hist is not None and not hist.empty:
                    closes = [c for c in hist["Close"].tolist() if c and c == c]
                    if closes:
                        price = price or float(closes[-1])
                        prev = prev or (float(closes[-2]) if len(closes) >= 2 else float(closes[-1]))
        except Exception as exc:
            logger.debug("crypto fetch failed for %s: %s", symbol, exc)
        change_pct = ((price - prev) / prev) if prev else 0.0
        return {
            "symbol": symbol,
            "name": name,
            "price": round(price, 2),
            "change_pct": round(change_pct, 4),
            # v15: billions of USD (was raw dollars); 0.0 = unknown
            "market_cap": round(market_cap / 1e9, 3),
        }

    coins = []
    try:
        with ThreadPoolExecutor(max_workers=5) as executor:
            futures = {executor.submit(_fetch_crypto, entry): entry for entry in CRYPTO_SYMBOLS}
            for future in futures:
                try:
                    coins.append(future.result(timeout=10))
                except (FuturesTimeoutError, Exception) as exc:
                    entry = futures[future]
                    logger.debug("crypto timeout for %s: %s", entry[0], exc)
                    coins.append({"symbol": entry[0], "name": entry[1], "price": 0.0, "change_pct": 0.0, "market_cap": 0.0})
    except Exception as e:
        logger.warning("crypto overview failed: %s", e)
        return {"status": "degraded", "coins": []}

    return {"status": "ok", "coins": coins}


@router.get("/api/commodities", summary="大宗商品行情")
def api_commodities():
    """Fetch Gold, Silver, Oil (WTI), Natural Gas prices and changes from yfinance."""
    if not _HAS_AUGUR_DATA:
        return {"status": "degraded", "commodities": []}

    COMMODITY_SYMBOLS = [
        ("GC=F", "Gold"),
        ("SI=F", "Silver"),
        ("CL=F", "Oil WTI"),
        ("NG=F", "Natural Gas"),
    ]

    try:
        yf = __import__("yfinance")
    except ImportError:
        return {"status": "degraded", "commodities": []}

    def _fetch_commodity(entry):
        symbol, name = entry
        price = prev = 0.0
        try:
            tk = yf.Ticker(symbol)
            fi = getattr(tk, "fast_info", None)
            if fi is not None:
                price = _safe_float(getattr(fi, "last_price", 0))
                prev = _safe_float(getattr(fi, "previous_close", 0))
            if price <= 0 or prev <= 0:
                hist = tk.history(period="5d")
                if hist is not None and not hist.empty:
                    closes = [c for c in hist["Close"].tolist() if c and c == c]
                    if closes:
                        price = price or float(closes[-1])
                        prev = prev or (float(closes[-2]) if len(closes) >= 2 else float(closes[-1]))
        except Exception as exc:
            logger.debug("commodity fetch failed for %s: %s", symbol, exc)
        change_pct = ((price - prev) / prev) if prev else 0.0
        return {"symbol": symbol, "name": name, "price": round(price, 2), "change_pct": round(change_pct, 4)}

    commodities = []
    try:
        with ThreadPoolExecutor(max_workers=4) as executor:
            futures = {executor.submit(_fetch_commodity, entry): entry for entry in COMMODITY_SYMBOLS}
            for future in futures:
                try:
                    commodities.append(future.result(timeout=10))
                except (FuturesTimeoutError, Exception) as exc:
                    entry = futures[future]
                    logger.debug("commodity timeout for %s: %s", entry[0], exc)
                    commodities.append({"symbol": entry[0], "name": entry[1], "price": 0.0, "change_pct": 0.0})
    except Exception as e:
        logger.warning("commodities fetch failed: %s", e)
        return {"status": "degraded", "commodities": []}

    return {"status": "ok", "commodities": commodities}


@router.get("/api/treasury-rates", summary="美国国债收益率")
def api_treasury_rates():
    """US 13-week bill, 5Y, 10Y, 30Y treasury yields from yfinance.

    Yahoo has no 2-year yield index; ``^IRX`` (labelled "US 2-Year" until
    v15) is the 13-week bill.
    """
    if not _HAS_AUGUR_DATA:
        return {"status": "degraded", "rates": []}

    TREASURY_SYMBOLS = [
        ("^IRX", "13W", "US 13-Week Bill"),  # ^IRX is the 13-week T-bill, not 2Y
        ("^FVX", "5Y", "US 5-Year"),
        ("^TNX", "10Y", "US 10-Year"),
        ("^TYX", "30Y", "US 30-Year"),
    ]

    try:
        yf = __import__("yfinance")
    except ImportError:
        return {"status": "degraded", "rates": []}

    def _fetch_rate(entry):
        symbol, maturity, name = entry
        yield_pct = 0.0
        try:
            tk = yf.Ticker(symbol)
            fi = getattr(tk, "fast_info", None)
            if fi is not None:
                yield_pct = _safe_float(getattr(fi, "last_price", 0))
            if yield_pct <= 0:
                hist = tk.history(period="5d")
                if hist is not None and not hist.empty:
                    closes = [c for c in hist["Close"].tolist() if c and c == c]
                    if closes:
                        yield_pct = float(closes[-1])
        except Exception as exc:
            logger.debug("treasury rate fetch failed for %s: %s", symbol, exc)
        return {"maturity": maturity, "symbol": symbol, "name": name, "yield_pct": round(yield_pct, 3)}

    rates = []
    try:
        with ThreadPoolExecutor(max_workers=4) as executor:
            futures = {executor.submit(_fetch_rate, entry): entry for entry in TREASURY_SYMBOLS}
            for future in futures:
                try:
                    rates.append(future.result(timeout=10))
                except (FuturesTimeoutError, Exception) as exc:
                    entry = futures[future]
                    logger.debug("treasury rate timeout for %s: %s", entry[0], exc)
                    rates.append({"maturity": entry[1], "symbol": entry[0], "name": entry[2], "yield_pct": 0.0})
    except Exception as e:
        logger.warning("treasury rates fetch failed: %s", e)
        return {"status": "degraded", "rates": []}

    return {"status": "ok", "rates": rates}


# VIX -> fear/greed anchors (VIX level, index). Piecewise linear between them,
# clamped to 0-100 outside the range.
#   - VIX ~19-20 is its long-run average (CBOE history since 1990), so 20 maps
#     to a neutral 50.
#   - VIX 15 or lower is an unusually calm tape -> 75 (Extreme Greed boundary).
#   - VIX 30 is the conventional "stressed market" line -> 25 (Extreme Fear
#     boundary); VIX 45+ (2008 / 2020 / Aug-2024 spikes) pins at 0.
# The previous linear map (100 - (VIX-12)/38*100) put the neutral point at
# VIX 31, so a VIX of 28 read as "Neutral". Must stay in sync with the JS copy
# in templates/index.html (renderFearGreed).
_VIX_FG_ANCHORS = ((10.0, 100.0), (15.0, 75.0), (20.0, 50.0), (30.0, 25.0), (45.0, 0.0))


def vix_to_fear_greed(vix: float) -> int:
    """Map a VIX level to a 0-100 fear/greed index (higher = greedier)."""
    pts = _VIX_FG_ANCHORS
    if vix <= pts[0][0]:
        return int(pts[0][1])
    if vix >= pts[-1][0]:
        return int(pts[-1][1])
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if x0 <= vix <= x1:
            # floor(x + 0.5) matches JS Math.round (Python round() is banker's)
            return int(math.floor(y0 + (vix - x0) / (x1 - x0) * (y1 - y0) + 0.5))
    return 50  # unreachable


@router.get("/api/fear-greed", summary="恐慌与贪婪指数")
def api_fear_greed():
    """基于 VIX 计算恐慌与贪婪指数 (0-100)。

    映射见 ``vix_to_fear_greed``（分段线性，VIX≈20 为中性 50）。
    0-25: Extreme Fear, 25-45: Fear, 45-55: Neutral, 55-75: Greed, 75-100: Extreme Greed

    同步 def：fetch_market_overview 在缓存未命中时同步调用 yfinance，
    async def 会阻塞事件循环。
    """
    if not _HAS_AUGUR_DATA:
        return {
            "status": "degraded",
            "index": 50,
            "label": "Neutral",
            "vix_value": 0.0,
            "description": "yfinance 未安装，无法计算实时恐慌贪婪指数",
        }
    try:
        from augur.data import fetch_market_overview
        overview = fetch_market_overview(force_refresh=False)
        items = overview.get("items", [])
        vix_item = next((it for it in items if it.get("key") == "vix"), None)
        if not vix_item or not vix_item.get("price"):
            return {"status": "degraded", "index": 50, "label": "Neutral", "vix_value": 0.0, "description": "VIX 数据暂时不可用"}
        vix_val = float(vix_item["price"])
        index = vix_to_fear_greed(vix_val)
        if index >= 75:
            label, desc = "Extreme Greed", f"VIX={vix_val:.2f}，市场处于极度贪婪状态，波动率极低"
        elif index >= 55:
            label, desc = "Greed", f"VIX={vix_val:.2f}，市场偏贪婪，投资者情绪乐观"
        elif index >= 45:
            label, desc = "Neutral", f"VIX={vix_val:.2f}，市场情绪中性"
        elif index >= 25:
            label, desc = "Fear", f"VIX={vix_val:.2f}，市场偏恐慌，投资者趋于谨慎"
        else:
            label, desc = "Extreme Fear", f"VIX={vix_val:.2f}，市场处于极度恐慌状态，波动率极高"
        return {"status": "ok", "index": index, "label": label, "vix_value": vix_val, "description": desc}
    except Exception as e:
        logger.warning("fear-greed calc failed: %s", e)
        return {"status": "degraded", "index": 50, "label": "Neutral", "vix_value": 0.0, "description": f"恐慌贪婪指数计算失败: {e}"}


@router.get("/api/datasources", summary="数据源状态")
async def api_datasources(request: Request, lang: str = ""):
    """返回当前可用的数据源链（用于 UI 展示数据来源覆盖情况）。"""
    from augur.i18n import t
    from dashboard.deps import request_lang
    lang = request_lang(request, lang)
    try:
        from augur.datasources import available_sources
        sources = available_sources()
    except Exception:
        sources = ["yfinance"]
    catalog = {
        "yfinance": {"label": "Yahoo Finance", "needs_key": False, "coverage": t("dashboard.ds_cov_yfinance", lang), "active": "yfinance" in sources},
        "finnhub": {"label": "Finnhub", "needs_key": True, "coverage": t("dashboard.ds_cov_finnhub", lang), "active": "finnhub" in sources, "env": "FINNHUB_API_KEY"},
        "alphavantage": {"label": "Alpha Vantage", "needs_key": True, "coverage": t("dashboard.ds_cov_alphavantage", lang), "active": "alphavantage" in sources, "env": "ALPHAVANTAGE_API_KEY"},
        # v15: retired (quote endpoint answers 404); listed so old UIs see why.
        "stooq": {"label": "Stooq", "needs_key": False, "coverage": t("dashboard.ds_cov_stooq_retired", lang), "active": False, "retired": True},
    }
    return {"status": "ok", "active_chain": sources, "catalog": catalog}


@router.get("/api/sector-performance", summary="板块行情")
def api_sector_performance(request: Request, refresh: bool = False):
    """板块ETF行情：XLK, XLV, XLF, XLE, XLY, XLP, XLI, XLU。

    供首页「板块行情」面板使用。无 yfinance 时优雅降级为空列表。

    同步 def（非 async def）：Starlette 会自动把它丢进线程池执行，
    不会阻塞事件循环。内部用 ThreadPoolExecutor 并行抓取 11 个 ETF，
    每个标的最多等待 10 秒，避免单个标的卡住拖慢整体响应。
    """
    if not _HAS_AUGUR_DATA:
        return {"status": "degraded", "sectors": [], "note": "yfinance 未安装，板块行情不可用。"}

    sector_etfs = [
        ("XLK", "科技", "Technology"),
        ("XLV", "医疗", "Healthcare"),
        ("XLF", "金融", "Financials"),
        ("XLE", "能源", "Energy"),
        ("XLY", "可选消费", "Consumer Disc."),
        ("XLP", "必需消费", "Consumer Staples"),
        ("XLI", "工业", "Industrials"),
        ("XLU", "公用事业", "Utilities"),
        ("XLRE", "房地产", "Real Estate"),
        ("XLB", "材料", "Materials"),
        ("XLC", "通信", "Communication"),
    ]

    try:
        import yfinance as yf
        from augur.data import quiet_yfinance_warnings
        quiet_yfinance_warnings()

        def _fetch_sector(entry):
            symbol, cn_name, en_name = entry
            price = prev = 0.0
            try:
                tk = yf.Ticker(symbol)
                fi = getattr(tk, "fast_info", None)
                if fi is not None:
                    price = float(getattr(fi, "last_price", 0) or 0)
                    prev = float(getattr(fi, "previous_close", 0) or 0)
                if price <= 0 or prev <= 0:
                    hist = tk.history(period="5d")
                    if hist is not None and not hist.empty:
                        closes = [c for c in hist["Close"].tolist() if c and c == c]
                        if closes:
                            price = price or float(closes[-1])
                            prev = prev or (float(closes[-2]) if len(closes) >= 2 else float(closes[-1]))
            except Exception as exc:
                logger.debug("sector fetch failed for %s: %s", symbol, exc)
            change_pct = ((price - prev) / prev) if prev else 0.0
            return {
                "symbol": symbol,
                "name": cn_name,
                "en_name": en_name,
                "price": round(price, 2),
                "change_pct": round(change_pct, 4),
            }

        sectors = []
        with ThreadPoolExecutor(max_workers=len(sector_etfs)) as executor:
            futures = {executor.submit(_fetch_sector, entry): entry for entry in sector_etfs}
            for future in futures:
                try:
                    sectors.append(future.result(timeout=10))
                except (FuturesTimeoutError, Exception) as exc:
                    symbol, cn_name, en_name = futures[future]
                    logger.debug("sector timeout for %s: %s", symbol, exc)
                    sectors.append({"symbol": symbol, "name": cn_name, "en_name": en_name, "price": 0, "change_pct": 0})

        data = {
            "status": "ok",
            "sectors": sectors,
            "as_of": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        data_json = json.dumps(data, sort_keys=True, default=str)
        etag = hashlib.md5(data_json.encode()).hexdigest()
        if_none_match = request.headers.get("if-none-match")
        if if_none_match and if_none_match.strip('"') == etag:
            return JSONResponse(status_code=304, content=None, headers={"ETag": f'"{etag}"'})
        return JSONResponse(content=data, headers={"ETag": f'"{etag}"'})
    except ImportError:
        return {"status": "degraded", "sectors": [], "note": "yfinance 未安装，板块行情不可用。"}
    except Exception as e:
        logger.warning("sector performance failed: %s", e)
        return {"status": "degraded", "sectors": [], "note": f"板块行情获取失败: {e}"}
