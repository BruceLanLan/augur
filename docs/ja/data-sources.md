[English](../en/data-sources.md) | [中文](../data-sources.md) | 日本語 | [한국어](../ko/data-sources.md)

> この翻訳は v15.0.1 時点の [docs/en/data-sources.md](../en/data-sources.md) に基づきます。内容が異なる場合は原文が優先されます。

# データソース API 連携ガイド

このドキュメントでは、投資分析 Skill 向けにリアルタイムデータ API を連携する方法を説明します。株価、財務データ、オプションデータ、13F 保有状況などを扱います。

> **注**：第 1-6 節は初期段階の設計例です（`src/augur/` と一致するとは限らない独立したコード）。**実際のデータソースチェーン、環境変数、キャッシュ、EDGAR の挙動は第 7-9 節にあります。**

---

## 1. 推奨 API

### 1. Yahoo Finance API（無料、推奨）

**利点**：無料、データが網羅的、世界の市場をカバー、申請不要

**連携方法**：Python ライブラリ `yfinance` を使用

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

### 2. Alpha Vantage（無料／有料）

**利点**：プロ向けの金融データ、GAAP/IFRS 財務諸表、リアルタイム価格

**登録**：https://www.alphavantage.co/ （無料 API Key）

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

### 3. SEC EDGAR API（無料、13F 保有状況）

**用途**：13F 機関投資家の保有状況、8-K 重要事象、10-K/10-Q 年次・四半期報告書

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

### 4. Finnhub（無料／有料）

**利点**：リアルタイムのテクニカル指標、ローソク足チャート、ニュースのセンチメント

**登録**：https://finnhub.io/ （無料枠あり）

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

### 5. Crunchbase（VC／プライマリー市場）

**用途**：資金調達履歴、バリュエーション、創業者情報、投資家

```python
# Crunchbase API (paid, but has a free tier)
# https://data.crunchbase.com/docs

# Alternative: other public VC data APIs (not integrated in this project)
```

---

## 2. 分析パイプラインへの組み込み

### データ取得の流れ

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

### Python データ取得スクリプトの例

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

## 3. 13F 機関投資家保有状況の取得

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

## 4. 投資分析ツール一式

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

## 5. クイックインストール

```bash
# Install dependencies
pip install yfinance pandas numpy requests beautifulsoup4 lxml

# Run
python investment_analysis_tool.py
```

---

## 6. データソースの比較

| データソース | 株価 | 財務 | テクニカル指標 | オプション | 13F | 費用 |
|------------|--------|-----------|---------------------|---------|-----|------|
| Yahoo Finance (yfinance) | あり | あり | あり | あり | なし | 無料 |
| Alpha Vantage | あり | あり | あり | なし | なし | 無料枠あり |
| SEC EDGAR | なし | あり | なし | なし | あり | 無料 |
| Finnhub | あり | あり | あり | あり | なし | 無料枠あり |
| Bloomberg | あり | あり | あり | あり | あり | 有料 |
| Wind | あり | あり | あり | あり | あり | 有料 |

---

## 7. 現状：実際の実装と本ドキュメントの設計との違い

第 1-6 節は初期設計の段階で書かれたものです。`src/augur/datasources/` の実装は、`DataProvider` 抽象基底クラスとデータソースチェーンという形に発展しました。`default_providers()` は次の順でチェーンを組み立てます：yfinance、次に finnhub（`FINNHUB_API_KEY` が設定されている場合のみ）、次に alphavantage（`ALPHAVANTAGE_API_KEY` が設定されている場合のみ）。Stooq は v15 でデフォルトチェーンから外されました（下記参照）。yfinance の後に API キー不要のフォールバックはありません。`data.py` の `_build_context_from_providers` は **空でないデータを最初に返したデータソース** を使います。例外を投げたデータソースや空を返したデータソースはスキップされ、次のデータソースが試されます。複数データソースの結果はマージされません。すべて失敗した場合は、`data_source="none"` と `data_error` メッセージを持つ空の `MarketContext` が返されます。

