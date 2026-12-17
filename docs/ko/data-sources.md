[English](../en/data-sources.md) | [中文](../data-sources.md) | [日本語](../ja/data-sources.md) | 한국어

> 이 번역은 v15.0.1 시점의 [docs/en/data-sources.md](../en/data-sources.md)를 따릅니다. 내용이 다르면 원문이 우선합니다.

# 데이터 제공자 API 연동 가이드

이 문서는 투자 분석 Skill에 실시간 데이터 API를 연동하는 방법을 설명합니다. 주가 시세, 재무 데이터, 옵션 데이터, 13F 보유 내역 등을 다룹니다.

> **참고**: 1-6절은 초기 설계 단계의 예시입니다(`src/augur/`와 반드시 일치하지는 않는 독립 코드). **실제 제공자 체인, 환경 변수, 캐시, EDGAR 동작은 7-9절에 있습니다.**

---

## 1. 권장 API 옵션

### 1. Yahoo Finance API(무료, 권장)

**장점**: 무료, 폭넓은 데이터, 전 세계 시장 커버, 신청 불필요

**연동 방법**: `yfinance` Python 라이브러리 사용

```python
import yfinance as yf

# Get stock data
ticker = yf.Ticker("00700.HK")

# Real-time/historical prices
hist = ticker.history(period="1d")  # Today's price
hist = ticker.history(period="1y")  # 1 year history

# Financial statements
income_stmt = ticker.financials        # Income statement
balance_sheet = ticker.balance_sheet    # Balance sheet
cash_flow = ticker.cashflow             # Cash flow statement

# Recommendations
recommendations = ticker.recommendations  # Analyst ratings
analyst_price_targets = ticker.analyst_price_targets  # Price targets

# Options data
options = ticker.options                  # Expiration dates
calls = ticker.option_chain(date)[0]     # Call option chain
puts = ticker.option_chain(date)[1]      # Put option chain

# Key statistics
info = ticker.info  # PE, EPS, dividends, 50-day MA, and all other info
```

### 2. Alpha Vantage(무료/유료)

**장점**: 전문적인 재무 데이터, GAAP/IFRS 재무제표, 실시간 가격

**가입**: https://www.alphavantage.co/ (무료 API Key)

```python
import requests

API_KEY = "YOUR_FREE_KEY"
BASE_URL = "https://www.alphavantage.co/query"

# Stock quote
def get_quote(symbol):
    url = f"{BASE_URL}?function=GLOBAL_QUOTE&symbol={symbol}&apikey={API_KEY}"
    return requests.get(url).json()

# Financial statements
def get_income_statement(symbol):
    url = f"{BASE_URL}?function=INCOME_STATEMENT&symbol={symbol}&apikey={API_KEY}"
    return requests.get(url).json()

# Key technical indicators
def get_overview(symbol):
    url = f"{BASE_URL}?function=OVERVIEW&symbol={symbol}&apikey={API_KEY}"
    return requests.get(url).json()
```

### 3. SEC EDGAR API(무료, 13F 보유 내역)

**용도**: 13F 기관 보유 내역, 8-K 주요 사항 보고, 10-K/10-Q 연간·분기 보고서

```python
import requests

# Get XBRL company facts (companyfacts; NOTE: this is not 13F holdings -- 13F requires parsing type=13F filings)
def get_13f_filings(cik):
    url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"
    headers = {"User-Agent": "Your Name your@email.com"}
    return requests.get(url, headers=headers).json()

# Get latest 13F
def get_latest_13f(cik):
    url = f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={cik}&type=13F&owner=include&count=1"
    return requests.get(url, headers={"User-Agent": "Your Name your@email.com"}).text

# Search company CIK
def search_company(company_name):
    url = f"https://www.sec.gov/cgi-bin/browse-edgar?action=companysearch&company={company_name}"
    return requests.get(url, headers={"User-Agent": "Your Name your@email.com"}).text
```

### 4. Finnhub(무료/유료)

**장점**: 실시간 기술적 지표, 캔들 차트, 뉴스 심리

