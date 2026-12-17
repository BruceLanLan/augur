English | [中文](../data-sources.md)

# Data Source API Integration Guide

This document describes how to integrate real-time data APIs for investment analysis Skills, covering stock quotes, financial data, options data, 13F holdings, and more.

> **Note**: Sections 1-6 are early-stage design examples (standalone code that does not necessarily match `src/augur/`). **The actual provider chain, environment variables, caches and EDGAR behavior are in Sections 7-9.**

---

## 1. Recommended API Options

### 1. Yahoo Finance API (Free, Recommended)

**Advantages**: Free, comprehensive data, global market coverage, no application required

**Integration**: Use the `yfinance` Python library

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

### 2. Alpha Vantage (Free/Paid)

**Advantages**: Professional financial data, GAAP/IFRS statements, real-time prices

**Sign up**: https://www.alphavantage.co/ (Free API Key)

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

### 3. SEC EDGAR API (Free, 13F Holdings)

**Use case**: 13F institutional holdings, 8-K material events, 10-K/10-Q annual and quarterly reports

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

### 4. Finnhub (Free/Paid)

**Advantages**: Real-time technical indicators, candlestick charts, news sentiment

**Sign up**: https://finnhub.io/ (Free tier available)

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

### 5. Crunchbase (VC/Primary Market)

**Use case**: Funding history, valuations, founder information, investors

```python
# Crunchbase API (paid, but has a free tier)
# https://data.crunchbase.com/docs

# Alternative: other public VC data APIs (not integrated in this project)
```

---

## 2. Integration into the Analysis Pipeline

### Data Retrieval Workflow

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

### Python Data Retrieval Script Example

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

## 3. 13F Institutional Holdings Retrieval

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

## 4. Complete Investment Analysis Tool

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

## 5. Quick Installation

```bash
# Install dependencies
pip install yfinance pandas numpy requests beautifulsoup4 lxml

# Run
python investment_analysis_tool.py
```

---

## 6. Data Source Comparison

| Data Source | Quotes | Financials | Technical Indicators | Options | 13F | Cost |
|------------|--------|-----------|---------------------|---------|-----|------|
| Yahoo Finance (yfinance) | Yes | Yes | Yes | Yes | No | Free |
| Alpha Vantage | Yes | Yes | Yes | No | No | Free tier |
| SEC EDGAR | No | Yes | No | No | Yes | Free |
| Finnhub | Yes | Yes | Yes | Yes | No | Free tier |
| Bloomberg | Yes | Yes | Yes | Yes | Yes | Paid |
| Wind | Yes | Yes | Yes | Yes | Yes | Paid |

---

## 7. Current State: Actual Implementation vs This Document's Design

Sections 1-6 were written during early design. The implementation in `src/augur/datasources/` evolved into a `DataProvider` abstract base class plus a provider chain. `default_providers()` builds the chain in this order: yfinance, then finnhub (only if `FINNHUB_API_KEY` is set), then alphavantage (only if `ALPHAVANTAGE_API_KEY` is set). Stooq was removed from the default chain in v15 (see below); there is no keyless fallback after yfinance. `_build_context_from_providers` in `data.py` uses the **first provider that returns non-empty data**; a provider that raises or returns empty is skipped and the next one is tried. Results are not merged across providers. If all fail, an empty `MarketContext` with `data_source="none"` and a `data_error` message is returned.

- **Stooq is retired (v15)**: the `/q/l/` quote endpoint returns HTTP 404 for any symbol and the `/q/d/l/` history endpoint serves an anti-bot JS challenge (see `stooq_provider.py`). v15 removed it from `default_providers()`, so it is not a fallback; `StooqProvider` can still be imported and used on its own, and `augur doctor` lists it as retired.
- **Local dev environment (yfinance TLS)**: a `.venv` built on the macOS CommandLineTools python3.9 (Apple LibreSSL 2.8.3) makes yfinance's `curl_cffi` fail with `SSLError: invalid library`. This is a local toolchain issue, not an augur bug; rebuilding the venv on a Python linked against real OpenSSL fixes it.
- **Enabling Finnhub / Alpha Vantage needs no code change**: set the `FINNHUB_API_KEY` (free tier 60 req/min) and/or `ALPHAVANTAGE_API_KEY` (free tier 25 req/day, best as a fallback) environment variable. The provider chain reads only the process environment (`is_configured()` checks `os.environ`); there is no `.env` loader in `src/`, so `export` the variable or inject it from your process manager. The Dashboard Settings page stores `datasource_keys` but currently uses them only for the "test connection" button; they do not feed the provider chain.

