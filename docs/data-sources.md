[🇺🇸 English](en/data-sources.md) | 🇨🇳 中文

# 📊 数据源API集成方案

本文档介绍如何为投资分析Skill集成实时数据API，覆盖股票行情、财务数据、期权数据、13F持仓等。

> **注意**：第一至六节是早期设计阶段的独立示例代码（未必与 `src/augur/` 的实际实现一致）；**当前实际的 provider 链、环境变量、缓存与 EDGAR 行为见第七、八、九节**。

---

## 一、推荐API方案

### 1. Yahoo Finance API（免费，推荐）

**优点**：免费、数据全面、覆盖全球市场、无需申请

**集成方式**：使用 `yfinance` Python库

```python
import yfinance as yf

# 获取股票数据
ticker = yf.Ticker("00700.HK")

# 实时/历史价格
hist = ticker.history(period="1d")  # 当日价格
hist = ticker.history(period="1y")  # 1年历史

# 财务报表
income_stmt = ticker.financials        # 利润表
balance_sheet = ticker.balance_sheet    # 资产负债表
cash_flow = ticker.cashflow             # 现金流量表

# 推荐数据
recommendations = ticker.recommendations  # 分析师评级
analyst_price_targets = ticker.analyst_price_targets  # 目标价

# 期权数据
options = ticker.options                  # 到期日
calls = ticker.option_chain(date)[0]     # Call期权链
puts = ticker.option_chain(date)[1]      # Put期权链

# 关键统计
info = ticker.info  # PE、EPS、股息、50日均价等全部信息
```

### 2. Alpha Vantage（免费/付费）

**优点**：专业财务数据、GAAP/IFRS财报、实时价格

**申请**：https://www.alphavantage.co/ （免费API Key）

```python
import requests

API_KEY = "YOUR_FREE_KEY"
BASE_URL = "https://www.alphavantage.co/query"

# 股票报价
def get_quote(symbol):
    url = f"{BASE_URL}?function=GLOBAL_QUOTE&symbol={symbol}&apikey={API_KEY}"
    return requests.get(url).json()

# 财报
def get_income_statement(symbol):
    url = f"{BASE_URL}?function=INCOME_STATEMENT&symbol={symbol}&apikey={API_KEY}"
    return requests.get(url).json()

# 关键技术指标
def get_overview(symbol):
    url = f"{BASE_URL}?function=OVERVIEW&symbol={symbol}&apikey={API_KEY}"
    return requests.get(url).json()
```

### 3. SEC EDGAR API（免费，13F持仓）

**用途**：13F机构持仓、8-K重大事件、10-K/10-Q年报季报

```python
import requests

# 获取公司 XBRL 财务事实（companyfacts，注意：这不是13F持仓，13F需解析 type=13F 的 filing）
def get_13f_filings(cik):
    url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"
    headers = {"User-Agent": "Your Name your@email.com"}
    return requests.get(url, headers=headers).json()

# 获取最新13F
def get_latest_13f(cik):
    url = f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={cik}&type=13F&owner=include&count=1"
    return requests.get(url, headers={"User-Agent": "Your Name your@email.com"}).text

# 搜索公司CIK
def search_company(company_name):
    url = f"https://www.sec.gov/cgi-bin/browse-edgar?action=companysearch&company={company_name}"
    return requests.get(url, headers={"User-Agent": "Your Name your@email.com"}).text
```

### 4. Finnhub（免费/付费）

**优点**：实时技术指标、蜡烛图、新闻情绪

**申请**：https://finnhub.io/ （免费tier可用）

```python
import requests

API_KEY = "YOUR_KEY"
BASE_URL = "https://finnhub.io/api/v1"

# 蜡烛图数据
def get_candles(symbol, resolution="D", from_time=None, to_time=None):
    url = f"{BASE_URL}/stock/candle?symbol={symbol}&resolution={resolution}&from={from_time}&to={to_time}&token={API_KEY}"
    return requests.get(url).json()

# 技术指标
def get_technical_indicators(symbol, indicator="sma", params={}):
    url = f"{BASE_URL}/scan/technical-indicator?symbol={symbol}&indicator={indicator}&token={API_KEY}"
    return requests.get(url).json()

# 分析师评级
def get_recommendations(symbol):
    url = f"{BASE_URL}/stock/recommendation?symbol={symbol}&token={API_KEY}"
    return requests.get(url).json()

# 收益日历
def get_earnings_calendar(from_date, to_date):
    url = f"{BASE_URL}/calendar/earnings?from={from_date}&to={to_date}&token={API_KEY}"
    return requests.get(url).json()
```

### 5. Crunchbase（VC/一级市场）