**가입**: https://finnhub.io/ (무료 등급 있음)

```python
import requests

API_KEY = "YOUR_KEY"
BASE_URL = "https://finnhub.io/api/v1"

# Candlestick data
def get_candles(symbol, resolution="D", from_time=None, to_time=None):
    url = f"{BASE_URL}/stock/candle?symbol={symbol}&resolution={resolution}&from={from_time}&to={to_time}&token={API_KEY}"
    return requests.get(url).json()

# Technical indicators
def get_technical_indicators(symbol, indicator="sma", params={}):
    url = f"{BASE_URL}/scan/technical-indicator?symbol={symbol}&indicator={indicator}&token={API_KEY}"
    return requests.get(url).json()

# Analyst ratings
def get_recommendations(symbol):
    url = f"{BASE_URL}/stock/recommendation?symbol={symbol}&token={API_KEY}"
    return requests.get(url).json()

# Earnings calendar
def get_earnings_calendar(from_date, to_date):
    url = f"{BASE_URL}/calendar/earnings?from={from_date}&to={to_date}&token={API_KEY}"
    return requests.get(url).json()
```

### 5. Crunchbase(VC/발행 시장)

**용도**: 투자 유치 이력, 밸류에이션, 창업자 정보, 투자자

```python
# Crunchbase API (paid, but has a free tier)
# https://data.crunchbase.com/docs

# Alternative: other public VC data APIs (not integrated in this project)
```

---

## 2. 분석 파이프라인에 연동하기

### 데이터 조회 흐름

```
Analysis Request -> Auto-fetch Data -> Data Processing -> Analysis Output
                       |
    +------------------+------------------+------------------+
    |                  |                  |                  |
  Quote API      Financials API     13F API          Options API
    |                  |                  |                  |
  Real-time      Financial         Institutional    Volatility
  Prices         Data              Holdings
```

### Python 데이터 조회 스크립트 예시

```python
#!/usr/bin/env python3
"""
Investment Analysis Data Retrieval Script
Automatically fetches stock quotes, financial data, technical indicators, analyst ratings
"""

import yfinance as yf
import json
from datetime import datetime, timedelta

class StockDataFetcher:
    def __init__(self, ticker: str):
        self.ticker = ticker
        self.t = yf.Ticker(ticker)

    def get_price(self):
        """Get real-time price"""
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
        """Get technical indicators"""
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
        """Calculate RSI"""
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
        """Get financial data"""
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
        """Get analyst data"""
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
        """Get all data"""
        return {
            "ticker": self.ticker,
            "timestamp": datetime.now().isoformat(),
            "price": self.get_price(),
            "technicals": self.get_technicals(),
            "financials": self.get_financials(),
            "analyst": self.get_analyst_data()
        }

# Usage example
if __name__ == "__main__":
    fetcher = StockDataFetcher("00700.HK")
    data = fetcher.get_all_data()
    print(json.dumps(data, indent=2, ensure_ascii=False, default=str))
```

---

## 3. 13F 기관 보유 내역 조회

```python
import requests
from bs4 import BeautifulSoup

def get_13f_holdings(company_name_or_cik):
    """
    Retrieve 13F institutional holdings data
    """
    # If input is a company name, search for CIK first
    if not company_name_or_cik.isdigit():
        search_url = f"https://www.sec.gov/cgi-bin/browse-edgar?company={company_name_or_cik}&type=13F&count=1"
        headers = {"User-Agent": "Your Name your@email.com"}
        response = requests.get(search_url, headers=headers)
        soup = BeautifulSoup(response.text, 'html.parser')
        # Find CIK...
        cik = soup.find('a', {'id': 'documentsButton'})['href'].split('CIK=')[1].split('&')[0]
    else:
        cik = company_name_or_cik

    # Get latest 13F filing
    filings_url = f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={cik}&type=13F&count=1"
    headers = {"User-Agent": "Your Name your@email.com", "Accept-Encoding": "gzip, deflate"}
    response = requests.get(filings_url, headers=headers)

    return response.text
```

---