**Candidate sources not integrated** (unverified, listed for future evaluation): Twelve Data (free tier, WebSocket; augur polls so the WebSocket advantage is unused), EODHD (narrow free tier, strong historical EOD), Financial Modeling Prep (free tier, financials/valuation coverage similar to Finnhub). IEX Cloud shut down in August 2024; ignore older recommendations for it.

## 8. Environment Variables and Caches (checked against `src/`, 2026-10)

| Variable | Purpose | Default |
|----------|---------|---------|
| `FINNHUB_API_KEY` | Non-empty adds Finnhub to the provider chain | unset = not in chain |
| `ALPHAVANTAGE_API_KEY` | Non-empty adds Alpha Vantage to the provider chain | unset = not in chain |
| `AUGUR_EDGAR_CONTACT_EMAIL` | Contact email in the SEC EDGAR `User-Agent` (`augur-agents (<email>)`) | unset: placeholder `augur-agents-user@example.com` plus a one-time warning; sustained placeholder use risks SEC rate limiting or an IP block |
| `AUGUR_DATA_DIR` | Data root; the EDGAR cache and `earnings_calendar.json` live under it | `~/.augur` |
| `AUGUR_EDGAR_GUIDANCE_EXTRACTION` | `1`/`true`/`yes` enables EDGAR guidance-text extraction | off |
| `AUGUR_WATCHLIST_FETCH_DELAY` | Seconds between per-ticker fetches in the scheduled watchlist job | `3.0` |
| `REDDIT_CLIENT_ID` / `REDDIT_CLIENT_SECRET` | Reddit source for social sentiment (`augur sentiment`, `/api/sentiment`); without them only StockTwits is tried | unset = no Reddit |
| `AUGUR_SENTIMENT_DEMO` | `1` shows placeholder sentiment scores labelled DEMO (`data_source="mock"`) when no source can be fetched; since v15 placeholders are off by default | off |

**Caches**:

- Quotes / fundamentals: in-process memory cache in `data.py`, TTL **180 seconds**, max 100 entries (evicts oldest by timestamp down to 80). `clear_cache()` clears it; `reset_providers_cache()` rebuilds the provider chain.
- EDGAR (on disk, `<data dir>/edgar_cache/`, default `~/.augur/edgar_cache/`): `company_tickers.json` (ticker-to-CIK map) TTL **7 days** (v15: also at most 7 days in memory; a failed download with no usable stale cache is not remembered and is retried after 60 seconds); each CIK's companyfacts and `submissions_<cik>.json` TTL **24 hours**. If a refetch fails, `get_submissions` falls back to the stale cache file.

