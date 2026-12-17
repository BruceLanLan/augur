<div align="center">

# 🦉 Augur

**Rule-based scoring from 18 investment masters, one honest consensus, and a time machine that replays any past day.**<br>Runs on your machine, no LLM in the scoring, and every run leaves a record you can check later.

[![v15.1.0](https://img.shields.io/badge/v15.1.0-Time_machine-ff6b35?style=for-the-badge)](CHANGELOG.md)
[![Tests](https://img.shields.io/github/actions/workflow/status/BruceLanLan/augur/tests.yml?branch=main&label=tests&style=for-the-badge)](https://github.com/BruceLanLan/augur/actions/workflows/tests.yml)
[![18 Masters](https://img.shields.io/badge/18-Masters-gold?style=for-the-badge)](#-18-investment-masters)
[![MCP](https://img.shields.io/badge/MCP-1.x_%2F_2.x-orange?style=for-the-badge)](#-claude--agent-integration)
[![Local-First](https://img.shields.io/badge/Local--First_🔒-blue?style=for-the-badge)](#-data--privacy)
[![MIT](https://img.shields.io/badge/License-MIT-yellow?style=for-the-badge)](LICENSE)

[简体中文](README.md) · **English** · [日本語](README_JA.md) · [한국어](README_KO.md)

<img src="docs/images/hero.png" alt="Augur v15: the Time Machine page and an excerpt of augur timemachine output (AAPL 2024-12-02, real data)" width="100%">

</div>

> [!NOTE]
> **For learning and research only, not investment advice.** The masters are rule-based simulations of public investment philosophies, not the people themselves. One replayed day says nothing about whether the rules work; in our own backtests, following the consensus with the default rule trailed buy-and-hold on 4 of 6 tickers, and the pre-registered v14.4 test found no master reading that beat buy-and-hold ([backtests](#-backtests-the-honest-numbers)).

**Contents**: [What it does](#-what-it-does) · [Quickstart](#-quickstart) · [Time machine](#-time-machine) · [Analysis and ETFs](#-analysis-etfs-and-crypto) · [Backtests](#-backtests-the-honest-numbers) · [Earnings research](#-earnings-research-walkthrough) · [18 masters](#-18-investment-masters) · [Dashboard](#-dashboard) · [Agents](#-claude--agent-integration) · [Reference](#-reference) · [Data & privacy](#-data--privacy) · [Docs](#-docs) · [Changelog](#-changelog)

---

## ✨ What it does

<table>
<tr>
<td width="50%" valign="top"><a href="#-time-machine"><img src="docs/images/screenshots/v15/thumb-timemachine.png" alt="Time Machine page: AAPL 2024-12-02" width="100%"></a><br><b>Time machine</b><br>Today's 18 rules read only what was known on a past day, next to what actually happened over the following 1–12 months.</td>
<td width="50%" valign="top"><a href="#-analysis-etfs-and-crypto"><img src="docs/images/screenshots/v15/thumb-masters.png" alt="Excerpt of the CLI master table (real output)" width="100%"></a><br><b>18 masters, one consensus</b><br>Buffett to Soros, each a written rule set; the signal follows the weighted consensus score, with a position size.</td>
</tr>
<tr>
<td width="50%" valign="top"><a href="#-backtests-the-honest-numbers"><img src="docs/images/screenshots/v15/thumb-backtest.png" alt="Backtest page: SPY follow-the-consensus vs buy-and-hold equity" width="100%"></a><br><b>Honest backtests</b><br>Replays use only SEC data filed by then, and every result sits next to buy-and-hold, losses included.</td>
<td width="50%" valign="top"><a href="#-analysis-etfs-and-crypto"><img src="docs/images/screenshots/v15/thumb-crypto.png" alt="Excerpt of augur consensus BTC-USD output (real output)" width="100%"></a><br><b>Stocks, ETFs, indices, crypto</b><br>Masters whose rules don't apply abstain; no data means no verdict (exit code 3).</td>
</tr>
</table>

---

## 🚀 Quickstart

Try it (Python 3.10+):

```bash
git clone https://github.com/BruceLanLan/augur.git && cd augur
python3 -m venv .venv && source .venv/bin/activate && pip install -e ".[data]"
augur analyze AAPL     # each master's verdict, the consensus and a position size
augur consensus SPY    # an ETF: fund consensus, overview, health checklist, which masters apply
```

Full install (optional extras):

```bash
git clone https://github.com/BruceLanLan/augur.git && cd augur
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[data]"            # core + live data via yfinance
# optional: pip install -e ".[data,mcp]"  MCP server
#           pip install -e ".[export]"    PDF export

# SEC EDGAR requires a real contact email in requests (US filings data)
export AUGUR_EDGAR_CONTACT_EMAIL="you@example.com"
# The masters' analysis text is Chinese by default; for English:
export AUGUR_LANG=en
```

Open the dashboard:

```bash
augur serve --open                 # http://localhost:8000, ⌘K opens the command palette
```

<details>
<summary><b>Everyday commands and English output</b></summary>

```bash
augur --lang en analyze AAPL       # all 18 masters + weighted consensus + position size, analysis text in English
augur analyze AAPL                 # the same; Chinese text unless AUGUR_LANG=en is set
augur fetch SPY                    # ETF: overview (AUM, expense ratio, NAV, premium/discount) + health checklist
augur consensus SPY                # ETF: fund consensus of 4 masters (no sizing); none if technicals are missing (fewer than 3 apply)
augur workflow AAPL                # multi-step analysis, saves a RunBundle, prints the Run ID
augur report from-run AAPL         # report from the latest run: consensus, disagreement map, provenance
augur export AAPL --format md      # export the latest run (md / json / evidence-pack / pdf)
augur committee AAPL --preset value -q "Is the moat widening or narrowing?"
augur valuation AAPL               # two-stage DCF (FCFE by default: levered FCF at the cost of equity); fetches FCF and shares and cites them
augur skill run earnings-prep AAPL # built-in research skill: pre-earnings dossier (4 in total, see below)
augur watchlist add AAPL           # add to the watchlist
augur earnings --backfill          # backfill watchlist earnings dates from SEC 8-K (needs network)
augur cycle                        # watchlist earnings cycle: who is ready, what is missing, what next
```

Except for `augur earnings --backfill`, these commands run from a fresh install in the offline smoke test in CI. When no market data can be fetched (unknown ticker, network down), commands show `WITHHELD (no data)` with the reason and exit with status 3 instead of giving a score (v14.5). Without a network, `augur analyze NVDA --pe 60 --roe 0.45` takes metrics by hand, `augur backtest AAPL --demo` uses offline synthetic data, and `augur cycle` reads local state only.

**English output**: the masters' findings, reasoning and risks, the consensus notes, the ETF health check and `augur report` are written in Chinese unless you ask for English. Put the global option `--lang en` before any command (`augur --lang en consensus SPY`), or set `AUGUR_LANG=en` once (in your shell profile, or the `env` of the MCP server or a cron job) so every command writes English; `--lang` wins over `AUGUR_LANG`, and the default stays Chinese. The CLI's own labels are always English (since v14.3 the `augur backtest` IC summary and `list-personas` follow `--lang` too), and JSON output carries a `lang` field.

</details>

---

## ⏳ Time machine

Replay a past day: today's 18 rules, using only the data known that day.

```bash
augur timemachine AAPL --date 2024-12-02 --compare 2025-12-01 --lang en
```

<img src="docs/images/screenshots/v15/cli-timemachine.png" alt="augur timemachine AAPL --date 2024-12-02 --compare 2025-12-01 --lang en" width="100%">

The same command with English output (run on 2026-12-17). It is also the MCP tool `augur_timemachine`, `GET /api/timemachine/{ticker}?date=…&compare=…`, and the Dashboard's Time Machine page (`/timemachine`):

<img src="docs/images/screenshots/v15/dashboard-timemachine.png" alt="Dashboard Time Machine page: AAPL consensus on 2024-12-02 vs 2025-12-01 (English UI)" width="100%">

<details>
<summary><b>The other three parts of the page: monthly consensus strip, master readings, what happened next</b></summary>

<img src="docs/images/screenshots/v15/dashboard-timemachine-strip.png" alt="Consensus strip for the first trading day of each month" width="100%">

<img src="docs/images/screenshots/v15/dashboard-timemachine-masters.png" alt="The 18 masters on D and on the compare date, and the fields not visible on D" width="100%">

<img src="docs/images/screenshots/v15/dashboard-timemachine-outcomes.png" alt="Total return of the stock and SPY over the next 1, 3, 6 and 12 months" width="100%">

</details>

Dashboard `/timemachine?ticker=AAPL&date=2024-12-02&compare=2025-12-01` (English UI, 2026-12-17). Date inputs follow the browser's region (day/month/year in the screenshot). The page rounds master scores to one decimal, so a score that lands exactly on x.x5 can differ from the CLI by 0.1 (Marks 2.25: CLI 2.2, page 2.3).

- The first lookup of a US company downloads SEC data: in an interleaved v15.1 measurement (AAPL, MSFT, NVDA 5 times each) the median fell from 7.5 s to 6.45 s; what is left is mostly network time to sec.gov, so a slow network still takes it past 8 s. Another date for the same ticker in the same process (dashboard, MCP server) usually takes under a second.
- A-share and Hong Kong stocks get a technical half panel (v15.1, below); ETFs, indices (`^GSPC`) and crypto (`BTC-USD`) take the technical path; non-US listings do not use the US VIX/SPY market regime.
- Details: [docs/en/TIME_MACHINE.md](docs/en/TIME_MACHINE.md).

### A-shares and Hong Kong: technical half panel (v15.1)

A-shares and Hong Kong have no free filings source queryable by filing date, like SEC, so only the daily bars known on D are read: the 4 masters that read technicals and market state (arps, dalio, marks, soros) vote and the 14 company masters **abstain** ("no point-in-time filings"; an abstention is not a neutral reading). The dates follow a rule fixed in advance (the first trading day of June 2025, compared 12 months later), not picked:

```text
$ augur timemachine 600519.SS --date 2025-06-03 --compare 2026-06-03 --lang en
600519.SS @ 2025-06-03  close 1,509.00 CNY (price actually traded that day)
Technical half panel (no point-in-time filings)

Consensus: neutral  5.4/10  confidence 42%
Market regime that day: not used (US VIX/SPY does not describe non-US markets and usually closes after them)
…
Horizon | Stock  | Benchmark | Excess
12m     | -11.9% | +31.6%    | -43.5%
```

<img src="docs/images/screenshots/v15/dashboard-timemachine-cn-half.png" alt="Dashboard Time Machine page: 600519.SS 2025-06-03 vs 2026-06-03, technical half panel (English UI)" width="100%">

Under the same rule 0700.HK (2025-06-02) also read neutral 5.4; 12 months later the stock was −2.2% and 2800.HK +15.3%. Both read neutral; afterwards one lagged its benchmark by a wide margin and the other led, then lagged. **A single example says nothing about whether the rules work**, and a half panel is not a full reading or comparable with a US full panel.

<details>
<summary><b>Full text output and what the replay uses</b></summary>

```text
AAPL @ 2024-12-02  close 239.59 USD (price actually traded that day)
Full panel (SEC annual filings)
SEC filing used: 10-K for the period ending 2024-09-28, filed 2024-11-01

Consensus: neutral  5.9/10  confidence 68%
Market regime that day: Sideways
Sector: Technology (current classification, not as of D)

Masters (18 applicable)
Master                | Signal  | Score | Did not see                                                             
------------------------------------------------------------------------------------------------------------------
ARPS Crypto/Gold      | bullish | 7.4   | beta_1y                                                                 
Leopold Aschenbrenner | neutral | 6.6   | insider_ownership, institutional_ownership                              
Warren Buffett        | neutral | 6.7   | institutional_ownership                                                 
Cathie Wood           | bearish | 3.7   |                                                                         
Ray Dalio             | neutral | 6.3   |                                                                         
Dan Bin               | bullish | 7.9   | institutional_ownership                                                 
Dayu (BTCdayu)        | neutral | 6.8   | insider_ownership, institutional_ownership, max_drawdown, short_interest
Duan Yongping         | neutral | 7.1   | insider_ownership, institutional_ownership                              
Philip Fisher         | neutral | 6.2   | institutional_ownership                                                 
Benjamin Graham       | bearish | 2.6   |                                                                         
Li Lu                 | neutral | 4.2   | insider_ownership, institutional_ownership                              
Peter Lynch           | neutral | 5.5   |                                                                         
Howard Marks          | bearish | 2.2   | institutional_ownership, short_interest                                 
Charlie Munger        | neutral | 6.1   | institutional_ownership                                                 
Serenity              | neutral | 6.2   | max_drawdown                                                            
George Soros          | neutral | 5.6   | beta_1y, short_interest                                                 
Peter Thiel           | neutral | 6.5   | insider_ownership, institutional_ownership                              
Zhang Lei             | bullish | 7.5   | insider_ownership, institutional_ownership                              

Data not visible on D: institutional_ownership, insider_ownership, short_interest, beta_1y, max_drawdown, business_summary

What happened next (total return incl. dividends, benchmark SPY)
Horizon | Stock  | Benchmark | Excess
-------------------------------------
1m      | +1.8%  | -2.8%     | +4.6% 
3m      | +1.1%  | -1.2%     | +2.3% 
6m      | -15.6% | -1.2%     | -14.4%
12m     | +20.0% | +14.3%    | +5.7% 

Compared with 2025-12-01
Full panel (SEC annual filings)
Consensus: neutral  6.0/10  confidence 69%
No master changed signal

Consensus uses the default weights (no learned weights), no news sentiment and no position sizing; the sector is the current classification, not as of D.
Today's rules applied to the data known on D, not what augur said at the time; a single example says nothing about whether the rules work.
```

That is the verbatim output of a run on 2026-12-17. It uses only data public on D: daily bars up to D (the price actually traded that day, not an adjusted one) and the latest 10-K **filed** before D (converted by the real stock splits between filing and D). It runs today's master rules and consensus engine with default weights: no learned weights, no news sentiment, no position size, nothing written to the learning record; the sector is today's classification and says so. "Did not see" lists the fields each master could not see on D. Below come the 1/3/6/12-month total returns (with dividends) of the stock and the SPY benchmark; `--compare` reads a second day the same way and lists masters whose signal changed. **This is not what augur said at the time, and one example says nothing about whether the rules work**, so there is no hit rate or IC.

</details>

---

## 🤔 Why Augur

Most AI stock pickers ask a large language model for the answer. Augur's analysis does not call an LLM; what you get is a research record you can check later.

| | LLM stock picker | Augur |
|---|---|---|
| How the verdict is made | Generated by an LLM; the same question can get a different answer | Rule-based scoring; the same inputs give the same scores, so it can be backtested |
| What you get | "On one hand… on the other…" | 18 independent verdicts, and where the masters agree and disagree |
| Where the data came from | Unclear | Every evidence item carries its source, business time, availability time and retrieval time |
| Missing data | Silently zero | Marked `missing`; masters that need the field abstain (`abstain`) and say why |
| Three months later | No memory of what it said | Each run is an immutable RunBundle you can export, compare and review |
| Where your data lives | Someone's cloud | Locally in `~/.augur` (override with `AUGUR_DATA_DIR`), no telemetry |

---

## 🔍 Analysis, ETFs and crypto

<img src="docs/images/screenshots/v15/cli-analyze.png" alt="augur --lang en analyze AAPL" width="100%">

`augur --lang en analyze AAPL` (live data, 2026-12-17, v15): fetches live data, has the 18 masters score independently, and prints the consensus signal, score, confidence and position size (since v15 the signal follows the score: ≥ 7 bullish, ≤ 4 bearish; 0 for a neutral consensus), followed by key findings and which masters are bullish, neutral or bearish. Key findings are taken verbatim from the masters' rule output; with `--lang en` they are in English, without it in Chinese.

### No data, no verdict

Until v14.4, when every data provider failed (a mistyped ticker, a network outage, a yfinance rate limit), augur had the 18 masters score an all-zero context as usual: `augur consensus ZZZZQX` printed "NEUTRAL 4.6/10, confidence 57%" with bullish findings; the dashboard showed "Data source: yfinance live" and HOLD 4.6; `augur report` printed 757 lines of masters scoring zeros. From v14.5, a context the data layer marks as having no data **gets no consensus**:

```bash
augur --lang en consensus ZZZZQX ; echo $?    # WITHHELD (no data), exit code 3
```

<img src="docs/images/screenshots/v15/cli-no-data.png" alt="augur --lang en consensus ZZZZQX: WITHHELD (no data), exit code 3" width="100%">

`augur --lang en consensus ZZZZQX` (run 2026-12-17, v15): yfinance returns 404; the consensus reads `WITHHELD (no data)`, score `--`, position size n/a, followed by the data source, the error and what to do; the exit code is 3. Since v15 stooq is retired (its quote endpoint returns 404 for every symbol) and is no longer in the provider chain; in v14.5 there was a second 404 line from stooq here.

- **CLI**: `analyze`, `consensus`, `report`, `fetch` and `committee` behave the same way; with `--json`, stdout is still parseable JSON (`consensus_withheld`, `withheld_code`, `data_source`, `data_error`). `augur fetch` no longer shows defaults such as RSI 50.0 or MACD 0.0000 as data; it prints `n/a`.
- **Price-only is withheld too**: when only price, volume and change come back, with fundamentals and technicals left at defaults, there is no consensus either (funds are not affected by this rule). In v14.5 this was the stooq fallback; since v15 stooq is retired, and after yfinance only finnhub / alphavantage remain, if you set their keys.
- **APIs and MCP**: `/api/analyze` and `/api/report` add `consensus_withheld`, `withheld_code` (`no_data` or `fund_too_few_applicable`), `withheld_reason` and `data_error`; `data_source` is the provider that actually served the data (`none` when nothing did) — it used to say `yfinance` whenever nothing raised. MCP tools say there is no data.
- Nothing is written to the learning records; failed fetches are not cached, so a retry really fetches again; metrics passed by hand (`--pe` etc.) are analysed as before. Full contract: [docs/NO_DATA.md](docs/NO_DATA.md) (Chinese).

<img src="docs/images/screenshots/v15/dashboard-no-data.png" alt="Dashboard stock page: red banner, no market data for ZZZZQX" width="100%">

Dashboard stock page (`/stocks?ticker=ZZZZQX`, English UI, 2026-12-17): a red banner says there is no market data and why; the consensus card shows WITHHELD and `--`, with no position and no master scores.

### ETFs, indices and crypto

<img src="docs/images/screenshots/v15/etf-consensus.png" alt="augur --lang en consensus SPY" width="100%">

`augur --lang en consensus SPY` on live data (2026-12-17, v15): fund consensus NEUTRAL 5.2/10, confidence 43%, 4 of 18 masters applicable, position size n/a (fund); then the ETF overview with total returns (YTD, 1y, 3y and 5y annualised), the health checklist, the 4 applicable masters' readings (in English) and the 14 that abstained.

- **How ETFs are recognized**: yfinance `quoteType` ETF or MUTUALFUND, or an A-share fund code (Shanghai codes starting 51 / 56 / 58, Shenzhen codes starting 15). `fetch`, `analyze`, `consensus` and `report` show an ETF overview for funds instead of company fundamentals.
- **ETF overview**: AUM in USD, expense ratio, yield, category, NAV and its date, premium/discount (against the close on the NAV date), top-10 weight, bid/ask spread and look-through P/E.
- **Health checklist**: flags an expense ratio above 0.50% or 1.00%, AUM below $50M (closure risk), a premium/discount beyond ±1%, a top-10 weight above 50%, and a spread above 0.5%. Items that cannot be checked for lack of data are listed as unchecked rather than guessed.
- **Abstention**: masters whose rules read company financials return "not applicable" on a fund instead of a score. Which masters apply is decided by a test: change company fields on an ETF and see whose score moves; those masters do not apply. In v14.0 only Dalio applied; since v14.1 Marks, Soros and ARPS also have a fund reading that uses only technical, market and ETF-profile data (price vs. the 50/200-day averages, the 52-week range, RSI, MACD, 20-day volatility), so 4 masters apply.
- **Fund consensus**: with at least 3 applicable masters the output is a "fund consensus": equal weights scaled by data coverage, without the industry weights, learned weights or news-sentiment shift tuned for stocks; no position size, and nothing written to the learning records. When price, the moving averages or MACD are missing (for example with only a manual price), these masters abstain with "fund technicals missing" and the consensus is WITHHELD; the output lists "rules not applicable" and "fund technicals missing" separately.
- **Data sources and limits**: US and Hong Kong ETFs take NAV from yfinance, which gives no date; Augur infers it as the trading day before the latest bar and marks it as inferred. A-share ETFs take unit NAV and its real date from Sina's public quote endpoint; free sources do not provide AUM, expense ratio or holdings for A-share ETFs, so those show as unchecked.
- **Premium history and returns (v14.2)**: A-share ETFs compare Eastmoney's NAV history with the close on the same days over about 58 sessions (mean, largest |premium|, days beyond 1%; dividends and splits handled), and the checklist flags a persistent premium/discount (beyond 1% on at least half of at least 20 sessions; on 2026-12-09 the QDII ETF 513100.SS averaged +16.8%, beyond 1% on all 58 sessions). US and Hong Kong ETFs show total returns from Yahoo (YTD, 1y, 3y/5y annualised). There is no tracking error, and no NAV history for US / HK ETFs.

<img src="docs/images/screenshots/v15/etf-premium-history.png" alt="augur --lang en fetch 510300.SS" width="100%">

`augur --lang en fetch 510300.SS` (2026-12-17): an A-share ETF with NAV, NAV date and premium/discount; the `Premium 58d` line summarises premium history (mean −0.05%, max |0.54|%, no day above 1%, 2026-09-17..2026-12-15). AUM, expense ratio and top-10 weight show `unknown`, and the health check lists them under `Not checked (no data)`.

<img src="docs/images/screenshots/v15/dashboard-etf-card.png" alt="ETF card on the Dashboard stock page" width="100%">

Dashboard stock page (`/stocks?ticker=SPY`, English UI, 2026-12-17): the ETF profile card has a total-return row; the consensus card is labelled Fund Consensus, position n/a, with a note that it is 4 masters' readings and no company fundamentals.

**Indices and crypto (v15)**: indices such as `^GSPC`, `000001.SS` and `399001.SZ` take the fund path (asset type `index`); for crypto such as `BTC-USD`, ARPS, Dalio, Marks and Soros give readings, masters who read company financials abstain as `crypto`, and there is no position size.

---

## 📈 Backtests: the honest numbers

`augur backtest` used to report only IC and hit rate. Since v14.3 the replayed consensus signal is traded: signal on the close of day t, filled at the t+1 open; long when bullish, flat when neutral, flat when bearish by default (`--bearish short` to short); `--cost-bps` per unit of turnover (default 5). The result sits next to buy-and-hold over the same window: total and annualised return, volatility, Sharpe (`--risk-free` for a risk-free rate), max drawdown with dates, time in market and trades. Fewer than 60 trading days is flagged as a low sample; with no replayed signals the strategy metrics are empty with the reason. Method and limits: [BACKTEST_METRICS.md](docs/BACKTEST_METRICS.md) (Chinese).

```bash
augur backtest MSFT --days 365                           # default: 5 bps, flat when bearish
augur backtest MSFT --days 365 --cost-bps 10 --bearish short --risk-free 0.04
augur backtest MSFT --days 365 --agents                  # also each master followed alone
augur backtest MSFT --days 365 --rule mean_score         # v14.4: a fractional-position rule (see above)
augur backtest SPY --days 365 --json                     # full result (fractions, equity curve included)
```

**The honest result: with the default rule, following the consensus beat buy-and-hold on total return only on the 2 of 6 tickers where buy-and-hold fell (MSFT, 2800.HK), and trailed on the 4 where it rose.** 365 trading days measured with v15 on 2026-12-17 (default settings, `augur --lang en backtest <ticker> --days 365`; P&L window: US tickers 2025-07-07 to 2026-12-16, 510300.SS 2025-06-17 to 2026-12-17, 2800.HK 2025-06-25 to 2026-12-17):

| Ticker | Follow consensus | Buy-and-hold |
|---|---|---|
| MSFT | +2.90% (Sharpe 0.20, max drawdown −23.88%, in the market 65.8% of days) | −14.07% (Sharpe −0.19, max drawdown −34.50%) |
| SPY | −4.36% (−0.51, −7.19%) | +13.56% (0.69, −11.62%) |
| QQQ | −2.31% (−0.16, −11.45%) | +16.14% (0.59, −19.91%) |
| 510300.SS | +5.39% (0.49, −11.74%) | +6.91% (0.35, −22.24%) |
| 2800.HK | −5.47% (−0.52, −11.86%) | −6.35% (−0.16, −19.27%) |
| AAPL | 0% (never in the market over 365 days, 0 trades) | +56.31% (1.39, −13.80%) |

The backtest's default `majority` rule is an equal-weight majority of the 18 masters' signals, **not** the live consensus signal (since v15 the live signal follows the weighted consensus score: ≥ 7 bullish, ≤ 4 bearish): over these 365 MSFT days the two differ on 159 days (43.6%, run on 2026-12-17), each time the vote bullish and the score neutral (the comparison uses the replay's as-of consensus score, without the live sentiment shift; `PYTHONPATH=src python scripts/majority_vs_live_consensus.py MSFT 365`). On the 4 ETFs and AAPL the strategy is mostly flat (in the market on 0–35% of days) and missed the rally where buy-and-hold rose; on MSFT it was in the market on 65.8% of days and made 2.90% while buy-and-hold fell 14.07%; on 2800.HK it lost 0.88 points less than buy-and-hold. Its drawdowns were all shallower and its Sharpe was higher on MSFT and 510300.SS, but its total return was lower on all 4 rising tickers. The MSFT, SPY and AAPL buy-and-hold figures match a direct yfinance computation (first open after the first signal to the last close: −14.07%, +13.56%, +56.31%). This measures the current signal; it is not a recommended way to trade, and the pre-registered v14.4 study (above) found no better rule. The v15 replay adds the sector classification (13 of the 18 masters read it) and scoring changed, so these figures are not comparable with the v14.5 ones (e.g. MSFT −12.44% vs −6.79%, in the market 16.7% of days).

<img src="docs/images/screenshots/v15/backtest-cli.png" alt="augur --lang en backtest MSFT --days 365" width="100%">

`augur --lang en backtest MSFT --days 365` (live data, 2026-12-17, v15): the masters' IC and hit rates at the top, then following the consensus against buy-and-hold; the rule line says it is a majority vote of the masters' signals (not the live consensus score) and the sector is labelled as the current classification. P&L window 2025-07-07 to 2026-12-16 (the latest 365 signals, run to the latest day); IC window 2025-04-09 to 2026-09-22 (needs complete forward returns, so it ends 60 trading days before the latest bar). Total return +2.90% vs −14.07%, Sharpe 0.20 vs −0.19, max drawdown −23.88% vs −34.50%, 65.75% of the time in the market, excess return +16.97%.

<img src="docs/images/screenshots/v15/backtest-page.png" alt="Dashboard backtest page: SPY 365-day equity curve" width="100%">

The dashboard backtest page (`/backtest`, SPY, 365 days, English UI, 2026-12-17, v15): the orange line follows the consensus, the grey line is buy-and-hold; the cards at the top show annualised return (−3.0% vs 9.2%), max drawdown (−7.2% vs −11.6%), Sharpe (−0.51 vs 0.69) and the average master hit rate (45.9%, the mean of the masters' 20-day hit rates, not the strategy's win rate), with the metrics table below; the note under the signal rule says none of the four rules is the live consensus signal.

- **ETFs** are replayed on technicals only with the same rule as the live fund consensus (Dalio, Marks, Soros and ARPS weighted by coverage, no consensus and flat below 3 readings) and without SEC lookups, so one year of SPY takes seconds. The ETF profile (premium, spread, AUM) has no history and is not replayed.
- **Stocks without SEC annual reports** (Hong Kong and A-shares, e.g. 0700.HK, 600519.SS) return `no_signals` (reason `no_sec_annual_report`) after one lookup, with buy-and-hold only; fundamentals are not invented.
- **Fixes in the same release**: Dayu's daily-move thresholds now read a fraction (2% / 5% / 10% / 20%; they never fired before); `augur risk-review` finds the right Item 1A for NVDA, MSFT and JPM (NVDA 79 → 31 risks, MSFT 3 → 21, JPM from an error to 61), and SEC downloads are compressed, so `risk-review MSFT` went from about 190 s to 6–10 s.
- **English for the rest**: the masters' chat personas and system prompts, the chat prompts, the dashboard pages and live channels, and the bots' own text (`AUGUR_<BOT>_LANG`). See [docs/I18N.md](docs/I18N.md) (Chinese).

<details>
<summary><b>Do the master signals make money? The pre-registered v14.4 test and the v15 erratum</b></summary>

v14.3 showed that trading the default consensus lost to buy-and-hold. v14.4 asks whether any honest way of turning the masters' readings into a position does better. The protocol — four rules (`majority`, the default; `mean_score`, `net_vote` and `agreement`, which turn the mean score, the net vote or the agreement-damped mean score into a fraction of capital), two controls (buy-and-hold and an SMA200 trend rule), the sample, the windows and the pass criteria — was committed on its own before any rule was evaluated; the results came in a later commit. The sample is the project's existing list of 37 US equities (36 evaluated: XOM had no replay records at the time and was dropped, not replaced) plus 4 ETFs reported separately; out of sample is 2024-01-03 to 2026-09-01 (668 trading days); intervals come from a stationary block bootstrap with a Bonferroni correction for the four rules.

**Result: no rule passes, and the default stays `majority`.** Out of sample, equal-weight portfolio of 36 equities:

| Rule / control | Sharpe | Total return | Max drawdown | Avg position |
|---|---|---|---|---|
| `majority` (default) | 1.05 | +4.1% | −1.5% | 3.4% |
| `mean_score` | 1.42 | +11.2% | −3.5% | 15.6% |
| `net_vote` | 1.21 | +4.7% | −1.4% | 6.5% |
| `agreement` | 1.47 | +5.8% | −1.9% | 8.5% |
| Buy and hold | 1.63 | +79.8% | −18.7% | 100% |
| SMA200 trend | 1.42 | +39.2% | −13.5% | 70.7% |

Against buy-and-hold every rule's Sharpe difference is negative as a point estimate (−0.16 to −0.57); against SMA200 it is −0.37 to +0.05; every interval crosses zero. The Sharpe ratios of 1.05–1.47 come with 3–16% average exposure. So there is no evidence that the masters' readings add anything as a timing signal, which is not the same as proving them useless: the intervals are wide, the window is one mostly rising market, and the ticker list has survivor bias. **Use the masters as a research lens and a checklist, not as a trading signal.** Protocol and results: [SIGNAL_STUDY_2026-12.md](docs/research/SIGNAL_STUDY_2026-12.md) (Chinese; the numbers are in [signal_study_2026-12.json](docs/research/signal_study_2026-12.json)).

**Erratum (v15.0)**: the table above is the original run (v14.4.0, 36 stocks). After the v14.5.2 replay data fixes the study was rerun twice under the same protocol (R-A: data fixes only; R-B: the v14.5.2 code; 37 stocks), and **still no rule passes; the default stays `majority`**. For example in R-B `majority` has a Sharpe of 0.94 at 4.9% average exposure, `agreement` 1.50 at 10.5%, buy-and-hold 1.65. A fresh re-fetch with the v14.4.0 code reproduces the original (Sharpe differences within 0.046). All three runs replayed without a sector classification (13 of the 18 masters read it); this is disclosed in §7.9.7 of the study, which is not rerun; since v15 the replay has a sector. See [SIGNAL_STUDY_2026-12.md](docs/research/SIGNAL_STUDY_2026-12.md) §7.9.

<img src="docs/images/screenshots/v14/signal-study.png" alt="Pre-registered signal study: out-of-sample results table and Sharpe-difference intervals" width="100%">

The study figure, generated from the committed results JSON: the out-of-sample table, and each rule's Sharpe difference with its 98.75% interval against buy-and-hold and against the SMA200 trend.

To check a ticker yourself, backtests take `--rule` (CLI, `/api/backtest/run?rule=`, or the "Signal rule" dropdown on the dashboard backtest page); in v14.4 the default `majority` gave the same numbers as v14.3 (from v14.5 the P&L window moved to the latest day, so the numbers changed; see below):

```bash
augur backtest MSFT --days 365 --rule mean_score         # fractional position; adds "Average position"
```

</details>

---

## 🧠 How Augur uses LLMs

Scoring never uses an LLM; interpretation can be handed to one. There are three modes:

| Mode | Who does the thinking | API key? | How |
|---|---|---|---|
| Default: deterministic rules | The 18 masters' rules and the consensus engine | No | `augur analyze` / `consensus` / `workflow` / dashboard; runs offline when you pass metrics by hand |
| MCP / skills: the host agent interprets | The agent you already use (such as Claude Code, Claude Desktop or Hermes) calls Augur's tools for scores and evidence and interprets them with its own model | Handled by the host; Augur needs none | `claude mcp add augur -- augur-mcp`, or add `augur-mcp` to Claude Desktop (see [Claude / Agent integration](#-claude--agent-integration)) |
| Optional: bring-your-own-key master chat | The OpenAI-compatible endpoint you configure | `OPENAI_API_KEY` | `pip install -e ".[llm]"`, set `OPENAI_API_KEY`, optionally `OPENAI_BASE_URL` and `AUGUR_CHAT_MODEL` (default `gpt-4o`); used by `augur chat` and the dashboard `/chat`. Without a key, chat returns template replies |

One paid feature is off by default: with `AUGUR_EDGAR_GUIDANCE_EXTRACTION=1`, `augur guidance` uses the same OpenAI-compatible endpoint to extract management outlook from 10-K / 10-Q filings.

---

## 📖 Earnings research walkthrough

Here is the order a new user would follow: build a watchlist, backfill earnings dates, run the earnings cycle, and look at the research output. The screenshots come from real data for AAPL, MSFT and NVDA (live quotes and SEC EDGAR); terminal screenshots show the main part of the output.

### Build a watchlist and backfill earnings dates

```bash
augur watchlist add AAPL
augur watchlist add MSFT
augur watchlist add NVDA
augur earnings --backfill
```

The watchlist drives the earnings cycle: `augur earnings`, `augur cycle` and the dashboard Earnings Queue all read tickers from it.

<img src="docs/images/screenshots/v15/earnings-backfill.png" alt="augur --lang en earnings --backfill" width="100%">

`augur earnings --backfill` reads each watchlist ticker's past earnings dates from SEC 8-K filings (Item 2.02, results of operations), then estimates the next date from the recent reporting cadence and marks it `estimated`, never confirmed. Entries you wrote into the earnings calendar by hand are kept. It needs a network connection and `AUGUR_EDGAR_CONTACT_EMAIL`; `-t AAPL` limits it to one ticker.

### The earnings cycle in one command

<img src="docs/images/screenshots/v15/cycle.png" alt="augur --lang en cycle --days 120" width="100%">

For every watchlist ticker reporting within the next N days (30 by default; change it with `--days`), `augur cycle` shows whether the dossier is ready, the dossier itself, what changed between the last two runs and how the thesis moved, then ends with `ready X/Y` and a next step per ticker. It reads saved local state only and makes no network calls; when something is missing it says so and gives the command that fills it.

Since v15.1 the loop can be finished from the CLI alone: `augur records guidance add` (prior management guidance, needed for `cycle` readiness), `augur records thesis add`, `augur records questions add|answer`, `augur records decisions record`; runs also record claim ids. See [docs/en/RESEARCH_LOOP.md](docs/en/RESEARCH_LOOP.md).

### Research output

`augur dossier AAPL` builds a pre-earnings dossier, `augur report from-run AAPL` writes a research report from the latest run, and `augur skill run` runs a built-in research skill. All screenshots below are v15 runs from 2026-12-17 (English output); where long output was trimmed, the image says so in italics.

<img src="docs/images/screenshots/v15/skill-earnings-prep.png" alt="augur --lang en skill run earnings-prep AAPL" width="100%">

`augur skill run earnings-prep AAPL`: the consensus of all 18 masters, with each disagreement citing evidence IDs, disagreements without supporting evidence flagged as "evidence gap", and a comparison with the previous run. The next earnings date comes from the local earnings calendar and is marked `confirmed` or `estimated`; if the calendar has no entry, it says so. Before running, the runner checks that every capability, network domain and local resource a step uses is declared in the manifest, and refuses to start if any check fails. Each run is saved as a RunBundle.

<img src="docs/images/screenshots/v15/skill-filing-delta.png" alt="augur --lang en skill run filing-delta AAPL" width="100%">

`augur skill run filing-delta AAPL`: pulls XBRL data from the two latest 10-Ks and lists items that changed by 5% or more; amounts in B / M / T, ratios in %, and ledger entries labelled by fiscal year such as `FY2026` (v15). The other two built-in skills are `debt-covenant-review` (leverage and interest cover) and `insider-cluster-review` (clustered Form 4 insider trades); see the [skills guide](docs/skills-guide.md).

<img src="docs/images/screenshots/v15/research-report.png" alt="augur --lang en report from-run AAPL" width="100%">

`augur report from-run AAPL` (after `augur workflow AAPL` has saved a run): the bull/bear vote, the dimensions on which masters disagree (each citing evidence IDs and naming the fact that would settle it), where they agree, disagreements that lack evidence, and the run ID, code version, step status and evidence coverage.

<img src="docs/images/screenshots/v15/risk-review.png" alt="augur --lang en risk-review AAPL --limit 3" width="100%">

`augur risk-review AAPL`: compares the risk-factor sections of the two latest 10-Ks and lists new, removed, modified and escalated risks; a reworded risk appears once under "modified", with its similarity to last year's text. AAPL 10-K of 2026-11-03 vs 2025-10-31: 28 risks, 1 new, 20 modified. From v15 severity is recalibrated (only existential wording counts as critical) and the labels follow `--lang`; risk text is quoted from the filing.

<img src="docs/images/screenshots/v15/eval-personas.png" alt="augur --lang en eval personas AAPL" width="100%">

`augur eval personas AAPL`: using the records `augur backtest` produces, drops one master at a time to see whether the consensus IC gets better or worse, and lists masters whose scores never change and so carry no information. Forward returns overlap day to day, so the confidence intervals are optimistic; treat it as a screen, not as weights. `augur eval factors` gives each master's score as a factor, with IC and t-test.

---

## 🎭 18 Investment Masters

Each master is a rule-based implementation of a public investment philosophy, spanning value, growth, macro and the Chinese market. Their reasoning and findings are in Chinese by default and in English with `augur --lang en` or `AUGUR_LANG=en` (since v14.2).

| School | Masters |
|------|------|
| 🏦 Classic value | Warren Buffett · Benjamin Graham · Charlie Munger · Philip Fisher |
| 🚀 Growth & innovation | Peter Lynch · Cathie Wood · Peter Thiel · Leopold Aschenbrenner |
| 🌍 Macro & cycles | Ray Dalio · George Soros · Howard Marks · ARPS (crypto / gold) |
| 🇨🇳 Chinese value | Duan Yongping · Zhang Lei · Li Lu · Dan Bin · Dayu |
| ⚙️ Special strategy | Serenity (AI compute supply chain) |

The consensus engine weights each master by confidence, data coverage and sector relevance (since v15 industry weights count once, with built-in multipliers averaging 1 per sector), and returns a consensus score, confidence, a signal (score ≥ 7 bullish, ≤ 4 bearish) and a position size: `min(20%, edge × confidence × 0.5)` with edge = (score − 5) / 5, only for a bullish company, so it is 0 or roughly 14–20% (called a "Kelly size" before v15, though it never was a Kelly fraction). `augur list-personas` lists every master ID.

<img src="docs/images/screenshots/v15/personas.png" alt="Dashboard personas page (English UI)" width="100%">

Dashboard personas page (`/personas`, English UI, 2026-12-17): compare two masters and filter by school; each card shows the master's philosophy.

---

## 📊 Dashboard

`augur serve --open` starts the server and opens http://localhost:8000. The sidebar has four groups: Research, Investors, Tools and System.

The UI is in Chinese, English, Japanese and Korean (v15.1 completes Japanese and Korean). Home page in Japanese and Korean:

<img src="docs/images/screenshots/v15/dashboard-home-ja.png" alt="Dashboard home (Japanese UI)" width="49%"> <img src="docs/images/screenshots/v15/dashboard-home-ko.png" alt="Dashboard home (Korean UI)" width="49%">

| Page | Path | What it does |
|---|---|---|
| Home | `/` | Market data and masters overview |
| Stock analysis | `/stocks` | Enter a ticker and all 18 masters analyze it; ETFs get an ETF overview card |
| Personas / Committee / Debate / Compare | `/personas` · `/committee` · `/debate` · `/compare` | All masters, preset committees, multi-round debate, five-axis radar |
| Earnings Queue / Scorecard | `/earnings` · `/scorecard` | Earnings events and missing dossier items, post-earnings scorecard |
| Thesis Journal / Research Inbox | `/thesis` · `/inbox` | Theses, falsification conditions, decision log; pending events |
| Valuation Lab | `/valuation` | Two-stage DCF and sensitivity grid |
| Time Machine | `/timemachine` | Go back to a past day: today's rules on the data known then, the returns after, a monthly consensus strip (v15) |
| Backtest | `/backtest` | IC leaderboard of the replayed signals; equity curve and metrics of following the consensus vs buy-and-hold (v14.3); signal-rule dropdown (v14.4); the equity curve runs to the latest day, with the IC and P&L windows shown separately (v14.5) |
| History / Portfolio / Watchlist / Settings | `/history` · `/portfolio` · `/watchlist` · `/settings` | Run history, portfolio and risk, scheduled analysis, layout and master subset |

<img src="docs/images/screenshots/v15/dashboard-home.png" alt="Dashboard home (English UI), Time Machine in the sidebar" width="100%">

<details>
<summary>More screenshots: Earnings Queue, Scorecard, Thesis Journal, Valuation Lab</summary>

<img src="docs/images/screenshots/v15/dashboard-earnings-queue.png" alt="Earnings queue page" width="100%">

`/earnings`: the Earnings Queue reads the same watchlist and earnings calendar as `augur earnings`. For each ticker it lists the dossier items still missing and the command that fills each; estimated dates are marked `estimated`.

<img src="docs/images/screenshots/v15/dashboard-scorecard.png" alt="Post-earnings scorecard page" width="100%">

`/scorecard`: the post-earnings scorecard checks which research questions the pre- and post-earnings runs answered. When data is missing it shows `unavailable` and the reason. The dashboard does not yet have a place to save a pre/post run pair, so it cannot produce a full scorecard; `augur scorecard` on the command line can.

<img src="docs/images/screenshots/v15/dashboard-thesis-journal.png" alt="Thesis Journal page" width="100%">

`/thesis`: record a thesis's catalysts, risks and falsification conditions, next to open research questions and the decision log. Research questions are stored locally and `augur dossier` reads them too. The content in the screenshot is a hand-entered example.

<img src="docs/images/screenshots/v15/dashboard-valuation-lab.png" alt="Valuation Lab page" width="100%">

`/valuation`: a two-stage DCF (FCFE by default: levered FCF at the cost of equity, like `augur valuation`; FCFF selectable) that recalculates as you edit inputs, with bull, base and bear scenarios, a probability-weighted fair value, and a discount rate × terminal growth sensitivity grid below. The parameters in the screenshot are example inputs.

</details>

---

## 🔌 Claude / Agent Integration

The MCP server provides 15 tools (including `augur_run_skill`, which runs the built-in skills, and the v15 time machine `augur_timemachine`), 7 research prompts and 5 kinds of read-only resources (`augur://evidence/{id}`, `augur://runs/{id}`, `augur://thesis/{id}`, `augur://decisions/{id}`, `augur://ledger/{ticker}/{quarter}`). It is tested with real stdio sessions on both `mcp` 1.x and 2.x.

```bash
pip install -e ".[data,mcp]"
claude mcp add augur -- augur-mcp   # Claude Code: register as a stdio MCP server
```

Claude Desktop configuration:

```json
{
  "mcpServers": {
    "augur": { "command": "augur-mcp", "env": { "AUGUR_EDGAR_CONTACT_EMAIL": "you@example.com" } }
  }
}
```

The analyze, consensus, debate and committee tools accept `asset_type` (`equity` / `etf` / `fund`; empty means auto-detect). There are also Hermes / OpenClaw skill packs (`src/skills/`, see [docs/en/hermes-setup-guide.md](docs/en/hermes-setup-guide.md)) and Telegram, Slack, Lark/Feishu and WeChat bots. Full guide: [docs/en/agent-integration-guide.md](docs/en/agent-integration-guide.md).

<details>
<summary><b>The 15 MCP tools</b></summary>

| Tool | What it does |
|---|---|
| `augur_analyze` | 18 masters on a stock, ETF, index or crypto (`lang`, `asset_type`) |
| `augur_consensus` | Weighted consensus: score, confidence, signal, position size; WITHHELD without data |
| `augur_debate` | Bull vs bear debate |
| `augur_committee` | Investment committee from a preset or chosen masters |
| `augur_fetch` | Prices, fundamentals and ETF profile; missing fields show `n/a` |
| `augur_sentiment` | News and community sentiment; no data means a null score, never a placeholder |
| `augur_workflow` | Multi-step analysis that saves a RunBundle |
| `augur_timemachine` | Time machine: readings on a past day and what happened after (v15) |
| `augur_run_skill` | Run a built-in research skill (permissions checked first) |
| `augur_list_personas` | List all masters |
| `augur_create_persona` | Create a custom master from YAML |
| `augur_workspace_get` / `augur_workspace_set` / `augur_workspace_profiles` | Read and write workspace settings and profiles |
| `augur_configure` | Deprecated (kept for compatibility) |

</details>

---

## 📎 Reference

The folded blocks below are the full reference: commands, exit codes, upgrade notes and feature maturity.

<details>
<summary><b>All commands (39 top-level commands)</b></summary>

```bash
# Analysis
augur analyze AAPL [--persona buffett] [--json]  # v15: --json is {ticker, lang, asset_type, data_source, consensus_withheld, agents}
augur --lang en analyze AAPL                    # any command: analysis text in English (or AUGUR_LANG=en)
augur consensus SPY · augur fetch 510300.SS · augur report SPY   # ETFs work too
augur workflow TSLA --steps fetch,analyze,consensus,committee,debate,sentiment
augur committee NVDA --agents buffett,munger,dalio
augur batch AAPL MSFT NVDA                      # consensus per ticker; exit 3 if none had data
augur timemachine AAPL --date 2024-12-02 [--compare 2025-12-01] [--json]   # v15 time machine

# Research output
augur report from-run AAPL [--format json]      # consensus + disagreement map + provenance and timing
augur export AAPL --format md|json|evidence-pack|pdf [-o PATH] [--run-id ...]
augur records verify-pack pack.zip              # verify the SHA-256 of every file in an evidence pack
augur dossier AAPL                              # pre-earnings dossier
augur valuation AAPL [--fcf 100e9 --shares 15e9 --growth 0.08 --discount-rate 0.10] [--method fcfe|fcff]  # FCFE by default; --method fcff needs an unlevered --fcf
augur risk-review AAPL                          # risk-factor changes between the last two 10-Ks
augur records ledger AAPL                       # what changed between the last two runs
augur thesis-delta AAPL                         # active theses against the last two runs (offline)
augur scorecard AAPL [--pre RUN --post RUN]     # post-earnings scorecard
augur cycle [--days 30] [--format markdown]     # watchlist earnings cycle
augur filing-delta AAPL --new filing_new.json --prev filing_prev.json   # two JSON snapshots (format in --help); for SEC 10-Ks use augur skill run filing-delta

# Built-in research skills (permissions checked before running; results saved as RunBundles)
augur skill list · augur skill show filing-delta
augur skill run earnings-prep|filing-delta|debt-covenant-review|insider-cluster-review AAPL

# Evaluation (on records produced by augur backtest)
augur backtest MSFT --days 365 [--demo]        # IC + return, drawdown, Sharpe of following the consensus vs buy-and-hold
augur backtest MSFT --cost-bps 10 --bearish short --risk-free 0.04 [--agents] [--json]
augur backtest MSFT --rule mean_score           # position rule: majority (default) / mean_score / net_vote / agreement (v14.4 study: none beat buy-and-hold)
augur eval ic
augur eval personas AAPL [--horizon 20]         # consensus IC, hit rate, leave-one-out contribution per master
augur eval factors AAPL                         # each master's score as a factor: IC, t-stat, p-value

# Research records
augur records decisions list|resolve|report     # decision outcomes and win rate
augur records thesis add|list|status · augur records questions add|answer|list   # v15.1: theses and research questions from the CLI
augur records decisions record AAPL hold [--reasoning ...]   # v15.1: record a decision from the CLI
augur records guidance add AAPL --metric revenue --period "Q1 FY2027" --low 136e9 --high 140e9   # v15.1: prior guidance (cycle readiness)
augur records comments add|list|resolve         # comments on runs, theses, decisions and evidence
augur records citations report|list|accept|reject|fixed   # citation correction queue
augur records audit [--action ...]              # audit log
augur records prune-funds [--apply]             # remove pre-v14 ETF predictions from the learning records (dry run by default)

# Data
augur fetch AAPL · augur sentiment AAPL · augur insider AAPL · augur doctor
augur earnings --days 30 · augur earnings --backfill

# Monitoring and services
augur watchlist add AAPL · augur watchlist show · augur watchlist watch AAPL NVDA --interval 60
augur cron run · augur cron start
augur serve [--port 8000] · augur mcp-server · augur skill profiles · augur skill compat
```

`augur --help` lists all 39 top-level commands (v15 adds `timemachine`; 38 on a pip install, which hides `augur update`). Since v12.2 related commands are grouped (`watchlist` / `cron` / `report` / `records` / `eval` / `skill`). The old flat names (such as `watchlist-add`, `research-report`, `ic-report`, `ledger`) still work in v15 and print a deprecation line with the new spelling on stderr. `augur report AAPL` is the same as `augur report run AAPL`. v15.1 adds `records thesis|questions|guidance` and `records decisions record` as subcommands; the top-level count stays 39.

<img src="docs/images/screenshots/v15/cli-help.png" alt="augur --help" width="100%">

</details>

<details>
<summary><b>Exit codes</b></summary>

| Code | Meaning |
|---|---|
| 0 | OK |
| 1 | Error: invalid argument, named target not found (for example no saved run), missing dependency |
| 2 | Usage error (click) |
| 3 | No data / nothing to conclude: no market data, no applicable masters, `augur batch` with no data at all, no comparable thesis, and so on |

With `--json`, stdout is still parseable JSON and carries `consensus_withheld`. See [docs/NO_DATA.md](docs/NO_DATA.md).

</details>

<details>
<summary><b>Upgrading from v15.0 to v15.1</b></summary>

Default scores do not change. Changes to watch for (the full migration table is in the [CHANGELOG](CHANGELOG.md)):

| Change | Impact and what to do |
|---|---|
| WebSocket `/ws/*` checks `Origin` | **Reverse-proxy users**: `proxy_set_header Host $http_host;` in both nginx `location /` and `location /ws/` ([docs/self-hosted-guide.md](docs/self-hosted-guide.md)), or live analysis and workspace sync are refused |
| Settings GETs no longer return tokens, webhooks or API keys | They return `{"set": true, "last4": …}`; scripts read `<data dir>/notifications.yaml` or `/api/config/export?include_secrets=1`; writes merge |
| `AUGUR_CORS_ORIGINS=""` | Now means no cross-origin access at all; unset the variable for the default (local origins) |
| Time machine: A-share / HK stocks get a technical half panel; abstaining masters have `signal: "abstain"` | Key on `coverage`; treat `"abstain"` as no vote |
| Time machine: non-US listings and indices do not use the US regime; `^HSI` benchmark is 2800.HK | `regime` is `null`, `regime_not_applied` is `true`; no score changes |
| Companies filing their 10-K in another currency (e.g. Imperial Oil, CAD) | Amounts and per-share fields use the provider's FX-converted values, so their scores change; USD filers are unchanged |
| Runs record claim ids | `records citations report` / `comments add claim` check the id; runs saved before v15.1 are still accepted |

</details>

<details>
<summary><b>Upgrading from v14.5 to v15.0</b></summary>

A major release: **default scores change**. New command `augur timemachine`; changes to watch for (the full migration table is in the [CHANGELOG](CHANGELOG.md)):

| Change | Impact and what to do |
|---|---|
| The signal follows the consensus score (≥ 7 bullish, ≤ 4 bearish); industry weights count once | Default scores and signals change (KO 7.12 bullish → 6.45 neutral, 600519.SS 7.38 bullish → 6.96 neutral, 0700.HK 7.39 → 7.13); re-run before comparing with saved scores |
| "Kelly size" renamed "position size", 1% floor removed | Read `position_pct` / `position_fraction`; `kelly_pct`, `kelly_fraction`, `withheld_kelly_text` are deprecated aliases, removed in v16 |
| One `analyze --json` envelope | Now `{ticker, lang, asset_type, data_source, consensus_withheld, agents}`; read masters from `.agents`. `consensus --json` always has `consensus_withheld` |
| `POST /api/batch/analyze` now analyses | For the old fetch-only behaviour use `POST /api/batch/fetch`; `augur batch` runs the consensus and exits 3 if no ticker had data |
| Uniform exit codes | 3 = no data / nothing to conclude, 1 = error (including a named target that does not exist) |
| Backtest API drops the `win_rate` alias and `strategy=`; `MarketContext` drops `bb_*` and `stoch_d` | Read `metrics.avg_master_hit_rate`; use `rule=` |
| DCF defaults to FCFE; `--net-debt` only with `--method fcff` | Fair values change (AAPL example: $122.47 → $125.07); for the old basis use `--method fcff` with an unlevered FCF |
| `augur portfolio --weights` means current holdings; `--days` removed | Drop `--days` from scripts |
| `/api/optimize` aligns by date and drops tickers without data | `tickers` lists only optimised tickers; new `requested_tickers`, `no_data`, `common_days`; fewer than 20 common days gives 422 |
| Sentiment: `overall_score` is `null` without data; `x_score` removed | Handle `null`; use `--demo` for mock data |
| Stooq retired | Nothing to do (its endpoint already returned 404) |
| filing-delta / change ledger label annual filings `FY<year>`; risk-review severity recalibrated | Entry ids and severities change; re-run stored results |
| IC uses score − 5; old IC / OOS files are stale; the shipped `rolling_ic.json` is removed | Regenerate with `augur eval` if you need them |

</details>

<details>
<summary><b>Older upgrade notes (v13 → v14.5)</b></summary>

### From v14.4 to v14.5

Commands are used the same way; `augur portfolio` gains `--capital`. Changes to note:

| Change | Impact and what to do |
|---|---|
| No data, no verdict, **exit code 3** | `analyze` / `consensus` / `report` / `fetch` / `committee` show `WITHHELD (no data)` and exit with 3 when every provider fails or only a quote is available; scripts that only check zero / non-zero should handle 3 separately. The APIs add `consensus_withheld`, `withheld_code`, `withheld_reason`, `data_error`, and `data_source` is the real provider (`none` when nothing served data). See [docs/NO_DATA.md](docs/NO_DATA.md) |
| Backtest P&L runs to the latest day | Every ticker's P&L figures change, including with the default `majority`; the IC window is unchanged. The API adds `ic_window`, `pnl_window`, `metrics.avg_master_hit_rate`; `win_rate` is a deprecated alias and `strategy=` is accepted but ignored; A-shares and Hong Kong annualise on 242 / 247 days |
| Consensus sorted by master id; Dalio reads a real %K; several masters' findings rewritten | Some consensus scores, the order of findings and Dalio's scores differ from v14.4; keep this in mind if you compare against saved scores |
| Ticker normalisation | `600519` is recorded as `600519.SS`, `00700.HK` as `0700.HK`; history and learning use the normalised ticker |
| Example YAML personas moved to `personas/examples/` | If you relied on the shipped `personas/custom/da-yu.yaml` / `thiel.yaml`, they no longer load automatically; when copying one back into `personas/custom/`, give it an `agent_id` that does not clash with a built-in master |
| Loopback clients are not rate-limited on `/api` | Requests through a reverse proxy are still limited; set `AUGUR_RATE_LIMIT_LOOPBACK=1` to limit local clients too |
| `risk-review` whole-word categories and two-year alignment | About 18% of risk category labels change; JSON gains `segmentation_mode` and related fields; rerun scripts that stored old results |

### From v14.3 to v14.4

Commands are used the same way; `augur backtest` gains `--rule`. Changes to note:

| Change | Impact and what to do |
|---|---|
| The default backtest rule is unchanged | `majority` gives the same numbers as v14.3; results differ only with `--rule` |
| The CLI backtest no longer prints a separate `Consensus IC (20d):` line | The IC summary above it states the consensus IC; scripts that read that line should use `--json` |
| The `summary` of `/api/backtest/run` follows the language | English with `?lang=en`, the English UI cookie or `AUGUR_LANG=en`; the response gains `lang` and `metrics.avg_position`; `pnl` gains `rule` and, when a predecessor entity is used, `sec_entity` |
| `risk-review` reads risk headings from the filing's styling | Risk counts change again (e.g. MSFT 21 → 26, JPM 61 → 43); re-run scripts that stored old results |
| XOM resolves to its predecessor SEC entity | XOM has fundamentals, replays and risk-review again, and the output names the filer |

### From v14.2 to v14.3

Commands are used the same way; `augur backtest` only gains options. Changes to note:

| Change | Impact and what to do |
|---|---|
| Backtest return, drawdown and Sharpe are measured by simulated trading | `metrics` on the backtest page and `/api/backtest/run` is no longer `null` (only with no signals at all); the full result is in `pnl`, as fractions |
| Abstaining masters no longer leave neutral 5.0 backtest records | Record counts, IC and `augur eval` inputs change for ETFs and masters that often abstain; re-run before comparing with old numbers |
| Dayu's daily-move thresholds read a fraction (2% / 5% / 10% / 20%) | Dayu's score changes on days that move more than 2%, so the live consensus can shift slightly |
| `risk-review` locates Item 1A anew | Risk counts for NVDA, MSFT, JPM and others differ from before; re-run scripts that stored old results |
| Bot text can be English | Still Chinese by default; `AUGUR_<BOT>_LANG=en` switches only the bot's own text, in webhook / cron mode the masters' analysis follows `AUGUR_LANG`; set `AUGUR_LANG=en` for all English |
| The dashboard writes the `augur_lang` cookie | After switching the UI language, server-rendered text follows after one reload |

### From v14.1 to v14.2

Commands are used the same way, and without `--lang` / `AUGUR_LANG` the analysis text is unchanged. Changes to note:

| Change | Impact and what to do |
|---|---|
| `change_pct` is filled on live data (a fraction, was always 0) | Dayu's data coverage on live runs rises from 0.7 to 1.0, so it weighs a little more in the live consensus; `augur watchlist watch` shows the real daily move |
| `risk-review` pairs reworded risks | `unchanged_risks` now counts only risks with ≥ 0.95 text similarity; reworded ones are in the new `modified_risks` |
| ETF premium history and total returns | ETF profile `source` can be `yfinance+sina+eastmoney`; an A-share ETF fetch makes up to 3 Eastmoney requests (cached 6 h), a US / HK fund fetch one more Yahoo request |
| Pre-v14 ETF learning records | Optional: `augur records prune-funds` shows what it would remove; stop the dashboard and cron, then add `--apply` (it backs the files up first) |

### From v14.0 to v14.1

Commands are used the same way. Changes to note:

| Change | Impact and what to do |
|---|---|
| ETFs get a real fund consensus | Most ETFs now have a signal and score (no position size); scripts that parse the output should not assume WITHHELD. Watchlist monitoring and `augur cron` alerts can fire on ETFs; a withheld consensus never alerts |
| ATR uses the true range, thresholds recalibrated | Munger (>3% → >5.75%) and Dalio (<2 / >5 → <3.75 / >9.25) scores change for individual tickers; overall trigger rates stay the same. See the [ATR recalibration note](docs/research/ATR_RECALIBRATION_2026-11.md) (Chinese) |
| Backtests use the production technical fields | Backtest and regime-IC numbers differ from earlier versions; re-run your baseline if you compare across versions |
| After-close predictions enter at the next session's close | Affects newly written learning records only |

### From v13 to v14

Commands are used the same way, but some scores and outputs change:

| Change | Impact and what to do |
|---|---|
| RSI uses Wilder smoothing | Scores change for arps, dalio, marks, munger, soros, serenity, dayu and the custom `da-yu.yaml`, most visibly for tickers with RSI near 30 / 70. Keep this in mind if you compare against saved v13 scores |
| Dayu's volatility rule now fires | Change in the position-risk factor versus v13: 20-day volatility below 15% unchanged, 15–25% −1, 25–40% −2, 40–60% −3, above 60% −4; the factor is 20% of Dayu's score |
| Amounts for non-USD listings are in USD | Hong Kong and A-share listings, and anything whose financials are not in USD (such as some ADRs): `market_cap`, `fcf`, `revenue` and the like are USD billions; price stays in the trading currency. Mind the units if your code reads `MarketContext` |
| Communication Services counts as tech | Thiel and the consensus engine's sector weighting change for GOOGL, META, Tencent and similar |
| A neutral consensus sizes at 0 | `analyze` used to show small sizes such as 0.6% |
| ETFs no longer get an 18-master consensus | You get the ETF overview, the health checklist and the applicable masters' readings; in v14.0 the consensus is WITHHELD (since v14.1, 4 applicable masters give a fund consensus). Fund `pe` / `pb` are 0; look-through values are in the `etf` dict. Do not reuse results from analyzing ETFs as stocks |
| `--json` progress goes to stderr | stdout carries JSON only. Scripts that parse progress text from stdout should read stderr |
| `[llm]` no longer installs `anthropic`; MCP `augur_configure` deprecated | Nothing in the code used them. Install `anthropic` yourself if your own code needs it |
| Dashboard backtest API returns `null` for return, drawdown, Sharpe | They used to be derived from the hit rate, not measured |

The learning data schema stays at 2 and is not reset. Pending predictions recorded under the old RSI resolve as usual. Learning records written while analyzing ETFs before v14 remain in place and add a little noise to the affected masters' accuracy; since v14.2 `augur records prune-funds` removes them.

### From older versions

Apply each version's migration in turn. The main points:

- **v13**: requires Python 3.10+; five modules with no product entry point moved to `augur.experimental.<same name>` (for example `augur.accounting` → `augur.experimental.accounting`); the re-export modules `augur.coordinator`, `augur.skill_spec` and `augur.mcp_entry` are gone.
- **v12**: the learned-weights file moved to schema 2, and outcomes recorded by v11 are discarded on first load (pending predictions are kept); commands are grouped, and the old flat names still work.
- **v11**: see [docs/RELEASE_NOTES_v11.md](docs/RELEASE_NOTES_v11.md), covering `Optional` ownership fields, dynamic weights off by default, binding to `127.0.0.1` by default and more.

Full details for every version are in [CHANGELOG.md](CHANGELOG.md).

</details>

<details>
<summary><b>More v14.x feature notes</b></summary>

Other changes in v14.5:

- **Backtest P&L runs to the latest day**: to leave room for 60-day forward returns, v14.4 cut the whole replay 60 trading days before the latest bar, so the money simulation stopped about three months ago. Now the IC window is unchanged and the P&L window takes the latest `--days` signals through the latest day; both windows are printed; `--days` counts trading days; annualisation is per market (US 252, A-shares 242, Hong Kong 247). **So every backtest P&L figure has changed**; the new figures are in [Backtests](#-backtests-the-honest-numbers) below. The backtest page shows the latest 50 signals, the "Win Rate" card is now "Avg. master hit rate" (it always was the masters' average hit rate), and the sizing dropdown that changed nothing is gone.
- **The masters only say what is true**: Dalio's stochastic %K was a constant placeholder 50 that he printed and scored; it is now a fast %K(14) from the price bars, N/A when it cannot be computed. ARPS lists only the momentum conditions that hold; Aschenbrenner and Serenity need sector evidence for AGI / AI claims, and a non-AI sector takes the low-fit path (coverage 0.25); Thiel, Zhang Lei, Dan Bin, Duan Yongping (FCF with its unit), Marks (PE 25 labelled as a fixed reference) and Lynch no longer claim what their conditions don't imply. The v14.4 pre-registered study was computed with the placeholder %K; it is not rerun and carries a note.
- **Reproducible consensus**: results are sorted by master id before aggregation, so the same input always gives the same score (it could flip between 6.3 and 6.4); some scores and the order of findings differ from v14.4.
- **Ticker spelling**: bare 6-digit A-share / exchange-fund codes get a suffix (`600519` → `600519.SS`, `159915` → `159915.SZ`); Hong Kong `00700.HK` and `700.HK` → `0700.HK`.
- **`augur risk-review` aligns the two years**: when the two 10-Ks are split differently, both are re-split with the paragraph rule so risks are not reported as modified only because they were cut differently; if the re-split leaves one year with under half the other's count, each keeps its own split and the output says so. None of the 32 live filings probed mixed styles; the evidence is a simulation. Category keywords match whole words; about 18% of labels change.
- **Dashboard**: one source for the UI language (cookie > localStorage > browser language), and the sidebar button toggles zh ⇄ en; the stock page is fully localized; local use is no longer rate-limited on `/api` (`AUGUR_RATE_LIMIT_LOOPBACK=1` restores it); the theme button no longer covers the navigation; Chinese API responses use Chinese master names and reasoning.
- **CLI**: no more yfinance pandas warnings; `augur portfolio` shows n/a for funds and states the assumed $100,000 (`--capital` changes it); the shipped example YAML personas moved to `personas/examples/` (not auto-loaded), so `augur list-personas` no longer ends with a "not loaded" note.

Also in v14.4:

- **English UI complete**: the create-persona and Hermes setup pages are English too, and tests keep all 26 dashboard pages free of Chinese in English; the `summary` of `/api/backtest/run` follows the language.
- **`augur risk-review` reads the filing's styling**: risk headings come from the 10-K's bold / italic / underline runs, with plain paragraphs as the fallback. Risks in the latest 10-K: AAPL 29 → 28, MSFT 21 → 26, NVDA 31 → 24, JPM 61 → 43, KO 41 → 42, GOOGL 2 → 28.
- **Predecessor SEC entities**: XOM's ticker now maps to a new holding company with no 10-K; its predecessor (Exxon Mobil Corp, CIK 34088) is found and named in the output, so XOM has fundamentals, replays and a risk review again (20 risks, 9 modified). See section 11 of [data sources](docs/en/data-sources.md).
- SEC JSON is downloaded compressed (AAPL companyfacts 3.86 MB → 0.28 MB); the CLI backtest prints the consensus IC once.

### The masters' analysis in English (v14.2)

- `augur --lang en <command>` or `AUGUR_LANG=en` switches the analysis text to English: the findings, reasoning and risks of all 18 masters (fund readings included), the consensus and abstention notes, the ETF health check, the `augur report` Markdown report and the philosophy tags in JSON metadata. The masters with Chinese names appear as Dan Bin, Li Lu, Duan Yongping, Zhang Lei and Dayu (BTCdayu).
- The MCP tools `augur_analyze`, `augur_consensus`, `augur_debate` and `augur_committee` take `lang`; the dashboard sends its UI language (Japanese and Korean fall back to English). Without either setting the output is Chinese, byte for byte as in v14.1.
- v14.3 adds the masters' chat personas and system prompts, the chat bots' own text (`AUGUR_<BOT>_LANG`), the chat model prompts, and the dashboard's live channels and pages. v14.4 completes the create-persona and Hermes setup pages, so all 26 dashboard pages are English. Still Chinese: the bots' Chinese command aliases, the Hermes persona prompts and the API docs summaries. How it works and how to add a language: [docs/I18N.md](docs/I18N.md) (Chinese).

### Correctness fixes

- **RSI uses Wilder smoothing** (matches TA-Lib); before, it looked only at the last 14 changes. Scores change for the masters that read RSI (arps, dalio, marks, munger, soros, serenity, dayu and the example `da-yu.yaml`, in `personas/examples/` since v14.5).
- **Amounts for non-USD listings are in US dollars**: market cap, FCF, revenue and so on are converted at the exchange rate. Tencent (0700.HK) used to read as a $3,097.6B company and now reads as about $397.5B. If no rate is available nothing is converted and the output names the local currency.
- **Master rules**: Dayu's volatility rule had a unit error and never fired; Thiel and the consensus engine's sector weighting now count Communication Services (GOOGL, META, Tencent) as tech; a neutral consensus sizes the position at 0.
- **Output**: with `--json`, stdout carries only JSON and progress goes to stderr; the dashboard fear/greed gauge is recalibrated (VIX 28 reads as Fear); the backtest page no longer derives return, drawdown and Sharpe from the hit rate and shows them as not measured (since v14.3 they are measured by simulated trading, see above).

This README also gained a [How Augur uses LLMs](#-how-augur-uses-llms) section; the `[llm]` extra no longer installs the unused `anthropic` package; and the MCP tool `augur_configure` is deprecated. Full list in the [CHANGELOG](CHANGELOG.md); upgrade impact under [Reference](#-reference).

</details>

<details>
<summary><b>Feature maturity and known limits</b></summary>

Labelled honestly, so that "there is code for it" is not mistaken for "it works".

| Status | Scope |
|---|---|
| Stable | Analysis and consensus by the 18 masters, the command-line research flow listed above, the main dashboard pages, the MCP server, RunBundles and export, the data-source chain (yfinance, with SEC EDGAR overriding US filing fields) |
| Usable, with clear limits | ETF analysis: 4 masters give fund readings; the fund consensus is equal-weighted, with no position size and no learning record; A-share ETFs have NAV, premium/discount and its ~58-session history but no AUM, expense ratio or holdings; US / HK ETFs have total returns but no NAV history; no tracking error.<br>`augur backtest` money metrics: the default `majority` rule is an equal-weight majority of the 18 masters' signals, not the live consensus signal (which follows the consensus score; over 365 MSFT days they differ on 43.6% of days), and the strategy is often flat (5 of the 6 tickers above were in the market on under 35% of days); the replay uses today's sector classification, not the one at the time; `--rule` offers three fractional-position rules, and in the pre-registered v14.4 study none of the four beat buy-and-hold out of sample (a measurement, not a trading signal); stocks are covered only with SEC annual reports, ETFs are replayed on technicals only; costs are a flat bps charge; annualisation is per market (US 252, A-shares 242, Hong Kong 247; the Hong Kong figure is not yet checked against the exchange calendar); the P&L window runs to the latest day, the IC window ends 60 trading days before the latest bar.<br>English (`--lang en`): all 27 dashboard pages (including the v15 time machine) are English; the bots' Chinese command aliases, the Hermes persona prompts and the API docs summaries are still Chinese; the dashboard is complete in Japanese and Korean (v15.1), while server-supplied names (markets, sectors, providers) and CLI output stay Chinese or English.<br>Built-in skills (4): only the built-in manifests run; the debt covenant review uses reference thresholds, not the terms of a credit agreement.<br>Disagreement map: derived from each master's per-dimension scores with evidence citations; the dimension-to-metric mapping is a fixed table.<br>`augur risk-review`: text-similarity matching; risk headings are read from the 10-K's bold / italic / underline styling (plain paragraphs as the fallback); when the two years are split differently they are re-aligned with the paragraph rule (v14.5; not yet seen in a live filing, the evidence is a simulation); since v15 it finds Risk Factors without an Item 1A heading (INTC, MCD, GE, C) and the interface text is localized, while the risks themselves stay in the filing's English; INTC's font- / colour-styled headings still give some splitting noise.<br>No data: when every provider fails or only a quote is available there is no consensus and the exit code is 3 (v14.5); since v15 values a provider did not return print `n/a` in fetch, MCP and report tables instead of `$0.0B` or `PE 0.0`, and the never-computed `stoch_d` is removed.<br>Time machine (v15): the full panel needs SEC annual reports (US stocks); A-share and HK stocks get only a technical half panel (v15.1; the 14 company masters abstain) and other non-US listings price and after-returns only; the sector is today's classification; the first US lookup takes about 6.5 s (median), more than 8 s on a slow network; no hit rate or IC.<br>`augur eval`: single-ticker time-series IC with overlapping forward returns, so significance is optimistic; a screen only.<br>`augur guidance`: needs `AUGUR_EDGAR_GUIDANCE_EXTRACTION=1` and calls a paid LLM.<br>PDF export: needs `[export]`. |
| Experimental (off by default) | Rolling-IC dynamic weights (`AUGUR_FORCE_RIC=1`) and learned weights (`AUGUR_FORCE_LEARNED=1`). Neither has passed pre-registered out-of-sample validation; since v15 no rolling-IC file ships (the old one used a stale sign mapping and was removed), so you have to generate one |
| Code only, no entry point | Accounting quality, capital allocation, the debate engine (the dashboard `/debate` uses a different implementation), relative valuation and portfolio risk under `augur.experimental`. They have unit tests, but no CLI, dashboard or MCP path calls them; usable as a library, not product features |
| Not measured yet | Token usage in run records (only timing is recorded) |

</details>

---

## 🔒 Data & Privacy

- All state lives in a local data directory (`~/.augur` by default, change it with `AUGUR_DATA_DIR`). No telemetry; single-user by default with no sign-up (multi-user mode with `AUGUR_MULTI_USER=1`).
- Network requests Augur makes: quotes, fundamentals and FX rates (yfinance, SEC EDGAR); A-share ETF NAV (Sina quotes, `hq.sinajs.cn`) and NAV history (Eastmoney, `api.fund.eastmoney.com`); optional LLM calls (only when you set `OPENAI_API_KEY` and use chat or guidance extraction); the dashboard loads Chart.js from the jsDelivr CDN.
- The dashboard listens on localhost only by default. Set `AUGUR_API_TOKEN` before exposing it; see [docs/self-hosted-guide.md](docs/self-hosted-guide.md).

Main environment variables:

| Variable | Purpose |
|---|---|
| `AUGUR_DATA_DIR` | Data directory |
| `AUGUR_EDGAR_CONTACT_EMAIL` | Contact email SEC EDGAR requires (a placeholder with a warning if unset) |
| `AUGUR_API_TOKEN` / `AUGUR_MULTI_USER` | Dashboard `/api/*` authentication |
| `AUGUR_CORS_ORIGINS` | Allowed CORS origins |
| `AUGUR_FORCE_RIC` / `AUGUR_FORCE_LEARNED` | Turn on the experimental dynamic weights |
| `AUGUR_LANG` | Language of the masters' analysis text: `zh` (default) or `en`; `augur --lang` overrides it |
| `AUGUR_<BOT>_LANG` | Language of one bot's own text (`AUGUR_TELEGRAM_LANG`, `AUGUR_SLACK_LANG`, `AUGUR_LARK_LANG`, `AUGUR_WECHAT_LANG`, `AUGUR_WECOM_LANG`); falls back to `AUGUR_LANG`, then Chinese |
| `AUGUR_SKIP_MACRO_FETCH` | Skip the VIX / SPY macro fetch (offline or CI) |
| `AUGUR_EDGAR_GUIDANCE_EXTRACTION` | Enable LLM-based guidance extraction (paid; uses the OpenAI-compatible endpoint below) |
| `OPENAI_API_KEY` / `OPENAI_BASE_URL` | Optional: OpenAI-compatible endpoint for master chat and guidance extraction (needs `[llm]`; OpenAI's own API if no URL is set) |
| `AUGUR_CHAT_MODEL` / `AUGUR_CHAT_MAXTOK` | Optional: chat model name (default `gpt-4o`) and max output tokens (default 1024) |

---

## 🔧 Development

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev,data,mcp]" "ruff>=0.16,<0.17" build

make verify     # full tests + ruff + build wheel / sdist and print sha256
make lint       # ruff (rule set pinned to E4/E7/E9/F)
make test-wheel # install the built artifacts in a fresh venv and smoke-test them
```

- Tests use their own temporary `AUGUR_DATA_DIR`, never write to your `~/.augur`, and all pass with no network.
- CI: `Tests` runs the full suite on Python 3.10 / 3.11 / 3.12; `Hermetic Smoke` installs from the wheel and the sdist separately and runs ruff, pip-audit and the README commands listed above.
- See [CONTRIBUTING.md](CONTRIBUTING.md) for how to contribute.

---

## 📚 Docs

| Document | Contents |
|---|---|
| [docs/ROADMAP.md](docs/ROADMAP.md) | Roadmap: current phase, verification for each step, candidates and open decisions after v14 (Chinese) |
| [docs/en/RELEASE_NOTES.md](docs/en/RELEASE_NOTES.md) | User-facing release notes |
| [CHANGELOG.md](CHANGELOG.md) | Full changes for every version |
| [docs/en/data-sources.md](docs/en/data-sources.md) | Data sources and where each field comes from |
| [docs/I18N.md](docs/I18N.md) | How the analysis text is translated and how to add a language (Chinese) |
| [docs/en/TIME_MACHINE.md](docs/en/TIME_MACHINE.md) | v15 time machine: usage, basis, JSON, known limits |
| [docs/NO_DATA.md](docs/NO_DATA.md) | v14.5 no data, no verdict: the rules, exit code 3, API fields, ticker normalisation (Chinese) |
| [docs/research/SIGNAL_STUDY_2026-12.md](docs/research/SIGNAL_STUDY_2026-12.md) | The pre-registered v14.4 study: can the masters' readings become positions? Protocol, results and limits (Chinese) |
| [docs/schema-reference.md](docs/schema-reference.md) | EvidenceItem / Claim / StepResult / RunBundle / SkillSpec |
| [docs/api-reference-v11.md](docs/api-reference-v11.md) | Python API / REST / MCP |
| [docs/examples.md](docs/examples.md) | Worked examples |
| [docs/self-hosted-guide.md](docs/self-hosted-guide.md) | Docker / systemd / reverse proxy / auth |
| [docs/SECURITY.md](docs/SECURITY.md) | Security: the v15.0.1 fixes and the v15.1 follow-ups (`/ws` checks Origin; a reverse proxy must pass `Host $http_host` in both locations), who should act, migration (Chinese; Japanese and Korean translations in docs/ja, docs/ko) |
| [docs/en/RESEARCH_LOOP.md](docs/en/RESEARCH_LOOP.md) | The research loop from the CLI alone: theses, questions, guidance, decisions, claim ids (v15.1) |
| [docs/reviews/](docs/reviews/) | Project review records |
| [docs/INDEX.md](docs/INDEX.md) | Index of all docs |

---

## 📝 Changelog

<details open>
<summary><strong>v15.1.0 — The time machine covers A-shares and Hong Kong (technical half panel) (current)</strong></summary>

- **Time machine for A-shares and Hong Kong**: the 4 technical masters vote, the 14 company masters abstain ("no point-in-time filings"); no US VIX/SPY regime for non-US listings; `^HSI` benchmarked against 2800.HK; `--strip --benchmark`.
- **Research loop from the CLI**: `augur records thesis|questions|guidance`, `records decisions record`; runs record claim ids.
- **Security follow-ups**: `/ws` checks Origin (**reverse proxy: `proxy_set_header Host $http_host;` in both locations**); settings GETs no longer return secrets; the old notifications file migrates.
- Dashboard complete in Japanese and Korean; non-USD 10-K amounts no longer used as USD; first US lookup median 7.5 → 6.45 s. Default scores bit-identical to v15.0.1. Details: [CHANGELOG](CHANGELOG.md).

</details>

<details>
<summary><strong>v15.0.1 — Security fixes, and the numbers made consistent</strong></summary>

- **Security**: stored XSS on `/thesis` and `/compare` fixed; CORS allows only local origins by default; writes from other websites are refused; bot tokens moved to the data dir (delete the old `src/config/notifications.yaml`). If you ever exposed the server, read [docs/SECURITY.md](docs/SECURITY.md).
- Scores round the same way everywhere and a shown consensus score never contradicts its signal; the report page shows the report's grade; free cash flow comes from the latest 10-K (operating cash flow − capex); the Valuation Lab defaults to FCFE.
- `augur timemachine --strip`, faster fund cold start, indices called indices, MCP checks every manual metric, the wheel ships the files the consensus needs; Japanese and Korean docs and a Korean README.

</details>

<details>
<summary><strong>v15.0.0 — Time machine: go back to a past day with today's rules</strong></summary>

- Time machine: `augur timemachine`, MCP `augur_timemachine`, `GET /api/timemachine/{ticker}`, dashboard `/timemachine`; only data known that day, the fields not visible, and the returns 1/3/6/12 months later.
- Default scores change: the signal follows the consensus score, industry weights count once, "Kelly size" becomes "position size" (0 or about 14–20%), a crypto path, IC on score − 5.
- Exact optimizer, DCF defaults to FCFE, risk-review location and severity, replay with a sector and pre-2018 revenue, index and crypto replay; `analyze --json` envelope, `/api/batch/analyze`, uniform exit codes, Stooq retired.
- Signal study erratum done: no rule passes; the default stays `majority`.

</details>

<details>
<summary><strong>v14.5.0 — When augur can't get data, it says so instead of giving a confident verdict</strong></summary>

- When every provider fails or only a quote is available, the consensus reads `WITHHELD (no data)`, the CLI exits with status 3, the APIs return `consensus_withheld` / `withheld_code` / the real `data_source`, and the dashboard shows a red banner; nothing is written to learning and failed fetches are not cached.
- Backtest P&L runs to the latest day (the IC window is unchanged), `--days` counts trading days, annualisation is per market; the backtest page shows the latest 50 signals and an "Avg. master hit rate" card, and the sizing dropdown is gone.
- The masters' findings state only true conditions (Dalio reads a real %K, and more); the consensus is reproducible (sorted by master id); A-share / Hong Kong tickers are normalised.
- `risk-review` aligns the two years' splits and matches categories as whole words; one UI language source, a fully localized stock page and no loopback rate limit on the dashboard; example YAMLs moved to `personas/examples/`.

</details>

<details>
<summary><strong>v14.4.0 — A pre-registered test of the masters' signals</strong></summary>

- A pre-registered study tested four ways of turning the masters' readings into positions on 36 US equities out of sample (2024-01-03 to 2026-09-01): none passed, every Sharpe difference against buy-and-hold is negative as a point estimate, and the default stays `majority`. Use the masters as a research lens, not a trading signal.
- `augur backtest --rule` (CLI, API, dashboard): `majority` (default, unchanged), `mean_score`, `net_vote`, `agreement`.
- English for the create-persona and Hermes setup pages (all 26 pages); the backtest API summary follows the language.
- `risk-review` reads risk headings from the filing's styling; predecessor SEC entities (XOM); EDGAR JSON compressed.

</details>

<details>
<summary><strong>v14.3.0 — Backtests measure money, Dayu units, risk-review Item 1A, English for the rest</strong></summary>

- Backtests trade the replayed consensus (filled at the next open, cost per turnover) and compare return, drawdown and Sharpe with buy-and-hold; new options `--cost-bps`, `--bearish`, `--risk-free`, `--agents`, `--json`; an equity curve on the dashboard backtest page. With the default rule, following the consensus lost to buy-and-hold on every ticker tried.
- ETFs are replayed on technicals only (the live fund consensus rule); stocks with no SEC annual report return `no_signals` at once; abstaining masters leave no 5.0 records.
- Dayu's daily-move unit fixed; `risk-review` finds Item 1A for NVDA, MSFT and JPM, and SEC downloads are compressed.
- English for the masters' chat personas, chat prompts, dashboard pages and live channels, and the bots' text (`AUGUR_<BOT>_LANG`).

</details>

<details>
<summary><strong>v14.2.0 — The masters' analysis in English, ETF premium history, risk-review rewording</strong></summary>

- English output: `augur --lang en`, `AUGUR_LANG=en`, MCP `lang` and the dashboard UI language switch the 18 masters' analysis, the consensus notes, ETF findings and `augur report` to English; Chinese stays the default, unchanged.
- ETFs: A-share premium/discount history and a persistent-premium check; total returns for US / HK funds.
- `augur risk-review` lists reworded risks as modified; `augur records prune-funds`; live `change_pct`; 52-week and 200-day fields in backtest replays; VIX / regime on the market context.

</details>

<details>
<summary><strong>v14.1.0 — A real ETF fund consensus, no placeholder 5.0, true-range ATR</strong></summary>

- Fund consensus: Marks, Soros and ARPS join Dalio, so 4 masters read ETFs and form a "fund consensus" without position sizing; with technicals missing there is still no consensus, and abstentions are split by reason.
- A withheld consensus shows as WITHHELD everywhere (dashboard, `augur cron`, `augur watchlist watch`, chat bots, skills, MCP), never as 5.0, and no longer triggers alerts.
- True-range ATR with recalibrated Munger / Dalio thresholds; backtest contexts match production; after-close predictions enter at the next session's close; dividend-yield units fixed.

</details>

<details>
<summary><strong>v14.0.0 — ETF-native analysis, correctness fixes, a clear account of the LLM's role</strong></summary>

- ETF-native analysis: recognizes ETFs and shows AUM, expense ratio, NAV (with the real NAV date for A-shares), premium/discount aligned to the NAV date, top-10 weight and a health checklist; masters whose rules do not apply abstain, and with fewer than 3 applicable there is no consensus, no position size and no learning record.
- Correctness: Wilder RSI, non-USD amounts converted to USD, Dayu's volatility units, Communication Services counted as tech, zero size for a neutral consensus, JSON-only `--json` output, recalibrated fear/greed gauge.
- The LLM's role: new [How Augur uses LLMs](#-how-augur-uses-llms) section; `augur_configure` deprecated; `[llm]` no longer installs `anthropic`.

</details>

<details>
<summary><strong>Earlier versions</strong></summary>

- v13.0.0: `augur earnings --backfill` fills earnings dates from SEC 8-K; Python 3.10+; smaller public API.
- v12.2.0: grouped commands (`augur --help` went from 47 entries to 38); grouped dashboard sidebar with the earnings pages linked.
- v12.1.0: `augur cycle`, `augur scorecard`, `augur thesis-delta`.
- v12.0.0: each learning prediction resolves on its own date; the earnings queue and dossier use the real watchlist and saved runs; includes the v11.0.0 work, which was never released on its own.
- v11.0.0-rc1: research foundation (EvidenceItem, RunBundle, SkillSpec), Thesis Journal, disagreement map, Valuation Lab.
- v10.15.0 and earlier: SEC EDGAR fundamentals, `augur doctor`, terminal UI, committees, Hermes Agent integration.

Full history in [CHANGELOG.md](CHANGELOG.md).

</details>

---

<div align="center">

MIT License · by [BruceLanLan](https://github.com/BruceLanLan) (X: [@BruceBlue](https://x.com/BruceBlue))

*For research and education only. Not investment advice.*

</div>