**用途**：融资历史、估值、创始人信息、投资方

```python
# Crunchbase API (需要付费，但有免费tier)
# https://data.crunchbase.com/docs

# 替代：使用其他公开的VC数据API（本项目未接入）
```

---

## 二、集成到分析流程

### 数据获取工作流

```
分析请求 → 自动获取数据 → 数据处理 → 分析输出
              ↓
    ┌─────────┬─────────┬─────────┐
    ↓         ↓         ↓         ↓
  行情API   财报API   13F API   期权API
    ↓         ↓         ↓         ↓
  实时价格  财务数据  机构持仓  波动率
```

### Python数据获取脚本示例

```python
#!/usr/bin/env python3
"""
投资分析数据获取脚本
自动获取股票行情、财务数据、技术指标、分析师评级
"""

import yfinance as yf
import json
from datetime import datetime, timedelta

class StockDataFetcher:
    def __init__(self, ticker: str):
        self.ticker = ticker
        self.t = yf.Ticker(ticker)

    def get_price(self):
        """获取实时价格"""
        hist = self.t.history(period="1d")
        if not hist.empty:
            return {
                "current_price": hist['Close'].iloc[-1],
                "open": hist['Open'].iloc[0],
                "high": hist['High'].iloc[-1],
                "low": hist['Low'].iloc[-1],
                "volume": hist['Volume'].iloc[-1]
            }

    def get_technicals(self):
        """获取技术指标"""
        info = self.t.info
        hist_50d = self.t.history(period="3mo")
        hist_200d = self.t.history(period="1y")

        return {
            "pe_ratio": info.get("trailingPE"),
            "forward_pe": info.get("forwardPE"),
            "eps": info.get("trailingEps"),
            "dividend_yield": info.get("dividendYield"),
            "ma_50": hist_50d['Close'].mean() if len(hist_50d) >= 50 else None,
            "ma_200": hist_200d['Close'].mean() if len(hist_200d) >= 200 else None,
            "52w_high": info.get("fiftyTwoWeekHigh"),
            "52w_low": info.get("fiftyTwoWeekLow"),
            "beta": info.get("beta"),
            "rsi_14": self._calculate_rsi(14),
        }

    def _calculate_rsi(self, period=14):
        """计算RSI"""
        hist = self.t.history(period="3mo")
        if len(hist) < period:
            return None
        delta = hist['Close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
        rs = gain / loss
        rsi = 100 - (100 / (1 + rs))
        return rsi.iloc[-1]

    def get_financials(self):
        """获取财务数据"""
        try:
            income = self.t.financials
            balance = self.t.balance_sheet
            cashflow = self.t.cashflow
            return {
                "revenue": income.loc['Total Revenue'].iloc[0] if 'Total Revenue' in income.index else None,
                "net_income": income.loc['Net Income'].iloc[0] if 'Net Income' in income.index else None,
                "gross_profit": income.loc['Gross Profit'].iloc[0] if 'Gross Profit' in income.index else None,
                "total_assets": balance.loc['Total Assets'].iloc[0] if 'Total Assets' in balance.index else None,
                "total_equity": balance.loc['Total Stockholder Equity'].iloc[0] if 'Total Stockholder Equity' in balance.index else None,
                "operating_cashflow": cashflow.loc['Operating Cash Flow'].iloc[0] if 'Operating Cash Flow' in cashflow.index else None,
                "capital_expenditure": cashflow.loc['Capital Expenditures'].iloc[0] if 'Capital Expenditures' in cashflow.index else None,
            }
        except Exception as e:
            return {"error": str(e)}

    def get_analyst_data(self):
        """获取分析师数据"""
        info = self.t.info
        recommendations = self.t.recommendations
        return {
            "target_price": info.get("targetMeanPrice"),
            "target_low": info.get("targetLowPrice"),
            "target_high": info.get("targetHighPrice"),
            "recommendation": info.get("recommendationKey"),
            "analyst_count": info.get("numberOfAnalystOpinions"),
            "recent_recommendations": recommendations.to_dict() if recommendations is not None else None
        }

    def get_all_data(self):
        """获取所有数据"""
        return {
            "ticker": self.ticker,
            "timestamp": datetime.now().isoformat(),
            "price": self.get_price(),
            "technicals": self.get_technicals(),
            "financials": self.get_financials(),
            "analyst": self.get_analyst_data()
        }

# 使用示例
if __name__ == "__main__":
    fetcher = StockDataFetcher("00700.HK")
    data = fetcher.get_all_data()
    print(json.dumps(data, indent=2, ensure_ascii=False, default=str))
```

---

## 三、13F机构持仓获取