- **Stooq は廃止（v15）**：`/q/l/` 株価エンドポイントはどのシンボルに対しても HTTP 404 を返し、`/q/d/l/` 履歴エンドポイントはボット対策の JS チャレンジを返します（`stooq_provider.py` を参照）。v15 で `default_providers()` から外されたため、フォールバックではありません。`StooqProvider` は今でも単独で import して使え、`augur doctor` では廃止済みとして表示されます。
- **ローカル開発環境（yfinance の TLS）**：macOS CommandLineTools の python3.9（Apple LibreSSL 2.8.3）で作った `.venv` では、yfinance の `curl_cffi` が `SSLError: invalid library` で失敗します。これはローカルのツールチェーンの問題で、augur のバグではありません。本物の OpenSSL にリンクされた Python で venv を作り直せば直ります。
- **Finnhub / Alpha Vantage の有効化にコード変更は不要**：環境変数 `FINNHUB_API_KEY`（無料枠 60 req/min）または `ALPHAVANTAGE_API_KEY`（無料枠 25 req/day、フォールバック向き）、あるいはその両方を設定します。データソースチェーンはプロセスの環境変数しか読みません（`is_configured()` は `os.environ` を確認します）。`src/` には `.env` ローダーがないため、変数を `export` するか、プロセスマネージャーから注入してください。ダッシュボードの設定ページは `datasource_keys` を保存しますが、現在は「接続テスト」ボタンにしか使われず、データソースチェーンには渡されません。

**連携していない候補ソース**（未検証、今後の評価用に列挙）：Twelve Data（無料枠あり、WebSocket。augur はポーリングするので WebSocket の利点は活かされない）、EODHD（無料枠が狭い、日次終値の履歴が充実）、Financial Modeling Prep（無料枠あり、財務／バリュエーションのカバー範囲は Finnhub と同程度）。IEX Cloud は 2024 年 8 月にサービスを終了しました。これを勧める古い記事は無視してください。

## 8. 環境変数とキャッシュ（`src/` と照合済み、2026-10）

| 変数 | 用途 | デフォルト |
|----------|---------|---------|
| `FINNHUB_API_KEY` | 空でなければ Finnhub をデータソースチェーンに追加 | 未設定 = チェーンに含まれない |
| `ALPHAVANTAGE_API_KEY` | 空でなければ Alpha Vantage をデータソースチェーンに追加 | 未設定 = チェーンに含まれない |
| `AUGUR_EDGAR_CONTACT_EMAIL` | SEC EDGAR の `User-Agent` に入れる連絡先メールアドレス（`augur-agents (<email>)`） | 未設定：プレースホルダー `augur-agents-user@example.com` と一度だけの警告。プレースホルダーを使い続けると SEC のレート制限や IP ブロックを受けるおそれがある |
| `AUGUR_DATA_DIR` | データのルート。EDGAR キャッシュと `earnings_calendar.json` はこの下に置かれる | `~/.augur` |
| `AUGUR_EDGAR_GUIDANCE_EXTRACTION` | `1`/`true`/`yes` で EDGAR のガイダンス文の抽出を有効化 | オフ |
| `AUGUR_WATCHLIST_FETCH_DELAY` | ウォッチリストの定期ジョブで、ティッカーごとの取得の間に空ける秒数 | `3.0` |
| `REDDIT_CLIENT_ID` / `REDDIT_CLIENT_SECRET` | ソーシャルセンチメント（`augur sentiment`、`/api/sentiment`）の Reddit ソース。未設定なら StockTwits のみを試す | 未設定 = Reddit なし |
| `AUGUR_SENTIMENT_DEMO` | `1` にすると、どのソースも取得できないときに DEMO と表示したプレースホルダーのセンチメントスコア（`data_source="mock"`）を出す。v15 以降、プレースホルダーはデフォルトでオフ | オフ |

**キャッシュ**：

- 株価／ファンダメンタルズ：`data.py` 内のプロセス内メモリキャッシュ。TTL は **180 秒**、最大 100 件（タイムスタンプの古い順に 80 件まで削除）。`clear_cache()` で消去し、`reset_providers_cache()` でデータソースチェーンを作り直します。
- EDGAR（ディスク上、`<data dir>/edgar_cache/`、デフォルトは `~/.augur/edgar_cache/`）：`company_tickers.json`（ティッカーから CIK への対応表）の TTL は **7 日**（v15：メモリ上でも最長 7 日。ダウンロードに失敗し、使える古いキャッシュもない場合は失敗を記憶せず、60 秒後に再試行）。各 CIK の companyfacts と `submissions_<cik>.json` の TTL は **24 時間**。再取得に失敗した場合、`get_submissions` は古いキャッシュファイルにフォールバックします。

