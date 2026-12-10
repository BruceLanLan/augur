# -*- coding: utf-8 -*-
"""
augur.datasources.stooq_provider - Stooq 备用数据源 (fallback)

Stooq 提供免费的 CSV 行情快照，无需 API key:
    https://stooq.com/q/l/?s={symbol}&f=sd2t2ohlcv&h&e=csv

返回的 CSV 形如:
    Symbol,Date,Time,Open,High,Low,Close,Volume
    AAPL.US,2024-05-30,22:00:02,191.51,192.57,189.91,191.29,52280051

Stooq 仅提供行情（OHLCV），不含基本面数据，因此它作为 yfinance 失败时的**降级**
数据源：至少保证 price / volume 可用（当日涨跌只在有前收盘时给出），避免整个 context 为空导致分析无法产出。

符号映射: 美股需加 ``.us`` 后缀（如 ``aapl.us``）；其他带交易所后缀的代码统一小写。

已知现状（2026-07-09 实测确认，非猜测）: 该端点目前对程序化请求已失效——
``/q/l/`` 报价端点对任意 symbol 均返回 HTTP 404（stooq 自家的品牌化 404 页面，
不是网络错误，也不是找不到该 symbol，是这条路径本身已下线/迁移）；
``/q/d/l/`` 历史行情端点则返回 HTTP 200 但页面内容是一个要求 JavaScript 的
反爬虫挑战页（"This site requires JavaScript to verify your browser"），
用普通 HTTP 客户端拿不到真实数据。二者都是 stooq 一侧的变更，不是 augur 的
bug，也没有找到官方新端点的公开文档。在 provider 链里保留它作为最后一环
成本为零（永远排在 yfinance/finnhub/alphavantage 之后才会被尝试），但目前
实际不起作用——真正的兜底应该配置 ``FINNHUB_API_KEY``（免费 tier 60
次/分钟，见 finnhub_provider.py），而不是依赖这个端点。
"""

from __future__ import annotations

import logging
import urllib.request
from typing import Any, Dict

from augur.datasources.base import DataProvider, DataProviderError, safe_num

logger = logging.getLogger(__name__)

_STOOQ_URL = "https://stooq.com/q/l/?s={symbol}&f=sd2t2ohlcv&h&e=csv"
_HTTP_TIMEOUT = 8  # seconds
# Header names (lower-cased) a previous-close column may carry.
_PREV_CLOSE_COLUMNS = ("prev", "prev_close", "previous_close", "previous close")


class StooqProvider(DataProvider):
    """基于 Stooq CSV 快照的备用数据源。"""

    name = "stooq"

    def __init__(self, timeout: int = _HTTP_TIMEOUT) -> None:
        self._timeout = timeout

    @staticmethod
    def _to_stooq_symbol(ticker: str) -> str:
        """把内部 ticker 映射为 Stooq 符号。

        - 纯字母数字（美股，无后缀）-> 追加 ``.us``
        - 已带后缀（``0700.HK`` / ``600519.SS`` 等）-> 统一小写
        """
        t = ticker.strip().lower()
        if "." not in t:
            return f"{t}.us"
        return t

    def _http_get(self, url: str) -> str:
        """发起 HTTP GET 并返回响应文本。抽成单独方法便于测试中 monkeypatch。"""
        req = urllib.request.Request(url, headers={"User-Agent": "augur-datasource/1.0"})
        with urllib.request.urlopen(req, timeout=self._timeout) as resp:  # noqa: S310
            return resp.read().decode("utf-8", errors="replace")

    def fetch(self, ticker: str) -> Dict[str, Any]:
        symbol = self._to_stooq_symbol(ticker)
        url = _STOOQ_URL.format(symbol=symbol)

        try:
            text = self._http_get(url)
        except Exception as exc:  # 网络错误 -> 触发 fallback / 空 context
            raise DataProviderError(f"stooq request failed for {ticker}: {exc}") from exc

        rows = [line for line in text.strip().splitlines() if line.strip()]
        if len(rows) < 2:
            raise DataProviderError(f"stooq returned no rows for {ticker}")

        header = [h.strip().lower() for h in rows[0].split(",")]
        values = rows[1].split(",")
        if len(values) < len(header):
            raise DataProviderError(f"stooq malformed row for {ticker}: {rows[1]!r}")

        record = dict(zip(header, [v.strip() for v in values]))

        # Stooq 对无数据的字段返回 'N/D'
        close_raw = record.get("close", "")
        if not close_raw or close_raw.upper() == "N/D":
            raise DataProviderError(f"stooq has no quote for {ticker}")

        close = safe_num(close_raw)
        if close <= 0:
            raise DataProviderError(f"stooq invalid close for {ticker}: {close_raw!r}")

        volume = safe_num(record.get("volume"))

        fields: Dict[str, Any] = {
            "price": close,
            "volume": volume,
            "data_source": self.name,
        }
        # 当日涨跌：与其他数据源一致，相对**前收盘**（小数形式）。v14.5 之前这里用
        # 开盘→收盘，口径不同却叫同一个名字。快照 CSV（sd2t2ohlcv）不含前收盘，
        # 只有响应里真有前收盘列时才计算；否则不给 change_pct（context 默认 0，
        # 与 finnhub / yfinance 拿不到前收盘时的处理一致），不再用开盘价冒充。
        prev_raw = next((record[k] for k in _PREV_CLOSE_COLUMNS if record.get(k)), "")
        prev_close = safe_num(prev_raw) if prev_raw.upper() != "N/D" else 0.0
        if prev_close > 0:
            fields["change_pct"] = close / prev_close - 1.0
        return fields