```python
import requests
from bs4 import BeautifulSoup

def get_13f_holdings(company_name_or_cik):
    """
    获取13F机构持仓数据
    """
    # 如果输入的是公司名，先搜索CIK
    if not company_name_or_cik.isdigit():
        search_url = f"https://www.sec.gov/cgi-bin/browse-edgar?company={company_name_or_cik}&type=13F&count=1"
        headers = {"User-Agent": "Your Name your@email.com"}
        response = requests.get(search_url, headers=headers)
        soup = BeautifulSoup(response.text, 'html.parser')
        # 找到CIK...
        cik = soup.find('a', {'id': 'documentsButton'})['href'].split('CIK=')[1].split('&')[0]
    else:
        cik = company_name_or_cik

    # 获取最新的13F filing
    filings_url = f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={cik}&type=13F&count=1"
    headers = {"User-Agent": "Your Name your@email.com", "Accept-Encoding": "gzip, deflate"}
    response = requests.get(filings_url, headers=headers)

    return response.text
```

---

## 四、完整数据分析工具

```python
#!/usr/bin/env python3
"""
完整投资分析数据工具
支持：行情、财务、技术指标、分析师评级、13F持仓、期权
"""

import yfinance as yf
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import requests
from bs4 import BeautifulSoup
import json

class InvestmentAnalysisTool:
    def __init__(self, ticker: str, market="US"):
        """
        初始化
        market: US, HK, CN, JP, EU
        """
        self.ticker = ticker
        self.market = market
        self.t = yf.Ticker(ticker)

    # ========== 行情数据 ==========
    def get_realtime_quote(self):
        """实时行情"""
        info = self.t.info
        hist = self.t.history(period="1d")
        hist_1y = self.t.history(period="1y")

        return {
            "symbol": self.ticker,
            "name": info.get("longName"),
            "price": info.get("currentPrice") or info.get("regularMarketPrice"),
            "change": info.get("regularMarketChange"),
            "change_pct": info.get("regularMarketChangePercent"),
            "open": info.get("regularMarketOpen"),
            "high": info.get("regularMarketDayHigh"),
            "low": info.get("regularMarketDayLow"),
            "volume": info.get("regularMarketVolume"),
            "avg_volume": info.get("averageVolume"),
            "market_cap": info.get("marketCap"),
            "pe_ratio": info.get("trailingPE"),
            "forward_pe": info.get("forwardPE"),
            "dividend": info.get("dividendRate"),
            "dividend_yield": info.get("dividendYield"),
            "52w_high": info.get("fiftyTwoWeekHigh"),
            "52w_low": info.get("fiftyTwoWeekLow"),
            "50d_ma": hist_1y['Close'].tail(50).mean() if len(hist_1y) >= 50 else None,
            "200d_ma": hist_1y['Close'].tail(200).mean() if len(hist_1y) >= 200 else None,
        }

    # ========== 财务数据 ==========
    def get_financials(self):
        """完整财务报表"""
        return {
            "income_statement": self._safe_get_data(self.t.financials),
            "balance_sheet": self._safe_get_data(self.t.balance_sheet),
            "cash_flow": self._safe_get_data(self.t.cashflow),
            "quarterly_financials": self._safe_get_data(self.t.quarterly_financials),
        }

    def _safe_get_data(self, df):
        """安全获取DataFrame"""
        if df is None or df.empty:
            return None
        return df.to_dict()

    # ========== 技术指标 ==========
    def get_technical_analysis(self):
        """技术指标计算"""
        hist_3m = self.t.history(period="3mo")
        hist_1y = self.t.history(period="1y")
        hist_2y = self.t.history(period="2y")

        close = hist_3m['Close']
        close_1y = hist_1y['Close']

        return {
            "rsi_14": self._calc_rsi(close, 14),
            "rsi_28": self._calc_rsi(close, 28),
            "macd": self._calc_macd(close),
            "sma_20": float(close.tail(20).mean()) if len(close) >= 20 else None,
            "sma_50": float(close_1y.tail(50).mean()) if len(close_1y) >= 50 else None,
            "sma_200": float(hist_2y['Close'].tail(200).mean()) if len(hist_2y) >= 200 else None,
            "ema_12": self._calc_ema(close, 12),
            "ema_26": self._calc_ema(close, 26),
            "bollinger_upper": self._calc_bollinger(close, 20, 2)[0],
            "bollinger_lower": self._calc_bollinger(close, 20, 2)[1],
            "atr_14": self._calc_atr(hist_3m, 14),
        }

    def _calc_rsi(self, prices, period=14):
        delta = prices.diff()
        gain = delta.where(delta > 0, 0).rolling(window=period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
        rs = gain / loss
        return float(100 - (100 / (1 + rs)).iloc[-1])

    def _calc_macd(self, prices, fast=12, slow=26, signal=9):
        ema_fast = prices.ewm(span=fast).mean()
        ema_slow = prices.ewm(span=slow).mean()
        macd_line = ema_fast - ema_slow
        signal_line = macd_line.ewm(span=signal).mean()
        histogram = macd_line - signal_line
        return {
            "macd": float(macd_line.iloc[-1]),
            "signal": float(signal_line.iloc[-1]),
            "histogram": float(histogram.iloc[-1])
        }

    def _calc_ema(self, prices, period):
        return float(prices.ewm(span=period).mean().iloc[-1])

    def _calc_bollinger(self, prices, period=20, std_dev=2):
        sma = prices.rolling(window=period).mean()
        std = prices.rolling(window=period).std()
        upper = sma + (std * std_dev)
        lower = sma - (std * std_dev)
        return float(upper.iloc[-1]), float(lower.iloc[-1])

    def _calc_atr(self, hist, period=14):
        high_low = hist['High'] - hist['Low']
        high_close = np.abs(hist['High'] - hist['Close'].shift())
        low_close = np.abs(hist['Low'] - hist['Close'].shift())
        ranges = pd.concat([high_low, high_close, low_close], axis=1)
        true_range = ranges.max(axis=1)
        return float(true_range.rolling(window=period).mean().iloc[-1])

    # ========== 分析师评级 ==========
    def get_analyst_consensus(self):
        """分析师共识评级"""
        info = self.t.info
        recommendations = self.t.recommendations

        rec_summary = {}
        if recommendations is not None and not recommendations.empty:
            rec_summary = recommendations['To Grade'].value_counts().to_dict()

        return {
            "recommendation": info.get("recommendationKey"),
            "target_mean": info.get("targetMeanPrice"),
            "target_high": info.get("targetHighPrice"),
            "target_low": info.get("targetLowPrice"),
            "analyst_count": info.get("numberOfAnalystOpinions"),
            "recommendation_summary": rec_summary,
            "earnings_history": self.t.earnings_history.to_dict() if hasattr(self.t, 'earnings_history') and self.t.earnings_history is not None else None,
        }

    # ========== 期权数据 ==========
    def get_options_data(self):
        """期权链数据"""
        try:
            dates = self.t.options
            if not dates:
                return None

            # 获取最近的到期日
            nearest_date = dates[0]
            chain = self.t.option_chain(nearest_date)

            return {
                "expiration": nearest_date,
                "calls": {
                    "implied_volatility": chain.calls['impliedVolatility'].head(10).tolist(),
                    "open_interest": chain.calls['openInterest'].head(10).tolist(),
                    "volume": chain.calls['volume'].head(10).tolist(),
                    "strike": chain.calls['strike'].head(10).tolist(),
                    "last_price": chain.calls['lastPrice'].head(10).tolist(),
                },
                "puts": {
                    "implied_volatility": chain.puts['impliedVolatility'].head(10).tolist(),
                    "open_interest": chain.puts['openInterest'].head(10).tolist(),
                    "volume": chain.puts['volume'].head(10).tolist(),
                    "strike": chain.puts['strike'].head(10).tolist(),
                    "last_price": chain.puts['lastPrice'].head(10).tolist(),
                },
                "iv_percentile": self.t.info.get("impliedVolatility"),
            }
        except Exception as e:
            return {"error": str(e)}

    # ========== 整合输出 ==========
    def generate_analysis_data(self):
        """生成完整的分析数据"""
        return {
            "ticker": self.ticker,
            "generated_at": datetime.now().isoformat(),
            "quote": self.get_realtime_quote(),
            "financials": self.get_financials(),
            "technicals": self.get_technical_analysis(),
            "analyst": self.get_analyst_consensus(),
            "options": self.get_options_data(),
        }


# ========== 使用示例 ==========
if __name__ == "__main__":
    # 港股腾讯
    tool_hk = InvestmentAnalysisTool("00700.HK")
    data_hk = tool_hk.generate_analysis_data()
    print(json.dumps(data_hk, indent=2, ensure_ascii=False, default=str))

    # 美股苹果
    tool_us = InvestmentAnalysisTool("AAPL")
    data_us = tool_us.generate_analysis_data()
    print(json.dumps(data_us, indent=2, ensure_ascii=False, default=str))

    # A股宁德时代
    tool_cn = InvestmentAnalysisTool("300750.SZ")
    data_cn = tool_cn.generate_analysis_data()
    print(json.dumps(data_cn, indent=2, ensure_ascii=False, default=str))
```

