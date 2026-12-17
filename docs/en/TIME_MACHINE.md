# Time machine (v15; A-share / HK technical half panel in v15.1)

`augur timemachine` goes back to a past day D. Using only data that was public on D (daily bars
up to D and the latest 10-K filed on or before D), it runs **today's** 18 persona rules and
**today's** consensus engine, then shows what actually happened 1, 3, 6 and 12 months later.

It answers "how would today's rules read the data known on D", **not** what augur said at the
time. A single example says nothing about whether the rules work, so there is no hit rate, IC or
"called it" verdict.

## Usage

```
augur timemachine MSFT --date 2024-12-02
augur timemachine MSFT --date 2024-12-02 --compare 2025-12-01
augur timemachine SPY --date 2025-06-02 --json
augur timemachine 600519.SS --date 2025-06-03 --lang en
augur timemachine AAPL --date 2024-12-02 --benchmark QQQ
augur timemachine AAPL --date 2024-01-02 --compare 2025-01-02 --strip
```

| Option | Meaning |
|---|---|
| `--date YYYY-MM-DD` | The day to replay. A non-trading day uses the last trading day before it; the output gives both `requested_date` and `as_of` |
| `--compare YYYY-MM-DD` | A second day. Default: "today (point-in-time basis)", the latest bar read through the same replay pipeline, **not** the live `augur analyze` result |
| `--benchmark` | Benchmark ticker; defaults below. With `--strip` (v15.1) its split-adjusted closes over the same range are listed next to the price (JSON `benchmark`, `benchmark_prices`, `benchmark_error` when unavailable; REST `?benchmark=`); no excess return is computed |
| `--strip` | (v15.0.1) Consensus over time: `--date` and the first trading day of each later month up to `--compare` (default: the latest close), same as `GET /api/timemachine/{ticker}/strip`; exit code 3 when there is no usable price history |
| `--json` | The `augur.timemachine/1` JSON (`augur.timemachine.strip/1` with `--strip`) |
| `--lang zh\|en` | Output language; `augur --lang en timemachine ...` and `AUGUR_LANG` work too |

Exit codes: 0 shown (including "withheld: price and returns only"); 1 bad ticker or date, or a
future date (the same exit-code rule as every other command, see [NO_DATA.md](../NO_DATA.md)); 3 no price data for that day, or the data source is temporarily unavailable.

MCP tool: `augur_timemachine(ticker, date, compare="", benchmark="", lang="", structured=False)`
returns the CLI text, or the JSON with `structured=True`.
REST: `GET /api/timemachine/{ticker}?date=&compare=&benchmark=&lang=` returns the JSON; bad
parameters (a missing `date` included) give 400, rate limiting 429, and both time-machine
endpoints (with `/strip`) always answer errors as `{"error": <code>, "detail": <message>}`
(codes `invalid_ticker` / `invalid_date` / `future_date` / `rate_limited`). Index symbols such as
`^GSPC` are accepted; indices and crypto (`BTC-USD`) take the technical path (coverage
`fund_technical`, labelled index / crypto), company masters do not apply and SEC is not queried.
A-share and Hong Kong companies get the "technical half panel" (coverage `technical_half_panel`,
v15.1), see below.

Dashboard: the `/timemachine` page (sidebar "Research" group) takes a ticker, a date and an
optional comparison day; `/timemachine?ticker=MSFT&date=2024-12-02&compare=2025-12-01` opens it
directly. The "Consensus over time" strip below comes from
`GET /api/timemachine/{ticker}/strip?from=&to=` (`augur.timemachine.strip/1`; each point has
`date`, `coverage`, `consensus_signal`, `consensus_score`, `withheld`): the consensus on `from` and
on the first trading day of each later month (at most 60 points, thinned by month beyond that),
plus the split-adjusted close series. Each point equals a single-day query for that day (same
context and default weights); the market regime is computed per point from one VIX/SPY range
download over the same 95-day window as `fetch_macro_features`. It draws the consensus only: no
right/wrong marks and no aggregate hit rate. Tickers that get no conclusion (US-listed foreign
issuers without a 10-K and the like) show only the price, the reason and the returns afterwards.
Non-US listings (A-shares and Hong Kong, and also Tokyo, Frankfurt and other non-US listings and indices) do not use the US VIX/SPY market regime (v15.1); the strip says so.

## What the output contains

1. The price **actually traded** on D (not dividend- or split-adjusted);
2. The coverage label (table below), and the 10-K used (fiscal period end, first filing date);
3. The consensus and each master's signal and score; each master lists the fields it reads that
   were not available on D ("Did not see");