## 4. 종합 투자 분석 도구

```python
#!/usr/bin/env python3
"""
Complete Investment Analysis Data Tool
Supports: Quotes, Financials, Technical Indicators, Analyst Ratings, 13F Holdings, Options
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
        Initialize
        market: US, HK, CN, JP, EU
        """
        self.ticker = ticker
        self.market = market
        self.t = yf.Ticker(ticker)

    # ========== Quote Data ==========
    def get_realtime_quote(self):
        """Real-time quote"""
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

    # ========== Financial Data ==========
    def get_financials(self):
        """Complete financial statements"""
        return {
            "income_statement": self._safe_get_data(self.t.financials),
            "balance_sheet": self._safe_get_data(self.t.balance_sheet),
            "cash_flow": self._safe_get_data(self.t.cashflow),
            "quarterly_financials": self._safe_get_data(self.t.quarterly_financials),
        }

    def _safe_get_data(self, df):
        """Safely get DataFrame"""
        if df is None or df.empty:
            return None
        return df.to_dict()

    # ========== Technical Indicators ==========
    def get_technical_analysis(self):
        """Calculate technical indicators"""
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

    # ========== Analyst Ratings ==========
    def get_analyst_consensus(self):
        """Analyst consensus ratings"""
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

    # ========== Options Data ==========
    def get_options_data(self):
        """Option chain data"""
        try:
            dates = self.t.options
            if not dates:
                return None

            # Get the nearest expiration date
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

    # ========== Consolidated Output ==========
    def generate_analysis_data(self):
        """Generate complete analysis data"""
        return {
            "ticker": self.ticker,
            "generated_at": datetime.now().isoformat(),
            "quote": self.get_realtime_quote(),
            "financials": self.get_financials(),
            "technicals": self.get_technical_analysis(),
            "analyst": self.get_analyst_consensus(),
            "options": self.get_options_data(),
        }


# ========== Usage Examples ==========
if __name__ == "__main__":
    # Hong Kong - Tencent
    tool_hk = InvestmentAnalysisTool("00700.HK")
    data_hk = tool_hk.generate_analysis_data()
    print(json.dumps(data_hk, indent=2, ensure_ascii=False, default=str))

    # US - Apple
    tool_us = InvestmentAnalysisTool("AAPL")
    data_us = tool_us.generate_analysis_data()
    print(json.dumps(data_us, indent=2, ensure_ascii=False, default=str))

    # China A-shares - CATL
    tool_cn = InvestmentAnalysisTool("300750.SZ")
    data_cn = tool_cn.generate_analysis_data()
    print(json.dumps(data_cn, indent=2, ensure_ascii=False, default=str))
```

---

## 5. 빠른 설치

```bash
# Install dependencies
pip install yfinance pandas numpy requests beautifulsoup4 lxml

# Run
python investment_analysis_tool.py
```

---

## 6. 데이터 제공자 비교

| 데이터 제공자 | 시세 | 재무 | 기술적 지표 | 옵션 | 13F | 비용 |
|------------|--------|-----------|---------------------|---------|-----|------|
| Yahoo Finance (yfinance) | 예 | 예 | 예 | 예 | 아니요 | 무료 |
| Alpha Vantage | 예 | 예 | 예 | 아니요 | 아니요 | 무료 등급 |
| SEC EDGAR | 아니요 | 예 | 아니요 | 아니요 | 예 | 무료 |
| Finnhub | 예 | 예 | 예 | 예 | 아니요 | 무료 등급 |
| Bloomberg | 예 | 예 | 예 | 예 | 예 | 유료 |
| Wind | 예 | 예 | 예 | 예 | 예 | 유료 |

---

## 7. 현재 상태: 실제 구현과 이 문서 설계의 차이