---

## 五、快速安装

```bash
# 安装依赖
pip install yfinance pandas numpy requests beautifulsoup4 lxml

# 运行
python investment_analysis_tool.py
```

---

## 六、数据源对比

| 数据源 | 行情 | 财报 | 技术指标 | 期权 | 13F | 费用 |
|--------|------|------|----------|-------|------|------|
| Yahoo Finance (yfinance) | ✅ | ✅ | ✅ | ✅ | ❌ | 免费 |
| Alpha Vantage | ✅ | ✅ | ✅ | ❌ | ❌ | 免费tier |
| SEC EDGAR | ❌ | ✅ | ❌ | ❌ | ✅ | 免费 |
| Finnhub | ✅ | ✅ | ✅ | ✅ | ❌ | 免费tier |
| Bloomberg | ✅ | ✅ | ✅ | ✅ | ✅ | 付费 |
| Wind | ✅ | ✅ | ✅ | ✅ | ✅ | 付费 |

---

## 七、2026-07-11 现状更新：实际实现 vs 本文档设计

本文档写于早期设计阶段，示例代码是独立函数风格；实际落地在 `src/augur/datasources/` 里演化成了统一的 `DataProvider` 抽象基类 + provider 链模式（`default_providers()` 按 yfinance → finnhub(需key) → alphavantage(需key) 顺序尝试（stooq 端点 404，v15 起移出默认链）；`data.py` 的 `_build_context_from_providers` 取**第一个成功返回非空数据的 provider**，抛异常或返回空则降级到下一个，不做多源合并；全部失败返回 `data_source="none"` 的空 MarketContext 并附 `data_error`）。这是调研过 OpenBB 等开源金融数据项目后确认的行业标准做法（fallback chain + 按已配置 key 动态组装），不是本项目自创，说明当前架构方向是对的。