4. A list of the data not visible on D;
5. What happened next: stock, benchmark and excess return at 1/3/6/12 months, or "reveals after
   YYYY-MM-DD" when the horizon has not been reached;
6. The comparison: which masters changed signal from D to the comparison day, and by how much;
7. A fixed footer: today's rules applied to the data known on D, not what augur said at the time.

## Coverage

| Code | When | Shown |
|---|---|---|
| `full` | A company with a 10-K filed by D | Full panel |
| `partial` | Has a 10-K, but at least one of pe, market cap, ROE, gross margin cannot be computed | Shown, with the missing fields named; masters that read them are marked "reading incomplete" |
| `fund_technical` | ETF / fund (A-share and HK ETFs such as 510300.SS and 2800.HK included), index, crypto | The 4 fund-applicable masters + fund consensus (withheld below 3) |
| `technical_half_panel` | An A-share or Hong Kong company (v15.1), e.g. 600519.SS, 000001.SZ, 0700.HK | Technical half panel (no point-in-time filings): the 4 technical masters vote; the 14 company masters are marked "abstains: no point-in-time filings" |
| `withheld_type_unknown` | A Hong Kong ticker whose instrument type the price source did not report (v15.1; HK ETFs have no code rule, so a fund cannot be told from a company) | **Only** the price and the returns afterwards; no master reading |
| `withheld_no_pit_fundamentals` | A US ticker with no checkable 10-K on D: 20-F/40-F foreign issuers, companies before their first 10-K | **Only** the price and the returns afterwards; no master reading |
| `fetch_failed` | SEC or price data temporarily unavailable | Retry later; exit code 3 |
| `withheld_no_data` | No price bar on or before D (unknown ticker, D before listing) | Exit code 3 |

A-share and HK listings make no SEC request. Delisted or renamed tickers are not supported.

## A-shares and Hong Kong: the technical half panel (v15.1)

A-shares and Hong Kong have no free filings source that can be queried by filing date, like SEC
companyfacts, so v15 gave only the price and the returns afterwards. v15.1 does the honest half:

- **Only the daily bars known on D are read.** The four masters that read only technicals and
  market state (arps, dalio, marks, soros; the same set as the crypto and index path) vote. The
  other 14 company masters **abstain** for lack of point-in-time filings. An abstention is not a
  neutral reading: in the JSON their `signal` is `"abstain"`, `score` / `confidence` are `null` and
  `abstain_reason` is `no_pit_filings`; CLI, MCP and the page say "abstains: no point-in-time
  filings".