1-6절은 초기 설계 단계에 작성되었습니다. `src/augur/datasources/`의 구현은 `DataProvider` 추상 기반 클래스와 제공자 체인으로 발전했습니다. `default_providers()`는 yfinance, 다음으로 finnhub(`FINNHUB_API_KEY`가 설정된 경우에만), 다음으로 alphavantage(`ALPHAVANTAGE_API_KEY`가 설정된 경우에만) 순서로 체인을 구성합니다. Stooq는 v15에서 기본 체인에서 제거되었으며(아래 참고), yfinance 다음에 키 없이 쓸 수 있는 대체 제공자는 없습니다. `data.py`의 `_build_context_from_providers`는 **비어 있지 않은 데이터를 반환한 첫 번째 제공자**를 사용합니다. 예외를 던지거나 빈 결과를 반환한 제공자는 건너뛰고 다음 제공자를 시도합니다. 여러 제공자의 결과를 합치지는 않습니다. 모두 실패하면 `data_source="none"`과 `data_error` 메시지를 담은 빈 `MarketContext`를 반환합니다.

- **Stooq는 폐기됨(v15)**: `/q/l/` 시세 엔드포인트는 어떤 심볼에도 HTTP 404를 반환하고, `/q/d/l/` 이력 엔드포인트는 봇 차단용 JS 챌린지를 내려보냅니다(`stooq_provider.py` 참고). v15에서 `default_providers()`에서 제거했으므로 대체 제공자로 쓰이지 않습니다. `StooqProvider`는 여전히 import해서 단독으로 쓸 수 있으며, `augur doctor`는 이를 폐기됨으로 표시합니다.
- **로컬 개발 환경(yfinance TLS)**: macOS CommandLineTools의 python3.9(Apple LibreSSL 2.8.3)로 만든 `.venv`에서는 yfinance의 `curl_cffi`가 `SSLError: invalid library`로 실패합니다. 이는 로컬 도구 체인 문제이며 augur의 버그가 아닙니다. 실제 OpenSSL에 링크된 Python으로 venv를 다시 만들면 해결됩니다.
- **Finnhub / Alpha Vantage 활성화에는 코드 변경이 필요 없습니다**: `FINNHUB_API_KEY`(무료 등급 60 req/min) 및/또는 `ALPHAVANTAGE_API_KEY`(무료 등급 25 req/day, 대체 제공자로 쓰는 것이 적합) 환경 변수를 설정하면 됩니다. 제공자 체인은 프로세스 환경만 읽습니다(`is_configured()`가 `os.environ`을 확인). `src/`에는 `.env` 로더가 없으므로 변수를 `export`하거나 프로세스 관리자에서 주입해야 합니다. 대시보드 설정 페이지는 `datasource_keys`를 저장하지만 현재는 "연결 테스트" 버튼에만 사용하며, 제공자 체인에는 전달되지 않습니다.

**연동되지 않은 후보 제공자**(검증하지 않았으며, 향후 평가를 위해 나열): Twelve Data(무료 등급, WebSocket. augur는 폴링 방식이라 WebSocket의 장점을 쓰지 않음), EODHD(무료 등급이 좁지만 과거 EOD 데이터가 강함), Financial Modeling Prep(무료 등급, 재무/밸류에이션 커버리지가 Finnhub과 비슷함). IEX Cloud는 2024년 8월에 서비스를 종료했으므로, 이를 권하는 예전 자료는 무시하십시오.

## 8. 환경 변수와 캐시(`src/` 기준 확인, 2026-10)