**已确认的现状变化（2026-07-11 实测，非猜测）**：

- **Stooq 已失效**：`/q/l/` 报价端点对任意 symbol 返回 404，`/q/d/l/` 历史端点返回反爬虫 JS 挑战页。二者都是 stooq 一侧的变更（详见 `stooq_provider.py` 里的记录），v15 起已从 `default_providers()` 移除，不再是兜底源；`StooqProvider` 仍可单独导入使用，`augur doctor` 把它列为已退役。
- **本地开发环境的 yfinance TLS 问题已定位并修复**：`.venv` 此前用 macOS CommandLineTools 自带的 python3.9（链接 Apple LibreSSL 2.8.3），导致 yfinance 底层的 `curl_cffi`（用于 TLS 指纹伪装绕过反爬）报 `SSLError: invalid library`。这不是 augur 的代码 bug，是本机开发环境的 Python 构建链问题——之前几次 CHANGELOG 里"working around this environment's unrelated broken yfinance/curl_cffi TLS issue"说的就是这个。用 homebrew 的 python3.12（链接真 OpenSSL 3.6.3）重建 `.venv` 后，真实 `yfinance.Ticker("AAPL").info` 调用恢复正常（验证返回 `currentPrice=315.32`）。旧 venv 备份在 `.venv.old-libressl-backup/`（未纳入 git，本机专属，未来确认无需回退可删）。
- **代码层面无需改动即可接入 Finnhub/Alpha Vantage**：`src/augur/datasources/__init__.py` 的 `default_providers()` 已经是"配了 key 就自动加入链"的设计，用户只需设置环境变量 `FINNHUB_API_KEY`（免费 tier 60 req/min，覆盖面最广）/`ALPHAVANTAGE_API_KEY`（免费 tier 仅 25 req/day，做兜底备选）即可生效，不需要额外开发。注意：provider 链只读进程环境变量（`is_configured()` 检查 `os.environ`），`src/` 内没有 `.env` 加载逻辑，需自行 `export` 或由进程管理器注入；Dashboard Settings 页保存的 `datasource_keys` 目前只用于「测试连接」，不会让 key 进入 provider 链。

**调研到的、当前未接入的候选数据源**（供未来评估，均未验证，只是列出选项）：

| 数据源 | 免费额度 | 相对 Finnhub 的差异点 |
|--------|----------|----------------------|
| Twelve Data | 有免费 tier，含 WebSocket 实时推送 | 全球交易所覆盖更广；augur 目前是轮询模式，WebSocket 优势用不上 |
| EODHD | 免费 tier 较窄 | 主打历史 EOD 数据全面 |
| Financial Modeling Prep (FMP) | 有免费 tier | 财报/估值指标覆盖类似 Finnhub |

IEX Cloud 已于 2024 年 8 月停止服务，网上仍有旧推荐信息，不要采信。