**EDGAR の挙動**（`src/augur/consensus/edgar_fundamentals.py`）：トークンバケットによるレート制限 **10 req/s**（SEC が公表している上限）。HTTP タイムアウトは 15 秒。一時的なネットワークエラーでは一度だけ再試行し、HTTP 4xx では再試行しません。CIK 対応表は `https://www.sec.gov/files/company_tickers.json` から、companyfacts と submissions は `data.sec.gov` から取得します。

## 9. SEC 8-K Item 2.02 による決算日のバックフィル

`src/augur/earnings_calendar.py` は `<data dir>/earnings_calendar.json` を埋めます。これは `augur earnings` とウォッチリストの決算キューが読むカレンダーです。

- **読むもの**：各ティッカーの EDGAR submissions を、同じ EDGAR クライアント経由で読みます（CIK の検索、User-Agent、レート制限、ディスクキャッシュはすべて共通）。様式が `8-K` または `8-K/A` で、`items` フィールドに `2.02`（"Results of Operations and Financial Condition"）を含み、提出日が今日以前の書類が **過去の決算日** になります（`confidence: "historical"`、`source: "sec_8k_2.02"`、`accession` 番号付き）。
- **推定日**：過去のイベントが 2 件以上あれば、直近（最大）4 回の提出間隔の中央値を最新の提出日に足して、次回の日付を **最大一つ** 作り、`confidence: "estimated"`、`source: "estimated_from_8k_cadence"` を付けます。これは提出の周期から導いたもので、会社の発表ではなく、`confirmed` と付けられることはありません。
- **マージ**：同じティッカー・同じ日付の既存エントリが優先され、欠けている日付だけが追加されるので、手書きのエントリが上書きされることはありません。ファイルはアトミックに書き込まれ、何か追加されたときだけ書き込まれます。カレンダーファイルが解析できない場合はバックフィルを中止します（上書きを拒否します）。あるティッカーの取得失敗はレポートに記録され、他のティッカーは止まりません。
- **コマンド**：`augur earnings --backfill`（デフォルトはウォッチリストの全ティッカー、または `-t AAPL -t MSFT`）。ティッカーごとの追加件数と、そのうち推定日の件数を出力します。

```bash
export AUGUR_EDGAR_CONTACT_EMAIL=you@example.com
augur earnings --backfill -t AAPL -t MSFT
augur earnings --days 30
```

## 10. ETF データ、Sina の NAV エンドポイントと為替（v14、`src/` と照合済み）

### 判定

`src/augur/datasources/fund_profile.py`：yfinance の `quoteType` が `ETF` / `MUTUALFUND` であるか、`.SS` で 51/56/58 から始まる、または `.SZ` で 15 から始まる中国 A 株コードであれば、`MarketContext.asset_type = "etf"` を設定します。コードによる判定は、`quoteType` を返さないデータソース向けに `data.py` でも行われます。

### `MarketContext.etf` のキー（`src/augur/etf.py` で定義）

