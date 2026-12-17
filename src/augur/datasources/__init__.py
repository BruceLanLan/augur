# -*- coding: utf-8 -*-
"""
augur.datasources - 多数据源抽象层

提供统一的 ``DataProvider`` 接口与多个具体实现。data.py 通过 provider 链按优先级
依次尝试，实现多数据源 fallback，消除单点故障，并让不同来源互为参考/补充。

provider 链（按优先级）:
    1. yfinance      - 主数据源（基本面 + 行情 + 技术指标，无需 key）
    2. finnhub       - 可选，需 FINNHUB_API_KEY（基本面 + 分析师评级）
    3. alphavantage  - 可选，需 ALPHAVANTAGE_API_KEY（基本面 OVERVIEW）
    4. stooq         - 已退役（端点 404），v15 起不在默认链中，仅保留类

公开接口:
    DataProvider          - 抽象基类
    DataProviderError     - 失败异常（触发 fallback）
    safe_num / clamp      - 数值清洗工具
    YFinanceProvider      - 主数据源
    FinnhubProvider       - 可选数据源（分析师评级）
    AlphaVantageProvider  - 可选数据源
    StooqProvider         - 已退役的行情兜底（不在默认链）
    default_providers     - 返回默认 provider 链（按已配置 key 动态组装）
    available_sources     - 返回当前可用数据源标识列表（用于 UI 展示）
"""

import importlib
from typing import Any

# v15.0.1: exports are resolved lazily (PEP 562, as in augur.consensus).
# Importing submodules from __init__ let a thread importing
# ``augur.datasources`` and another importing ``augur.datasources.fund_profile``
# take the two module locks in opposite orders (CPython _DeadlockError in the
# time machine's worker threads).
_EXPORTS = {
    "DataProvider": "base",
    "DataProviderError": "base",
    "clamp": "base",
    "safe_num": "base",
    "AlphaVantageProvider": "alphavantage_provider",
    "FinnhubProvider": "finnhub_provider",
    "StooqProvider": "stooq_provider",
    "YFinanceProvider": "yfinance_provider",
}


def __getattr__(name: str) -> Any:
    module = _EXPORTS.get(name)
    if module is not None:
        value = getattr(importlib.import_module(f"{__name__}.{module}"), name)
        globals()[name] = value
        return value
    try:
        return importlib.import_module(f"{__name__}.{name}")
    except ModuleNotFoundError as exc:
        if exc.name != f"{__name__}.{name}":
            raise
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list:
    return sorted(set(globals()) | set(_EXPORTS))


def _finnhub_configured() -> bool:
    from augur.datasources.finnhub_provider import is_configured
    return is_configured()


def _av_configured() -> bool:
    from augur.datasources.alphavantage_provider import is_configured
    return is_configured()


__all__ = [
    "DataProvider",
    "DataProviderError",
    "clamp",
    "safe_num",
    "YFinanceProvider",
    "FinnhubProvider",
    "AlphaVantageProvider",
    "StooqProvider",
    "default_providers",
    "available_sources",
]


def default_providers():
    """返回默认的 provider 链。

    顺序: yfinance -> finnhub(若配置) -> alphavantage(若配置)。
    可选数据源仅在配置了对应环境变量 API key 时才加入链中，避免无 key 时产生无谓请求。

    v15: stooq 已移出默认链——它的报价端点对任何代码都返回 HTTP 404，历史端点
    返回要求 JavaScript 的反爬页（2026-07 起，见 stooq_provider 模块说明），
    留在链里只会多一次必然失败的请求，并让文档误以为还有兜底。
    ``StooqProvider`` 仍可单独导入使用。
    """
    from augur.datasources.alphavantage_provider import AlphaVantageProvider
    from augur.datasources.finnhub_provider import FinnhubProvider
    from augur.datasources.yfinance_provider import YFinanceProvider

    chain = [YFinanceProvider()]
    if _finnhub_configured():
        chain.append(FinnhubProvider())
    if _av_configured():
        chain.append(AlphaVantageProvider())
    return chain


def available_sources():
    """返回当前可用的数据源标识列表（供 Dashboard/UI 展示数据来源覆盖情况）。"""
    sources = ["yfinance"]
    if _finnhub_configured():
        sources.append("finnhub")
    if _av_configured():
        sources.append("alphavantage")
    return sources