| 변수 | 용도 | 기본값 |
|----------|---------|---------|
| `FINNHUB_API_KEY` | 비어 있지 않으면 Finnhub을 제공자 체인에 추가 | 미설정 = 체인에 없음 |
| `ALPHAVANTAGE_API_KEY` | 비어 있지 않으면 Alpha Vantage를 제공자 체인에 추가 | 미설정 = 체인에 없음 |
| `AUGUR_EDGAR_CONTACT_EMAIL` | SEC EDGAR `User-Agent`에 들어가는 연락처 이메일(`augur-agents (<email>)`) | 미설정: 플레이스홀더 `augur-agents-user@example.com`과 한 번의 경고. 플레이스홀더를 계속 쓰면 SEC의 속도 제한이나 IP 차단을 받을 위험이 있음 |
| `AUGUR_DATA_DIR` | 데이터 루트. EDGAR 캐시와 `earnings_calendar.json`이 그 아래에 있음 | `~/.augur` |
| `AUGUR_EDGAR_GUIDANCE_EXTRACTION` | `1`/`true`/`yes`이면 EDGAR 가이던스 텍스트 추출을 켬 | 꺼짐 |
| `AUGUR_WATCHLIST_FETCH_DELAY` | 예약된 관심 종목 작업에서 티커별 조회 사이의 간격(초) | `3.0` |
| `REDDIT_CLIENT_ID` / `REDDIT_CLIENT_SECRET` | 소셜 심리(`augur sentiment`, `/api/sentiment`)용 Reddit 소스. 없으면 StockTwits만 시도 | 미설정 = Reddit 없음 |
| `AUGUR_SENTIMENT_DEMO` | `1`이면 어떤 소스도 가져오지 못했을 때 DEMO 표시가 붙은 플레이스홀더 심리 점수를 보여 줌(`data_source="mock"`). v15부터 플레이스홀더는 기본적으로 꺼져 있음 | 꺼짐 |

**캐시**:

- 시세 / 펀더멘털: `data.py`의 프로세스 내 메모리 캐시, TTL **180초**, 최대 100개 항목(가득 차면 타임스탬프가 오래된 순으로 80개까지 제거). `clear_cache()`로 비우고, `reset_providers_cache()`로 제공자 체인을 다시 만듭니다.
- EDGAR(디스크, `<data dir>/edgar_cache/`, 기본값 `~/.augur/edgar_cache/`): `company_tickers.json`(티커-CIK 매핑) TTL **7일**(v15: 메모리에서도 최대 7일. 다운로드에 실패했고 쓸 수 있는 오래된 캐시도 없으면 그 결과를 기억하지 않고 60초 후에 다시 시도). 각 CIK의 companyfacts와 `submissions_<cik>.json`은 TTL **24시간**. 다시 가져오기에 실패하면 `get_submissions`는 오래된 캐시 파일로 대체합니다.

**EDGAR 동작**(`src/augur/consensus/edgar_fundamentals.py`): **10 req/s**의 토큰 버킷 속도 제한(SEC가 문서로 밝힌 상한), HTTP 타임아웃 15초, 일시적인 네트워크 오류에는 한 번 재시도하고 HTTP 4xx에는 재시도하지 않습니다. CIK 매핑은 `https://www.sec.gov/files/company_tickers.json`에서, companyfacts와 submissions는 `data.sec.gov`에서 가져옵니다.

## 9. SEC 8-K Item 2.02 실적 발표일 백필

`src/augur/earnings_calendar.py`는 `<data dir>/earnings_calendar.json`을 채웁니다. 이 파일은 `augur earnings`와 관심 종목 실적 대기열이 읽는 캘린더입니다.

- **읽는 데이터**: 각 티커의 EDGAR submissions를 같은 EDGAR 클라이언트로 읽습니다(CIK 조회, User-Agent, 속도 제한, 디스크 캐시를 모두 재사용). 양식이 `8-K` 또는 `8-K/A`이고, `items` 필드에 `2.02`("Results of Operations and Financial Condition")가 포함되어 있으며, 제출일이 오늘 이전(오늘 포함)인 공시가 **과거 실적 발표일**이 됩니다(`confidence: "historical"`, `source: "sec_8k_2.02"`, `accession` 번호 포함).
- **추정 날짜**: 과거 이벤트가 2건 이상이면, 최근 (최대) 4개 제출 간격의 중앙값을 가장 최근 제출일에 더해 다음 날짜를 **최대 하나** 만들고 `confidence: "estimated"`, `source: "estimated_from_8k_cadence"`로 표시합니다. 이는 제출 주기에서 도출한 것이지 회사의 발표가 아니며, 절대 `confirmed`로 표시되지 않습니다.
- **병합**: 같은 티커와 날짜의 기존 항목이 우선하며, 빠진 날짜만 추가하므로 직접 작성한 항목은 결코 덮어쓰지 않습니다. 파일은 원자적으로, 그리고 추가된 항목이 있을 때만 기록됩니다. 캘린더 파일을 파싱할 수 없으면 백필을 중단합니다(덮어쓰기를 거부). 한 티커의 조회 실패는 보고서에 기록되며 다른 티커의 처리를 멈추지 않습니다.
- **명령**: `augur earnings --backfill`(기본값은 관심 종목의 모든 티커, 또는 `-t AAPL -t MSFT`). 티커별로 추가된 개수와 그중 추정된 개수를 출력합니다.