**EDGAR behavior** (`src/augur/consensus/edgar_fundamentals.py`): token-bucket rate limit of **10 req/s** (SEC's documented cap); 15-second HTTP timeout; one retry on transient network errors, no retry on HTTP 4xx. The CIK map comes from `https://www.sec.gov/files/company_tickers.json`; companyfacts and submissions come from `data.sec.gov`.

## 9. SEC 8-K Item 2.02 Earnings-Date Backfill

`src/augur/earnings_calendar.py` fills `<data dir>/earnings_calendar.json`, the calendar read by `augur earnings` and the watchlist earnings queue.

- **What it reads**: each ticker's EDGAR submissions, via the same EDGAR client (CIK lookup, User-Agent, rate limit and disk cache are all reused). Filings with form `8-K` or `8-K/A`, an `items` field containing `2.02` ("Results of Operations and Financial Condition") and a filing date on or before today become **historical earnings dates** (`confidence: "historical"`, `source: "sec_8k_2.02"`, with the `accession` number).
- **Estimated dates**: with at least 2 historical events, the median of the last (up to) 4 gaps between filings is added to the latest filing date to produce **at most one** next date, tagged `confidence: "estimated"`, `source: "estimated_from_8k_cadence"`. It is derived from filing cadence, not a company announcement, and is never marked `confirmed`.
- **Merging**: an existing entry for the same ticker and date wins; only missing dates are added, so hand-written entries are never overwritten. The file is written atomically and only when something was added. An unparsable calendar file aborts the backfill (it refuses to overwrite). A fetch failure for one ticker is recorded in the report and does not stop the others.
- **Command**: `augur earnings --backfill` (all watchlist tickers by default, or `-t AAPL -t MSFT`). It prints the number added per ticker and how many were estimated.

```bash
export AUGUR_EDGAR_CONTACT_EMAIL=you@example.com
augur earnings --backfill -t AAPL -t MSFT
augur earnings --days 30
```

## 10. ETF Data, the Sina NAV Endpoint and FX (v14, checked against `src/`)

### Recognition

`src/augur/datasources/fund_profile.py`: a yfinance `quoteType` of `ETF` / `MUTUALFUND`, or an A-share code starting with 51/56/58 on `.SS` or 15 on `.SZ`, sets `MarketContext.asset_type = "etf"`. The code rule also runs in `data.py` for providers that do not report `quoteType`.

### `MarketContext.etf` keys (defined in `src/augur/etf.py`)

| Key | Meaning | yfinance source |
|---|---|---|
| `aum_usd_bn` | AUM, USD billions | `info.totalAssets` (or `netAssets`) × FX |
| `expense_ratio` | Annual expense ratio as a fraction (0.000945 = 0.0945%) | `info.netExpenseRatio` (or `annualReportExpenseRatio`); percent values are converted to fractions |
| `yield` | Distribution yield, fraction | `info.yield` |
| `category` | Fund category | `info.category` or `funds_data.fund_overview` |
| `nav` / `nav_date` / `nav_date_inferred` | Unit NAV, NAV date, whether the date is inferred | `info.navPrice` (undated; taken as the session before the latest bar, `nav_date_inferred=True`); A-shares: see below |
| `premium_pct` | Premium/discount in percent (+0.04 = +0.04%), against the close on the NAV date | — |
| `top10_weight` / `hhi` | Top-10 holdings weight, holdings HHI | `funds_data.top_holdings` |
| `sector_weights` / `asset_classes` | Sector and asset-class weights | `funds_data.sector_weightings` / `asset_classes` |
| `turnover` | Turnover | `funds_data.fund_operations` |
| `spread_pct` | Bid/ask spread as a percent of mid | `info.bid` / `info.ask` |
| `dollar_volume` | Average daily dollar volume | average volume × price × FX |
| `portfolio_pe` / `portfolio_pb` | Look-through P/E and P/B | `info.trailingPE` / `priceToBook` (the fund's `ctx.pe` / `ctx.pb` are set to 0) |
| `premium_hist_days` / `premium_hist_start` / `premium_hist_end` | Sessions with both a NAV and a close, and their date span (v14.2, A-shares only) | Eastmoney NAV history, see below |
| `premium_hist_mean_pct` / `premium_hist_max_abs_pct` / `premium_hist_days_above` | Mean premium (percent), largest \|premium\|, sessions with \|premium\| > 1% | computed |
| `return_ytd_pct` / `return_1y_pct` / `return_3y_ann_pct` / `return_5y_ann_pct` / `returns_as_of` | Trailing total returns, percent, dividends reinvested; 3y / 5y annualised (v14.2, yfinance funds) | Yahoo `fundPerformance.performanceOverview` (one extra quoteSummary request) |
| `source` | Where the profile came from | `"yfinance"`, `"yfinance+sina"`, or `"yfinance+sina+eastmoney"` with NAV history |

A key that cannot be fetched is simply missing; it never fails the whole profile. Health-checklist thresholds (`augur.etf.assess_etf`): expense ratio > 0.50% high, > 1.00% very high; AUM < $50M closure risk; |premium/discount| > 1%; top-10 weight > 50%; spread > 0.5%; persistent premium/discount (\|premium\| > 1% on at least half of at least 20 sessions, v14.2). Items without data are listed as not checked. Funds skip the SEC EDGAR overlay (funds file N-PORT, not 10-K).

### A-share ETF NAV: Sina quotes

`src/augur/datasources/cn_fund_nav_provider.py`. yfinance has no NAV for Shanghai/Shenzhen ETFs, so Augur uses Sina's public quote endpoint (no key, but a `Referer: https://finance.sina.com.cn` header is required):

```
GET https://hq.sinajs.cn/list=f_510300,sh510300
```

`f_<code>` returns the name, unit NAV, accumulated NAV, previous NAV, **NAV date** and fund size; the `sh` / `sz` quote supplies the close on the NAV date when yfinance lacks that bar. The response is GBK-encoded; the timeout is 5 seconds. This is not an official API: any failure (network, HTTP status, format change) returns nothing and the ETF profile simply has no NAV. A-share ETFs currently have NAV, premium/discount and its history (below), with no AUM, expense ratio, holdings or live IOPV.

### A-share ETF NAV history: Eastmoney (v14.2)

`src/augur/datasources/cn_fund_nav_history.py`. Eastmoney's fund F10 endpoint returns dated unit NAVs, newest first, when a `Referer: https://fundf10.eastmoney.com/` header is sent:

```
GET https://api.fund.eastmoney.com/f10/lsjz?fundCode=510300&pageIndex=1&pageSize=20
```

The server caps `pageSize` at 20, so about 60 sessions take 3 requests (5 s timeout each), cached on disk for 6 hours; when offline or on error the stale cache is used, then nothing. Each NAV is compared with the **unadjusted** close on the same date. Dividend-adjusted closes would show a fake discount before each distribution, so they are only used after the last dividend, and sessions before the last yfinance split or Eastmoney share conversion are ignored (Yahoo's "unadjusted" closes are still split-adjusted). Not an official API.

### US / HK fund total returns (v14.2)

`augur.datasources.fund_profile.fetch_fund_performance` reads only Yahoo's `fundPerformance.performanceOverview` block (YTD, 1-year, 3-year and 5-year annualised, with the as-of date), the one block that reproduced from adjusted price history within 0.05 percentage points for SPY, QQQ and 2800.HK. `trailingReturns`, `info["ytdReturn"]` and the category blocks are not used. A-share funds answer 404 and get no returns. No NAV history or tracking figure is derived for these funds.

### FX

`src/augur/datasources/yfinance_provider.py`: the rate is the last close of yfinance `<CCY>USD=X` over 5 days; successful lookups are cached in-process for 6 hours, failures are not cached. Market cap, EV and AUM use the trading-currency rate; FCF, revenue, EBITDA, cash and debt use the financial-statement currency (`financialCurrency`) rate; price stays in the trading currency. Minor-unit quotes (`GBp`, `ZAc`, `ILA`) are converted to the major unit before USD. If either rate is missing **nothing** is converted (a context never mixes USD and local amounts), `fx_rate_usd` is 0, `ctx.data_warnings` says why, and the output labels amounts with the local currency.


## 11. When a Ticker Moves to a New SEC Entity (v14.4, predecessor entities)

SEC's `company_tickers.json` maps a ticker to the entity that holds it **today**. After a holding-company reorganisation the ticker points at a new CIK, while the 10-K and XBRL history stay under the original CIK, which no longer has a ticker. Example: since 2026-07 XOM maps to ExxonMobil Holdings Corp (CIK 2115436, no 10-K yet); the 10-K history is under Exxon Mobil Corp (CIK 34088).

`EdgarClient.get_entities(ticker)` returns the mapped entity plus any predecessors:

- **From SEC data**, only when the mapped entity has no 10-K in its recent filings: a recent 10-K/10-Q whose accession prefix is another CIK, listed in that CIK's own filings too (a joint filing, which rules out filing agents), where that CIK has no ticker and has its own 10-Ks (all older than the mapped entity's first 10-K, which rules out parents and subsidiaries that file together every year). XOM's 2026 Q2 10-Q (0000034088-26-000093) was filed jointly by both.
- **An explicit table**, `_PREDECESSOR_OVERRIDES` in `consensus/edgar_fundamentals.py`, keeps the link once the joint filing has rolled out of the recent list. Every entry carries a comment with its evidence; XOM is the only one.

Used by: fundamentals (live overlay and historical replay; companyfacts are merged and predecessor records carry `augur_cik`), `augur risk-review` (10-Ks downloaded per filer), earnings-date backfill, Form 4 insider trades, MD&A guidance and the annual-financials evidence in skills. Ordinary tickers (AAPL, MSFT, ...) trigger no lookup, make no extra requests and give unchanged output. When a predecessor is used the output says so: the `augur fetch` source line ("filed by EXXON MOBIL CORP (CIK 34088), predecessor of ..."), the `augur backtest` "Fundamentals filed by ..." line and `pnl.sec_entity`, and the `augur risk-review` 10-K lines (`sec_new_entity` / `sec_prev_entity` in JSON).

**Free cash flow basis (v15.0.1)**: yfinance's `freeCashflow` is Yahoo's own *levered* free cash flow estimate (TTM), not operating cash flow minus capex, and it is far off for capex-heavy companies (MSFT $3.0B vs $67.0B in its FY2026 10-K; AAPL $105.7B vs $136.1B). For US filers the live FCF now comes from the latest 10-K (operating cash flow minus capex), the same basis as `filing-delta` and historical replay; Yahoo's figure is used only when there is no 10-K data (non-US listings and similar), and the dossier's disagreement map labels which one it shows ("latest 10-K, operating cash flow - capex" or "Yahoo levered FCF, TTM").

---

*This document provides supplemental data integration options for investment analysis Skills. Integration is optional.*