| キー | 意味 | yfinance での取得元 |
|---|---|---|
| `aum_usd_bn` | AUM（米ドル、十億単位） | `info.totalAssets`（または `netAssets`）× 為替レート |
| `expense_ratio` | 年間経費率（小数、0.000945 = 0.0945%） | `info.netExpenseRatio`（または `annualReportExpenseRatio`）。パーセント値は小数に変換 |
| `yield` | 分配利回り（小数） | `info.yield` |
| `category` | ファンドのカテゴリー | `info.category` または `funds_data.fund_overview` |
| `nav` / `nav_date` / `nav_date_inferred` | 単位 NAV（純資産価値）、NAV の日付、日付が推定かどうか | `info.navPrice`（日付なし。最新の足の前の取引日とみなし、`nav_date_inferred=True`）。中国 A 株は下記参照 |
| `premium_pct` | プレミアム／ディスカウント（パーセント、+0.04 = +0.04%）。NAV の日付の終値と比較 | — |
| `top10_weight` / `hhi` | 上位 10 銘柄の比率、保有銘柄の HHI | `funds_data.top_holdings` |
| `sector_weights` / `asset_classes` | セクター別・資産クラス別の比率 | `funds_data.sector_weightings` / `asset_classes` |
| `turnover` | 売買回転 | `funds_data.fund_operations` |
| `spread_pct` | 売買スプレッド（仲値に対するパーセント） | `info.bid` / `info.ask` |
| `dollar_volume` | 日次平均売買代金（米ドル） | 平均出来高 × 価格 × 為替レート |
| `portfolio_pe` / `portfolio_pb` | 組入銘柄ベースの P/E と P/B | `info.trailingPE` / `priceToBook`（ファンドの `ctx.pe` / `ctx.pb` は 0 に設定） |
| `premium_hist_days` / `premium_hist_start` / `premium_hist_end` | NAV と終値が両方ある取引日の数とその期間（v14.2、中国 A 株のみ） | Eastmoney の NAV 履歴、下記参照 |
| `premium_hist_mean_pct` / `premium_hist_max_abs_pct` / `premium_hist_days_above` | 平均プレミアム（パーセント）、\|プレミアム\| の最大値、\|プレミアム\| > 1% の取引日数 | 計算値 |
| `return_ytd_pct` / `return_1y_pct` / `return_3y_ann_pct` / `return_5y_ann_pct` / `returns_as_of` | 過去のトータルリターン（パーセント、分配金再投資）。3y / 5y は年率（v14.2、yfinance のファンド） | Yahoo の `fundPerformance.performanceOverview`（quoteSummary リクエストが一度増える） |
| `source` | プロファイルの取得元 | `"yfinance"`、`"yfinance+sina"`、NAV 履歴ありなら `"yfinance+sina+eastmoney"` |

取得できないキーは単に欠けるだけで、プロファイル全体が失敗することはありません。ヘルスチェックの閾値（`augur.etf.assess_etf`）：経費率 > 0.50% で高い、> 1.00% で非常に高い。AUM < $50M で償還リスク。\|プレミアム／ディスカウント\| > 1%。上位 10 銘柄の比率 > 50%。スプレッド > 0.5%。持続的なプレミアム／ディスカウント（20 取引日以上のうち半数以上で \|プレミアム\| > 1%、v14.2）。データのない項目は未確認として表示されます。ファンドは SEC EDGAR の上乗せ処理を行いません（ファンドが提出するのは 10-K ではなく N-PORT のため）。

### 中国 A 株 ETF の NAV：Sina の株価

`src/augur/datasources/cn_fund_nav_provider.py`。yfinance には上海・深圳の ETF の NAV がないため、Augur は Sina の公開株価エンドポイントを使います（キーは不要ですが、`Referer: https://finance.sina.com.cn` ヘッダーが必要です）：

```
GET https://hq.sinajs.cn/list=f_510300,sh510300
```

`f_<code>` は名称、単位 NAV、累積 NAV、前回 NAV、**NAV の日付**、ファンド規模を返します。`sh` / `sz` の株価は、yfinance にその足がない場合に NAV の日付の終値を補います。レスポンスは GBK エンコードで、タイムアウトは 5 秒です。これは公式 API ではありません。失敗した場合（ネットワーク、HTTP ステータス、形式の変更）は何も返さず、ETF プロファイルに NAV がないだけです。中国 A 株 ETF には現在、NAV、プレミアム／ディスカウントとその履歴（下記）がありますが、AUM、経費率、保有銘柄、リアルタイムの IOPV はありません。

### 中国 A 株 ETF の NAV 履歴：Eastmoney（v14.2）

`src/augur/datasources/cn_fund_nav_history.py`。Eastmoney のファンド F10 エンドポイントは、`Referer: https://fundf10.eastmoney.com/` ヘッダーを送ると、日付付きの単位 NAV を新しい順に返します：

```
GET https://api.fund.eastmoney.com/f10/lsjz?fundCode=510300&pageIndex=1&pageSize=20
```

サーバーは `pageSize` を 20 までに制限するため、約 60 取引日分に 3 回のリクエスト（各 5 s のタイムアウト）がかかり、ディスクに 6 時間キャッシュされます。オフライン時やエラー時は古いキャッシュを使い、それもなければ何も返しません。各 NAV は同じ日付の **未調整** の終値と比較します。配当調整済みの終値では分配のたびに直前に見かけ上のディスカウントが出るため、最後の分配以降でのみ使い、yfinance の最後の株式分割または Eastmoney の口数変更より前の取引日は無視します（Yahoo の「未調整」終値も株式分割は調整済みです）。公式 API ではありません。

