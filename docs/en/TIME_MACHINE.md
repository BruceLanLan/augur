# Time machine (v15)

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
| `--benchmark` | Benchmark ticker; defaults below |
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

Dashboard: the `/timemachine` page (sidebar "Research" group) takes a ticker, a date and an
optional comparison day; `/timemachine?ticker=MSFT&date=2024-12-02&compare=2025-12-01` opens it
directly. The "Consensus over time" strip below comes from
`GET /api/timemachine/{ticker}/strip?from=&to=` (`augur.timemachine.strip/1`; each point has
`date`, `coverage`, `consensus_signal`, `consensus_score`, `withheld`): the consensus on `from` and
on the first trading day of each later month (at most 60 points, thinned by month beyond that),
plus the split-adjusted close series. Each point equals a single-day query for that day (same
context and default weights); the market regime is computed per point from one VIX/SPY range
download over the same 95-day window as `fetch_macro_features`. It draws the consensus only: no
right/wrong marks and no aggregate hit rate. Tickers that get no conclusion (A-shares, Hong Kong
stocks and the like) show only the price, the reason and the returns afterwards.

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
| `fund_technical` | ETF / fund | The 4 fund-applicable masters + fund consensus (withheld below 3) |
| `withheld_no_pit_fundamentals` | A company with no checkable 10-K on D: A-shares, HK stocks, 20-F/40-F foreign issuers, companies before their first 10-K | **Only** the price and the returns afterwards; no master reading |
| `fetch_failed` | SEC or price data temporarily unavailable | Retry later; exit code 3 |
| `withheld_no_data` | No price bar on or before D (unknown ticker, D before listing) | Exit code 3 |

A-share and HK stocks make no SEC request. Delisted or renamed tickers are not supported.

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

Benchmarks: SPY for US stocks and ETFs; 510300.SS for A-shares (priced in CNY, no currency
conversion); 2800.HK for Hong Kong; no excess return when the ticker is the benchmark.

## What as-of mode does and does not do

The consensus engine's as-of mode (`ConsensusEngine.compute(..., as_of=True)`):

- uses only the **default weights** shipped with augur: no trained industry matrix, global weights,
  rolling IC or learned weights, and no user correlation matrix from the data directory;
  `AUGUR_FORCE_LEARNED` / `AUGUR_FORCE_RIC` have no effect here;
- adds no news sentiment, makes no live sector lookup, gives no position size, runs no meta-model;
- writes no learning record and resolves no old predictions;
- takes the market regime (VIX/SPY) as of D. When it cannot be fetched the default is used, the
  JSON `regime` is null and the text says "unavailable".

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
(`signal`, `score`, `confidence`, `withheld`, `withheld_reason`, `regime`, `weights_basis`,
`industry`), `personas` (each: `name`, `signal`, `score`, `confidence`, `applicable`,
`fields_missing`, `reading_incomplete`), `outcomes` (`benchmark`, `benchmark_unavailable`, `return_basis`, `horizons`; a horizon may be `{"status": "pending", "available_on": ...}`, or `{"status": "no_data", "last_bar": ...}` when the history stopped),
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
  on the network to sec.gov: 7.7 to 9.4 seconds measured with v15.0.1 on the test machine, 13 to
  40 s at bad times (one traced AAPL run: ticker map 3.0 s, companyfacts 3.6 s, 6.7 of 7.8 s), so
  the 8-second target is not met when the network is slow. Another date in the same process
  usually takes 0.5 to 1 second; a date earlier than any looked up before re-downloads the price
  history (about 2 s). Since v15.0.1 a fund (e.g. SPY, recognised by the price history's instrument
  type) no longer downloads companyfacts or waits for the ticker map (cold 5.8-17 s -> 1.9-3.2 s),
  and HK / A-share stocks, which get no reading, no longer fetch the market regime.
- A "technical half panel" for A-share and HK stocks is out of scope for v15.