```bash
export AUGUR_EDGAR_CONTACT_EMAIL=you@example.com
augur earnings --backfill -t AAPL -t MSFT
augur earnings --days 30
```

## 10. ETF 데이터, Sina NAV 엔드포인트, 환율(v14, `src/` 기준 확인)

### 식별

`src/augur/datasources/fund_profile.py`: yfinance의 `quoteType`이 `ETF` / `MUTUALFUND`이거나, A주 코드가 `.SS`에서 51/56/58로 또는 `.SZ`에서 15로 시작하면 `MarketContext.asset_type = "etf"`가 설정됩니다. 이 코드 규칙은 `quoteType`을 보고하지 않는 제공자를 위해 `data.py`에서도 실행됩니다.

### `MarketContext.etf` 키(`src/augur/etf.py`에 정의)

| 키 | 의미 | yfinance 출처 |
|---|---|---|
| `aum_usd_bn` | AUM, 십억 달러 단위 | `info.totalAssets`(또는 `netAssets`) × 환율 |
| `expense_ratio` | 연간 총보수, 소수 표기(0.000945 = 0.0945%) | `info.netExpenseRatio`(또는 `annualReportExpenseRatio`). 퍼센트 값은 소수로 변환 |
| `yield` | 분배 수익률, 소수 표기 | `info.yield` |
| `category` | 펀드 분류 | `info.category` 또는 `funds_data.fund_overview` |
| `nav` / `nav_date` / `nav_date_inferred` | 단위 NAV, NAV 기준일, 날짜가 추정인지 여부 | `info.navPrice`(날짜 없음. 최신 봉 직전 거래일로 간주, `nav_date_inferred=True`). A주: 아래 참고 |
| `premium_pct` | 프리미엄/디스카운트, 퍼센트(+0.04 = +0.04%), NAV 기준일의 종가 대비 | — |
| `top10_weight` / `hhi` | 상위 10개 보유 종목 비중, 보유 종목 HHI | `funds_data.top_holdings` |
| `sector_weights` / `asset_classes` | 섹터 비중과 자산군 비중 | `funds_data.sector_weightings` / `asset_classes` |
| `turnover` | 회전율 | `funds_data.fund_operations` |
| `spread_pct` | 호가 스프레드, 중간값 대비 퍼센트 | `info.bid` / `info.ask` |
| `dollar_volume` | 일평균 달러 거래대금 | 평균 거래량 × 가격 × 환율 |
| `portfolio_pe` / `portfolio_pb` | 보유 종목 기준(look-through) P/E와 P/B | `info.trailingPE` / `priceToBook`(펀드의 `ctx.pe` / `ctx.pb`는 0으로 설정) |
| `premium_hist_days` / `premium_hist_start` / `premium_hist_end` | NAV와 종가가 모두 있는 거래일 수와 그 기간(v14.2, A주 전용) | Eastmoney NAV 이력, 아래 참고 |
| `premium_hist_mean_pct` / `premium_hist_max_abs_pct` / `premium_hist_days_above` | 평균 프리미엄(퍼센트), 최대 \|프리미엄\|, \|프리미엄\| > 1%인 거래일 수 | 계산값 |
| `return_ytd_pct` / `return_1y_pct` / `return_3y_ann_pct` / `return_5y_ann_pct` / `returns_as_of` | 과거 총수익률, 퍼센트, 배당 재투자 기준. 3년 / 5년은 연율(v14.2, yfinance 펀드) | Yahoo `fundPerformance.performanceOverview`(quoteSummary 요청 한 번 추가) |
| `source` | 프로필의 출처 | `"yfinance"`, `"yfinance+sina"`, NAV 이력이 있으면 `"yfinance+sina+eastmoney"` |