### 米国／香港ファンドのトータルリターン（v14.2）

`augur.datasources.fund_profile.fetch_fund_performance` は Yahoo の `fundPerformance.performanceOverview` ブロック（YTD、1 年、3 年・5 年の年率、基準日付き）だけを読みます。SPY、QQQ、2800.HK で、調整済み価格履歴から 0.05 パーセントポイント以内で再現できたのはこのブロックだけでした。`trailingReturns`、`info["ytdReturn"]`、カテゴリー別ブロックは使いません。中国 A 株ファンドは 404 を返し、リターンは得られません。これらのファンドについて NAV 履歴や追跡指標は導出しません。

### 為替

`src/augur/datasources/yfinance_provider.py`：レートは yfinance の `<CCY>USD=X` の 5 日間における最後の終値です。取得に成功したレートはプロセス内に 6 時間キャッシュされ、失敗はキャッシュされません。時価総額、EV、AUM には取引通貨のレートを、FCF、売上高、EBITDA、現金、負債には財務諸表の通貨（`financialCurrency`）のレートを使い、価格は取引通貨のままです。補助単位の株価（`GBp`、`ZAc`、`ILA`）は米ドルに換算する前に主単位に変換します。いずれかのレートが欠けている場合は **何も** 換算せず（一つのコンテキストで米ドルと現地通貨の金額が混ざることはありません）、`fx_rate_usd` は 0 になり、`ctx.data_warnings` に理由が書かれ、出力では金額に現地通貨が表示されます。


## 11. ティッカーが新しい SEC 法人に移ったとき（v14.4、前身法人）

SEC の `company_tickers.json` は、ティッカーを **現在** それを保有する法人に対応付けます。持株会社への組織再編の後、ティッカーは新しい CIK を指しますが、10-K と XBRL の履歴は元の CIK の下に残り、その CIK にはもうティッカーがありません。例：2026-07 以降、XOM は ExxonMobil Holdings Corp（CIK 2115436、10-K はまだない）に対応付けられています。10-K の履歴は Exxon Mobil Corp（CIK 34088）の下にあります。

`EdgarClient.get_entities(ticker)` は、対応付けられた法人と、あればその前身法人を返します：

- **SEC のデータから**（対応付けられた法人の最近の提出書類に 10-K がない場合のみ）：最近の 10-K/10-Q で、accession の接頭辞が別の CIK であり、その CIK 自身の提出書類にも載っている（共同提出であり、提出代行業者を除外できる）ものを探します。その CIK はティッカーを持たず、自前の 10-K を持っている必要があります（いずれも対応付けられた法人の最初の 10-K より古いこと。これで毎年一緒に提出する親会社・子会社を除外します）。XOM の 2026 Q2 10-Q（0000034088-26-000093）は両者の共同提出でした。
- **明示的な表**：`consensus/edgar_fundamentals.py` の `_PREDECESSOR_OVERRIDES` は、共同提出が最近のリストから外れた後も対応付けを保ちます。各エントリにはその根拠を記したコメントが付いています。現在は XOM だけです。

使われる場所：ファンダメンタルズ（リアルタイムの上乗せと過去の再生。companyfacts はマージされ、前身法人のレコードには `augur_cik` が付く）、`augur risk-review`（提出者ごとに 10-K をダウンロード）、決算日のバックフィル、Form 4 のインサイダー取引、MD&A のガイダンス、skills の年次財務のエビデンス。通常のティッカー（AAPL、MSFT など）では検索は行われず、追加のリクエストもなく、出力も変わりません。前身法人を使った場合は出力にそう表示されます：`augur fetch` のソース行（"filed by EXXON MOBIL CORP (CIK 34088), predecessor of ..."）、`augur backtest` の "Fundamentals filed by ..." 行と `pnl.sec_entity`、`augur risk-review` の 10-K の行（JSON では `sec_new_entity` / `sec_prev_entity`）。

---

*このドキュメントは投資分析 Skill 向けの補助的なデータ連携手段を示すものです。連携は任意です。*