*本节为本机开发环境排障 + 数据源现状核对记录，不改变本文档第一至六节的原始设计方案。*

---

## 八、环境变量与缓存（2026-10 核对 `src/`）

| 变量 | 作用 | 默认 |
|------|------|------|
| `FINNHUB_API_KEY` | 非空即把 Finnhub 加入 provider 链 | 未设置 = 不加入 |
| `ALPHAVANTAGE_API_KEY` | 非空即把 Alpha Vantage 加入 provider 链 | 未设置 = 不加入 |
| `AUGUR_EDGAR_CONTACT_EMAIL` | SEC EDGAR `User-Agent`（`augur-agents (<email>)`）中的联系邮箱 | 未设置时用占位邮箱 `augur-agents-user@example.com` 并告警一次；长期用占位邮箱有被 SEC 限流/封 IP 的风险 |
| `AUGUR_DATA_DIR` | 数据根目录，EDGAR 缓存、`earnings_calendar.json` 都在其下 | `~/.augur` |
| `AUGUR_EDGAR_GUIDANCE_EXTRACTION` | 设为 `1`/`true`/`yes` 开启 EDGAR 指引文本抽取 | 关闭 |
| `AUGUR_WATCHLIST_FETCH_DELAY` | 定时任务逐个抓取 watchlist 的间隔（秒） | `3.0` |
| `REDDIT_CLIENT_ID` / `REDDIT_CLIENT_SECRET` | 社交情绪的 Reddit 来源（`augur sentiment`、`/api/sentiment`）；不设时只用 StockTwits | 未设置 = 不取 Reddit |
| `AUGUR_SENTIMENT_DEMO` | 设为 `1` 时，社交情绪在取不到任何来源时显示标明 DEMO 的占位分数（`data_source="mock"`）；v15 起默认不再显示占位值 | 关闭 |

**缓存**：

- 行情/基本面：`data.py` 进程内内存缓存，TTL **180 秒**，上限 100 条（超出后按时间戳淘汰到 80 条）；`clear_cache()` 清空，`reset_providers_cache()` 重建 provider 链。
- EDGAR（落盘，目录 `<data dir>/edgar_cache/`，默认 `~/.augur/edgar_cache/`）：`company_tickers.json`（ticker→CIK 映射）TTL **7 天**（v15：进程内也只保留 7 天；下载失败且没有可用旧缓存时不记住失败结果，60 秒后重试）；每个 CIK 的 companyfacts 与 `submissions_<cik>.json` TTL **24 小时**；若重新抓取失败，`get_submissions` 会退回旧缓存文件。

**EDGAR 行为**（`src/augur/consensus/edgar_fundamentals.py`）：令牌桶限速 **10 req/s**（SEC 公开上限）；HTTP 超时 15 秒；瞬时网络错误重试 1 次，HTTP 4xx 不重试；CIK 映射来自 `https://www.sec.gov/files/company_tickers.json`，companyfacts / submissions 来自 `data.sec.gov`。

## 九、SEC 8-K Item 2.02 财报日回填

`src/augur/earnings_calendar.py` 用来填充 `<data dir>/earnings_calendar.json`（`augur earnings` 与 watchlist 财报队列读取的日历）。

- **读取什么**：通过上面的 EDGAR 客户端（CIK 查询、User-Agent、限速、磁盘缓存全部复用）取每个 ticker 的 submissions，筛选 form 为 `8-K` / `8-K/A` 且 `items` 含 `2.02`（"Results of Operations and Financial Condition"）、申报日不晚于今天的记录，作为**历史财报日**（`confidence: "historical"`，`source: "sec_8k_2.02"`，带 `accession`）。
- **估计日期**：至少 2 个历史事件时，取最近至多 4 个申报间隔的中位数天数，加到最近一次申报日上，生成**至多一个**下次财报日，标记 `confidence: "estimated"`、`source: "estimated_from_8k_cadence"`。它来自申报节奏，不是公司公告，永远不会标为 `confirmed`。
- **合并规则**：同 ticker 同日期已存在的条目优先，只补缺失日期，不覆盖用户手写内容；仅在确有新增时才原子写文件。日历文件无法解析时中止回填（拒绝覆盖）。单个 ticker 的抓取失败只记录在报告里，不中断其他 ticker。
- **命令**：`augur earnings --backfill`（不带 `-t` 时对 watchlist 全部 ticker；可用 `-t AAPL -t MSFT` 指定）。输出每个 ticker 新增条数及其中估计条数。

```bash
export AUGUR_EDGAR_CONTACT_EMAIL=you@example.com
augur earnings --backfill -t AAPL -t MSFT
augur earnings --days 30
```