가져오지 못한 키는 그냥 빠질 뿐이며, 프로필 전체를 실패시키지 않습니다. 건전성 점검 임계값(`augur.etf.assess_etf`): 총보수 > 0.50%이면 높음, > 1.00%이면 매우 높음. AUM < $50M이면 청산 위험. \|프리미엄/디스카운트\| > 1%. 상위 10개 비중 > 50%. 스프레드 > 0.5%. 지속적인 프리미엄/디스카운트(최소 20거래일 중 절반 이상에서 \|프리미엄\| > 1%, v14.2). 데이터가 없는 항목은 점검하지 않음으로 표시됩니다. 펀드는 SEC EDGAR 오버레이를 건너뜁니다(펀드는 10-K가 아니라 N-PORT를 제출).

### A주 ETF NAV: Sina 시세

`src/augur/datasources/cn_fund_nav_provider.py`. yfinance에는 상하이/선전 ETF의 NAV가 없으므로, Augur는 Sina의 공개 시세 엔드포인트를 사용합니다(키는 필요 없지만 `Referer: https://finance.sina.com.cn` 헤더가 필요합니다):

```
GET https://hq.sinajs.cn/list=f_510300,sh510300
```

`f_<code>`는 이름, 단위 NAV, 누적 NAV, 직전 NAV, **NAV 기준일**, 펀드 규모를 반환합니다. yfinance에 해당 봉이 없을 때는 `sh` / `sz` 시세가 NAV 기준일의 종가를 제공합니다. 응답은 GBK로 인코딩되어 있고, 타임아웃은 5초입니다. 이는 공식 API가 아닙니다. 어떤 실패(네트워크, HTTP 상태, 형식 변경)든 아무것도 반환하지 않으며, ETF 프로필에는 NAV가 없을 뿐입니다. A주 ETF는 현재 NAV, 프리미엄/디스카운트와 그 이력(아래)을 제공하며, AUM, 총보수, 보유 종목, 실시간 IOPV는 없습니다.

### A주 ETF NAV 이력: Eastmoney(v14.2)

`src/augur/datasources/cn_fund_nav_history.py`. Eastmoney의 펀드 F10 엔드포인트는 `Referer: https://fundf10.eastmoney.com/` 헤더를 보내면 날짜가 붙은 단위 NAV를 최신순으로 반환합니다:

```
GET https://api.fund.eastmoney.com/f10/lsjz?fundCode=510300&pageIndex=1&pageSize=20
```

서버가 `pageSize`를 20으로 제한하므로, 약 60거래일을 가져오려면 요청이 3번 필요하며(각각 타임아웃 5 s), 디스크에 6시간 캐시됩니다. 오프라인이거나 오류가 나면 오래된 캐시를 쓰고, 그것도 없으면 아무것도 쓰지 않습니다. 각 NAV는 같은 날짜의 **수정되지 않은** 종가와 비교합니다. 배당 수정 종가를 쓰면 분배 직전마다 가짜 디스카운트가 나타나므로, 수정 종가는 마지막 배당 이후에만 사용하며, 마지막 yfinance 분할이나 Eastmoney 좌수 전환 이전의 거래일은 무시합니다(Yahoo의 "수정되지 않은" 종가도 분할은 반영되어 있습니다). 공식 API가 아닙니다.

### 미국 / 홍콩 펀드 총수익률(v14.2)

`augur.datasources.fund_profile.fetch_fund_performance`는 Yahoo의 `fundPerformance.performanceOverview` 블록(YTD, 1년, 3년, 5년 연율, 기준일 포함)만 읽습니다. SPY, QQQ, 2800.HK에서 수정 가격 이력으로 0.05%p 이내로 재현된 블록은 이것 하나뿐이었습니다. `trailingReturns`, `info["ytdReturn"]`, 분류별 블록은 사용하지 않습니다. A주 펀드는 404를 응답하므로 수익률이 없습니다. 이 펀드들에 대해서는 NAV 이력이나 추적 지표를 도출하지 않습니다.