- The consensus counts these 4 only, equally weighted (scaled by each one's data coverage), with no
  sector, no news sentiment and no position sizing; below 3 applicable masters it is withheld (for
  example a listing younger than 200 trading days has no 200-day average, so 3 of the technical
  masters abstain for "not enough technical data").
- **No sector**: today's classification is not the one at the time, and dalio's rules read it, so it
  is not fetched; the "Did not see" column says `sector`.
- **No market regime**: the live regime comes from US VIX and SPY. Their bar dated D closes after
  Shanghai and Hong Kong close (using it would be look-ahead) and they do not describe those
  markets, so A-share and HK listings (stocks, ETFs and indices alike) do not use it, and neither
  do other non-US listings (7203.T, SAP.DE ...) and non-US indices (^N225 ...):
  `consensus.regime` is `null`, `regime_not_applied` is `true`, and the text says "not used". On the
  technical path the regime never moved a score anyway (equal weights; it only feeds the reasoning
  text and the position size, which a replay drops); `tests/test_timemachine_cn_hk.py` checks the
  score is bit-identical under four different regimes.
- No look-ahead: the tests change or cut every bar after D and the reading stays the same.
- A-share / HK ETFs (510300.SS, 2800.HK) and indices (000001.SS) already took the fund / index
  technical path (`fund_technical`); v15.1 does not change their scores, they only stop using the US
  regime too.
- CLI, MCP, REST, the strip and the page run the same replay and give the same numbers (checked
  field by field in one test).

**Fixed examples** (dates chosen by a rule fixed in advance, not picked: the first trading day of
June 2025, taken from the first bar in the price history; comparison day = D + 12 months; run on
2026-12-17 with yfinance data, so a later run may differ slightly after data revisions). Mainland
markets were closed on 2 June 2025 (Dragon Boat Festival), so Moutai uses 3 June; Hong Kong traded
on 2 June, so Tencent uses 2 June.

```
augur timemachine 600519.SS --date 2025-06-03 --compare 2026-06-03
augur timemachine 0700.HK --date 2025-06-02 --compare 2026-06-02
```

| Ticker | D | Consensus on D | arps / dalio / marks / soros | Consensus 12 months later | Stock 1m / 3m / 6m / 12m | Benchmark, same periods |
|---|---|---|---|---|---|---|
| 600519.SS | 2025-06-03, close 1,509.00 CNY | neutral 5.4 (confidence 42%) | 6.2 / 5.7 / 5.3 / 4.6, all neutral | neutral 5.4, no master changed signal | -4.3% / +0.0% / -3.4% / -11.9% | 510300.SS: +3.8% / +17.6% / +20.0% / +31.6% |
| 0700.HK | 2025-06-02, close 498.40 HKD | neutral 5.4 (confidence 50%) | 6.1 / 6.1 / 4.7 / 4.9, all neutral | neutral 6.7, dalio and marks turned bullish | +0.6% / +20.5% / +23.8% / -2.2% | 2800.HK: +4.9% / +10.9% / +14.1% / +15.3% |

Both read neutral on D; afterwards one lagged its benchmark by a wide margin and the other led,
then lagged. A single example says nothing about whether the rules work; these only show what the
output looks like.

## Price and return bases

- **Closes only**: during a session (today's trading not yet closed) the data source's last daily
  bar is an intraday price, not a close. The time machine reads the current session's close time
  from the quote metadata and drops that unfinished bar: "today" is the previous trading day's
  close, a request for today has `as_of` = the previous trading day, the top-level JSON
  `intraday_excluded` gives the dropped date (otherwise `null`), and the text output says
  "an intraday price is not a close". Without the metadata the last bar is kept.
- **Shown price**: the close traded on D. yfinance's unadjusted close is already split-adjusted;
  the time machine multiplies back every split after D.
- **Valuation**: the same traded close is passed to the SEC annual-report ratios, so pe, pb and
  market cap are on D's basis.
- **Technicals**: computed on dividend-adjusted bars, then rescaled as a whole to D's traded close.
  A uniform rescale leaves RSI and every ratio unchanged and keeps moving averages in the same
  units as the price, so mixing adjusted and traded prices cannot fake a breakout.
- **Returns afterwards**: total return including dividends (adjusted closes). An index (`^GSPC`,
  `000001.SS`, as the ticker or the benchmark) is a price index and its return **excludes
  dividends**: `return_basis` / `benchmark_basis` say `price return`, `price_only` lists the
  symbols, and the CLI and page note it (v15). Target day = D + n
  calendar months (clamped to month end: Jan 31 + 1 month = end of February); on a non-trading day
  the last bar before it is used, for the stock and the benchmark alike. A target after the latest
  bar is pending: only the reveal date is given, never 0 and never a partial return.
  Excess = stock return - benchmark return.

Benchmarks: SPY for US stocks and ETFs; 510300.SS (CSI 300 ETF) for A-shares, Shanghai and
Shenzhen alike (priced in CNY, no currency conversion); 2800.HK (Tracker Fund, Hang Seng Index) for
Hong Kong, also for the Hang Seng Index ^HSI (2828.HK for the H-share index ^HSCE; v15.1, these
used SPY before); other non-US listings keep SPY (no local benchmark is defined; the outcome table
names it); no excess return when the ticker is the benchmark. Both ETFs and the A-share / HK stocks
are total returns: checked on 2026-12-17, yfinance's adjusted closes do move at ex-dividend dates
(adjusted / raw close in early 2024 was 0.82-0.97 for 510300.SS, 2800.HK, 600519.SS, 0700.HK and
000001.SZ), so `return_basis` / `benchmark_basis` are `total return`.

## What as-of mode does and does not do

The consensus engine's as-of mode (`ConsensusEngine.compute(..., as_of=True)`):

- uses only the **default weights** shipped with augur: no trained industry matrix, global weights,
  rolling IC or learned weights, and no user correlation matrix from the data directory;
  `AUGUR_FORCE_LEARNED` / `AUGUR_FORCE_RIC` have no effect here;
- adds no news sentiment, makes no live sector lookup, gives no position size, runs no meta-model;
- writes no learning record and resolves no old predictions;
- takes the market regime (VIX/SPY) as of D. When it cannot be fetched the default is used, the
  JSON `regime` is null and the text says "unavailable". Non-US listings do not use it
  (v15.1, see above): `regime_not_applied` is `true`.

The time machine itself writes no history, outcome or records. The only thing written to disk is
the existing SEC EDGAR read cache (`edgar_cache/`), shared with `augur analyze`.

## Field availability

`field_availability` in the JSON gives each field's status on D:

| Status | Meaning | Fields |
|---|---|---|
| `available` | Strictly point-in-time | Price, change, RSI/MACD/moving averages/ATR/volatility/stochastic, volume; from the 10-K: pe, pb, ROE, gross and operating margin, revenue and earnings growth, debt ratio, market cap |
| `approx` | Point-in-time, different basis from the live analysis | SMA200, 52-week range (adjusted bars, last 252); annual-report FCF, current ratio, revenue, price-to-sales, ROA, quick ratio (v15; the quick ratio is missing when the filer tags no inventory) |
| `current_profile` | Not point-in-time | Sector: the **current** classification, not the one at the time |
| `missing` | No free historical source, or not computable from the 10-K | Institutional/insider ownership, short interest, beta, max drawdown, business summary, ETF profile; plus annual-report fields that could not be computed |

An annual-report field that cannot be computed stays 0 in the context (an empty value would make
most persona rules fail), but is marked `missing` and appears in the "Did not see" column of the
masters that read it.

## Versus the live analysis

The time machine's "today" and `augur analyze` are never put in one comparison table: the live
analysis fills fields the SEC filing cannot provide with yfinance TTM data and has ownership data,
so the two use different bases. For today's live analysis, use `augur analyze`.

## JSON (`augur.timemachine/1`)

Top-level keys: `schema`, `augur_version`, `ticker`, `lang`, `currency`, `asset_type`,
`requested_date`, `as_of`, `intraday_excluded`, `coverage`, `coverage_label`, `missing_key_fields`, `price_traded`,
`price_basis`, `rules_note`, `sec_filing`, `sector`, `industry`, `field_availability`, `consensus`
(`signal`, `score`, `confidence`, `withheld`, `withheld_reason`, `regime`, `regime_not_applied`,
`weights_basis`, `industry`), `personas` (each: `name`, `signal`, `score`, `confidence`, `applicable`,
`fields_missing`, `reading_incomplete`, `abstain_reason`, `abstain_text`; an abstaining master has
`signal` `"abstain"` since v15.1 (it was `"neutral"` with `applicable: false`), and
`abstain_reason` is `no_pit_filings`, `fund` / `crypto` (rules do not apply to a fund / crypto) or
`fund_data_missing` (not enough technical data)), `outcomes` (`benchmark`, `benchmark_unavailable`, `return_basis`, `horizons`; a horizon may be `{"status": "pending", "available_on": ...}`, or `{"status": "no_data", "last_bar": ...}` when the history stopped),
`compare` (the same per-day fields for the comparison day, plus `kind`, `flips`, `score_delta`),
`timing`. Ratios are fractions (0.05 = 5%). When withheld, `consensus` is `null` and `personas`
is empty.

## Known limits

- Restated values are filtered by filing date and the SEC annual-report fields are split-adjusted
  (shares outstanding, not issued shares, which include treasury stock). These fixes entered the
  replay pipeline in v14.5.2 and are part of the time machine from its first release (see
  [SPLIT_ADJUSTED_FUNDAMENTALS.md](../SPLIT_ADJUSTED_FUNDAMENTALS.md)). When the split history
  cannot be fetched, pe, pb and market cap are not computed (left at 0 and marked `missing`).
- The first lookup of a US company downloads the SEC ticker map (for the CIK) and then
  companyfacts, which needs that CIK, so they run one after the other; a cold start mostly depends
  on the network to sec.gov. v15.1 fetches the split history the SEC valuation ratios need at the
  same time as the SEC downloads (it used to run after companyfacts, about 1 s), serves an expired
  (7-day) ticker map at once and refreshes it in the background (waiting for the new map only when
  the ticker is not in the old one), and `augur serve` warms the ticker map in the background when it
  starts. Interleaved measurement on 2026-12-17 (AAPL, MSFT, NVDA 5 times each, v15.0.1 and v15.1
  alternating, a fresh data directory each run, `--date 2024-12-02`, wall time of the whole CLI
  process, all 30 runs full panels): v15.0.1 median 7.5 s (6.2-12.5), v15.1 median 6.5 s
  (5.2-10.0); curl to sec.gov at the time: ticker map 1.9-3.9 s, companyfacts 3.1-4.4 s. What is
  left is mostly the two network requests "ticker map -> companyfacts", so a slow network still
  takes it past 8 s. Another date in the same process usually takes 0.5 to 1 second; a date
  earlier than any looked up before re-downloads the price history (about 2 s). A fund (e.g. SPY,
  recognised by the price history's instrument type) downloads no companyfacts and does not wait
  for the ticker map (since v15.0.1, cold 1.9-3.2 s); A-share and HK listings make no SEC request
  and do not fetch the US market regime.
- A-share and HK stocks get only a technical half panel: without point-in-time filings the 14
  company masters do not take part. It is not a full reading and is not comparable with a US full
  panel.