## 十、ETF 数据、新浪净值接口与汇率（v14，核对 `src/`）

### 识别

`src/augur/datasources/fund_profile.py`：yfinance `quoteType` 为 `ETF` / `MUTUALFUND`，或 A 股代码 `.SS` 开头 51/56/58、`.SZ` 开头 15，即设 `MarketContext.asset_type = "etf"`。代码规则在 `data.py` 里对不报 `quoteType` 的数据源也执行一次。

### `MarketContext.etf` 字段（键的定义见 `src/augur/etf.py`）

| 键 | 含义 | yfinance 来源 |
|---|---|---|
| `aum_usd_bn` | 规模，十亿美元 | `info.totalAssets`（或 `netAssets`）× 汇率 |
| `expense_ratio` | 年费率，小数（0.000945 = 0.0945%） | `info.netExpenseRatio`（或 `annualReportExpenseRatio`），百分数自动换成小数 |
| `yield` | 分红率，小数 | `info.yield` |
| `category` | 基金类别 | `info.category` 或 `funds_data.fund_overview` |
| `nav` / `nav_date` / `nav_date_inferred` | 单位净值、净值日期、日期是否为推断 | `info.navPrice`（没有日期，取最近一根 K 线的前一个交易日，`nav_date_inferred=True`）；A 股见下 |
| `premium_pct` | 溢价折价，百分数（+0.04 = +0.04%），用净值日期当天的收盘价计算 | — |
| `top10_weight` / `hhi` | 前十大持仓合计权重、持仓 HHI | `funds_data.top_holdings` |
| `sector_weights` / `asset_classes` | 行业与资产类别权重 | `funds_data.sector_weightings` / `asset_classes` |
| `turnover` | 换手率 | `funds_data.fund_operations` |
| `spread_pct` | 买卖价差占中间价的百分比 | `info.bid` / `info.ask` |
| `dollar_volume` | 日均成交额（美元） | 平均成交量 × 价格 × 汇率 |
| `portfolio_pe` / `portfolio_pb` | 成分股口径的 PE / PB | `info.trailingPE` / `priceToBook`（基金的 `ctx.pe` / `ctx.pb` 置 0） |
| `source` | 数据来源 | `"yfinance"`；A 股为 `"yfinance+sina"`，有净值历史时为 `"yfinance+sina+eastmoney"` |

任何一项取不到都只是缺这个键，不会让整个概况失败。体检清单（`augur.etf.assess_etf`）的阈值：费率 > 0.50% 偏高、> 1.00% 很高；规模 < $5000 万有清盘风险；|溢价折价| > 1%；前十大 > 50%；价差 > 0.5%；持续溢价 / 折价（至少 20 个交易日里一半以上 \|溢价折价\| > 1%，v14.2）。缺数据的项列为"未检查"。基金不走 SEC EDGAR 覆盖层（基金报 N-PORT，不报 10-K）。

### A 股 ETF 净值：新浪行情

`src/augur/datasources/cn_fund_nav_provider.py`。yfinance 没有沪深 ETF 的净值，改用新浪的公开行情接口（无需 key，但要带 `Referer: https://finance.sina.com.cn`）：

```
GET https://hq.sinajs.cn/list=f_510300,sh510300
```

`f_<代码>` 返回名称、单位净值、累计净值、前一日净值、**净值日期**、基金规模；`sh` / `sz` 行情用于在 yfinance 缺那一天 K 线时补净值日期当天的收盘价。响应是 GBK 编码，超时 5 秒。这不是官方 API：任何失败（网络、HTTP 状态、格式变化）都返回空，ETF 概况就没有净值，不会报错中断。目前 A 股 ETF 有净值、溢价折价及其历史（见下），没有规模、费率、持仓和实时 IOPV。

### A 股 ETF 净值历史：东方财富（v14.2）

`src/augur/datasources/cn_fund_nav_history.py`。东方财富的基金 F10 接口按日期倒序返回单位净值，需要带 `Referer: https://fundf10.eastmoney.com/`：

```
GET https://api.fund.eastmoney.com/f10/lsjz?fundCode=510300&pageIndex=1&pageSize=20
```

服务端 `pageSize` 最大 20，约 60 个交易日需要 3 次请求（每次超时 5 秒），结果在磁盘缓存 6 小时；离线或出错时用过期缓存，再不行就为空。新增键：`premium_hist_days` / `premium_hist_start` / `premium_hist_end`（有净值和收盘价的交易日数与起止日期）、`premium_hist_mean_pct`（平均溢价，百分数）、`premium_hist_max_abs_pct`（最大 \|溢价\|）、`premium_hist_days_above`（\|溢价\| > 1% 的天数）；ETF 概况的 `source` 变为 `yfinance+sina+eastmoney`。每个净值和同一天的**未复权**收盘价比较：复权收盘价会在每次分红前显示假的折价，所以只在最近一次分红之后使用；最近一次 yfinance 拆分或东方财富份额折算之前的交易日不用（Yahoo 的"未复权"收盘价其实已按拆分调整）。这不是官方 API。