### 환율

`src/augur/datasources/yfinance_provider.py`: 환율은 yfinance `<CCY>USD=X`의 5일 중 마지막 종가입니다. 조회에 성공하면 프로세스 내에 6시간 캐시하고, 실패는 캐시하지 않습니다. 시가총액, EV, AUM은 거래 통화의 환율을, FCF, 매출, EBITDA, 현금, 부채는 재무제표 통화(`financialCurrency`)의 환율을 사용하며, 가격은 거래 통화 그대로 둡니다. 보조 단위 시세(`GBp`, `ZAc`, `ILA`)는 USD로 바꾸기 전에 주 단위로 변환합니다. 어느 한쪽 환율이라도 없으면 **아무것도** 변환하지 않으며(한 컨텍스트에 USD 금액과 현지 통화 금액이 섞이지 않음), `fx_rate_usd`는 0이 되고, `ctx.data_warnings`에 이유가 기록되며, 출력은 금액에 현지 통화를 표시합니다.


## 11. 티커가 새 SEC 법인으로 옮겨 갔을 때(v14.4, 전신 법인)

SEC의 `company_tickers.json`은 티커를 **현재** 그 티커를 보유한 법인에 매핑합니다. 지주회사 재편 후에는 티커가 새 CIK를 가리키지만, 10-K와 XBRL 이력은 더 이상 티커가 없는 원래 CIK 아래에 남습니다. 예: 2026-07부터 XOM은 ExxonMobil Holdings Corp(CIK 2115436, 아직 10-K 없음)에 매핑되며, 10-K 이력은 Exxon Mobil Corp(CIK 34088) 아래에 있습니다.

`EdgarClient.get_entities(ticker)`는 매핑된 법인과 함께 전신 법인을 반환합니다:

- **SEC 데이터에서 찾기**(매핑된 법인의 최근 제출 목록에 10-K가 없을 때만): 접수 번호 접두어가 다른 CIK인 최근 10-K/10-Q로서, 그 CIK 자신의 제출 목록에도 올라 있고(공동 제출이므로 제출 대행사는 제외됨), 그 CIK에 티커가 없으며 자체 10-K가 있는 경우입니다(그 보고서는 모두 매핑된 법인의 첫 10-K보다 오래되어야 하므로, 매년 함께 제출하는 모회사와 자회사는 제외됨). XOM의 2026 Q2 10-Q(0000034088-26-000093)는 두 법인이 공동으로 제출했습니다.
- **명시적 표**: `consensus/edgar_fundamentals.py`의 `_PREDECESSOR_OVERRIDES`는 공동 제출이 최근 목록에서 밀려난 뒤에도 연결을 유지합니다. 모든 항목에는 근거를 적은 주석이 붙어 있으며, 현재 항목은 XOM 하나뿐입니다.

사용처: 펀더멘털(실시간 오버레이와 과거 재현. companyfacts를 병합하며 전신 법인의 레코드에는 `augur_cik`가 붙음), `augur risk-review`(제출자별로 10-K 다운로드), 실적 발표일 백필, Form 4 내부자 거래, MD&A 가이던스, Skill의 연간 재무 근거. 일반 티커(AAPL, MSFT, ...)는 조회를 일으키지 않고, 추가 요청도 없으며, 출력도 바뀌지 않습니다. 전신 법인을 사용하면 출력에 그 사실이 나타납니다: `augur fetch`의 출처 줄("filed by EXXON MOBIL CORP (CIK 34088), predecessor of ..."), `augur backtest`의 "Fundamentals filed by ..." 줄과 `pnl.sec_entity`, `augur risk-review`의 10-K 줄(JSON에서는 `sec_new_entity` / `sec_prev_entity`).

---

*이 문서는 투자 분석 Skill을 위한 보조 데이터 연동 옵션을 제공합니다. 연동은 선택 사항입니다.*