### 美股、港股基金的总回报（v14.2）

`augur.datasources.fund_profile.fetch_fund_performance` 只读 Yahoo `fundPerformance.performanceOverview`（今年以来、1 年、3 年和 5 年年化，带截止日期），多一次 quoteSummary 请求；新增键 `return_ytd_pct` / `return_1y_pct` / `return_3y_ann_pct` / `return_5y_ann_pct` / `returns_as_of`。这是唯一能用复权价格历史复现的数据块（SPY、QQQ、2800.HK 误差在 0.05 个百分点内）；`trailingReturns`、`info["ytdReturn"]` 和同类基金数据块不用。A 股基金返回 404，没有总回报。这些基金不推算净值历史和跟踪误差。

### 汇率

`src/augur/datasources/yfinance_provider.py`：汇率取 yfinance `<CCY>USD=X` 最近 5 天里最后一个收盘价，成功结果在进程内缓存 6 小时，失败不缓存。市值、EV、规模按交易货币的汇率换算；FCF、营收、EBITDA、现金、负债按财报货币（`financialCurrency`）的汇率换算；价格保持交易货币。`GBp`、`ZAc`、`ILA` 这类以辅币报价的品种，金额先换成主币再换美元。任何一边拿不到汇率时**全部不换算**（不会出现一半美元一半本币），`fx_rate_usd` 为 0，并在 `ctx.data_warnings` 写明原因，输出里金额标本币。

## 十、代码换了 SEC 实体时（v14.4，前身实体）

SEC 的 `company_tickers.json` 给的是**今天**持有该代码的实体。公司做了控股公司重组后，
代码会指向一个新的 CIK，而年报（10-K）和 XBRL 历史还留在原来的 CIK 名下，原实体已没有代码。
例：XOM 自 2026-07 起映射到 ExxonMobil Holdings Corp（CIK 2115436，暂无 10-K），
历年 10-K 在 Exxon Mobil Corp（CIK 34088）名下。

`EdgarClient.get_entities(ticker)` 会给出“映射实体 + 前身实体”：

- **从 SEC 数据找**：只在映射实体自己的近期申报里没有 10-K 时才查。它近期的
  10-K/10-Q 若有一份的 accession 前缀是别的 CIK，且该 CIK 的申报列表里也有同一份
  （联合申报，排除了代申报机构）、该 CIK 没有代码、并有自己的 10-K（且都早于映射实体的
  第一份 10-K，排除每年合并申报的母子公司），就认定为前身。XOM 的 2026 年 Q2 10-Q
  （0000034088-26-000093）就是两家联合申报。
- **显式对照表** `_PREDECESSOR_OVERRIDES`（`consensus/edgar_fundamentals.py`）：联合申报滚出
  近期列表后仍保持关联。每一条都要写注释说明证据；目前只有 XOM。

用到的地方：基本面（实时叠加与历史回放，companyfacts 合并，前身记录带 `augur_cik`）、
`augur risk-review`（按申报实体下载 10-K）、财报日回填、Form 4 内部人交易、MD&A 指引、
技能里的年度财务证据。普通代码（如 AAPL、MSFT）不触发查找，不多发请求，输出不变。
用了前身实体时输出会写明：`augur fetch` 的数据来源行
（“filed by EXXON MOBIL CORP (CIK 34088), predecessor of …”）、`augur backtest` 的
“Fundamentals filed by …” 行与 `pnl.sec_entity`、`augur risk-review` 的 10-K 行
（JSON 为 `sec_new_entity` / `sec_prev_entity`）。

**自由现金流（FCF）口径（v15.0.1）**：yfinance 的 `freeCashflow` 是 Yahoo 自己估算的 *levered* 自由现金流（TTM），不是“经营现金流 − 资本开支”，对资本开支大的公司差得很远（MSFT 为 $3.0B，FY2026 10-K 为 $67.0B；AAPL 为 $105.7B，FY2026 10-K 为 $136.1B）。美国申报公司的实时 FCF 现在取最近一份 10-K 的经营现金流 − 资本开支，与 `filing-delta` 和历史回放同一口径；取不到 10-K 数据（非美国上市等）时才用 Yahoo 的数，dossier 分歧图里会标明“latest 10-K, operating cash flow - capex” 或 “Yahoo levered FCF, TTM”。
