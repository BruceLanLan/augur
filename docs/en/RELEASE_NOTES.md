# Augur Release Notes

> Plain-language feature notes for users (for the technical diff, see [CHANGELOG.md](../../CHANGELOG.md)).

---

## v15.1.0 — The time machine covers A-shares and Hong Kong (technical half panel) (2026-12-17)

**Default scores do not change**: the 10 fixed tickers (AAPL MSFT NVDA JPM KO XOM 600519.SS 0700.HK SPY BTC-USD) are bit-identical to v15.0.1 on frozen contexts.

**If you run the dashboard behind a reverse proxy**: WebSockets now check `Origin`. Put `proxy_set_header Host $http_host;` in **both** nginx `location /` and `location /ws/`, or live analysis and workspace sync are refused. See [self-hosted-guide.md](../self-hosted-guide.md) and [SECURITY.md](../SECURITY.md).

### Time machine: a technical half panel for A-shares and Hong Kong

A-shares and Hong Kong have no free filings source queryable by filing date, so v15 gave only the price and the returns afterwards. v15.1 does the honest half: only the daily bars known on D are read, the 4 masters that read technicals and market state (arps, dalio, marks, soros) vote, and the 14 company masters **abstain** ("no point-in-time filings"). An abstention is not a neutral reading: in the JSON its `signal` is `"abstain"`.

```bash
augur timemachine 600519.SS --date 2025-06-03 --compare 2026-06-03 --lang en
```

![Time Machine page: 600519.SS on 2025-06-03, technical half panel](../images/screenshots/v15/dashboard-timemachine-cn-half.png)

- Dates follow a rule fixed in advance (the first trading day of June 2025, compared 12 months later): Kweichow Moutai on 2025-06-03 read neutral 5.4, and 12 months later the stock was −11.9% against +31.6% for 510300.SS; Tencent on 2025-06-02 read neutral 5.4, then −2.2% against +15.3% for 2800.HK. One example says nothing about whether the rules work; a half panel is not a full reading and is not comparable with a US full panel.
- Non-US listings (A-shares, Hong Kong, and also Tokyo, Frankfurt and others) do not use the US VIX/SPY market regime; the Hang Seng Index `^HSI` is benchmarked against 2800.HK; a Hong Kong ticker whose instrument type the price source did not report is withheld (fund or company cannot be told).
- `augur timemachine --strip --benchmark QQQ` lists the benchmark's closes in the consensus-over-time table.

![Master readings: the 4 technical masters vote, 14 abstain](../images/screenshots/v15/dashboard-timemachine-cn-half-masters.png)

### The research loop from the CLI

```bash
augur records thesis add AAPL "Services margin keeps expanding" --risk regulation
augur records questions add AAPL "Is services growth above 15%?"
augur records guidance add AAPL --metric revenue --period "Q1 FY2027" --low 136e9 --high 140e9
augur records decisions record AAPL hold --reasoning "wait for the call"
augur cycle
```

- Theses, research questions, prior guidance and decisions could only be created in the dashboard, so `augur cycle` could not reach "ready" from the command line. The CLI and the dashboard now share one set of checks and one store.
- Runs record claim ids, and `records citations report` / `records comments add claim` check them.
- The dashboard reads these records from disk on every request: records created from the CLI show after a refresh and are no longer overwritten by the dashboard's stale copy. See [RESEARCH_LOOP.md](RESEARCH_LOOP.md).

### Security follow-ups

- `/ws/*` checks `Origin` (same rule as cross-site writes).
- Settings GETs no longer return tokens, webhooks or API keys (only "set" and the last 4 characters); writes merge, so saving one channel no longer wipes the other tokens.
- An old-location `notifications.yaml` is copied to the data directory (0600) and you are told to delete the old file.
- `AUGUR_CORS_ORIGINS=""` now means no cross-origin access at all.

### Also

- **Dashboard complete in Japanese and Korean**: every UI string in all four languages, with number units and relative times per language.

![Dashboard home (Japanese UI)](../images/screenshots/v15/dashboard-home-ja.png)

- **Valuation and currency**: companies that file their 10-K in another currency (e.g. Imperial Oil, CAD) no longer have those amounts used as USD, so their scores change; the valuation command names where free cash flow came from and no longer calls it levered.
- **Cold start**: the first lookup of a US company, interleaved measurement median 7.5 s → 6.45 s; what is left is mostly network time to sec.gov, so a slow network still takes it past 8 s.
- A custom persona named `cathie-wood` no longer reads the real investor's persona document; MCP counts `debt_ratio` / `fcf` given alone as manual data; whitespace-only theses are rejected.

---

## v15.0.1 — Security fixes, and the numbers made consistent (2026-12-17)

**If you ever opened the dashboard or `augur serve` to anything other than your own machine, upgrade.** Details and steps: [SECURITY.md](../SECURITY.md) (Chinese; Japanese and Korean in [docs/ja](../ja/SECURITY.md) and [docs/ko](../ko/SECURITY.md)).

### Security

- **Stored XSS on `/thesis` and `/compare`**: thesis entries, decisions, questions and custom persona names were put into those pages as HTML, so anyone who could write to the server could run script in your browser. Every page now escapes server data, and the write APIs validate their input.
- **CORS now allows only local origins** (it was `*`, so any web page could read the server's answers, bot tokens included). Use `AUGUR_CORS_ORIGINS` for other front ends.
- **Writes from other websites are refused** (403): CORS alone did not stop a page from changing your settings with a plain POST.
- **Bot tokens left the install directory**: notification settings are now `<data dir>/notifications.yaml` (mode 0600). Delete the old `src/config/notifications.yaml`, and rotate the tokens if the server was ever exposed.

### Numbers you can trust to agree

- Scores round the same way everywhere (2.25 → 2.3 in the CLI and on the dashboard), and a shown consensus score never contradicts its signal.
- The report page shows the report's own grade (it used different cutoffs).
- Free cash flow now comes from the latest 10-K (operating cash flow − capex): AAPL $136.1B instead of Yahoo's $105.7B, MSFT $67.0B instead of $3.0B. `augur valuation AAPL` gives $161.06 per share.
- The Valuation Lab uses FCFE by default, like the CLI, with an FCFF switch.

![Valuation Lab page](../images/screenshots/v15/dashboard-valuation-lab.png)

### Smaller fixes

- `augur timemachine --strip`; faster cold start for funds; indices are called indices; MCP checks every manual metric; the wheel ships the files the consensus needs; Japanese and Korean docs and dashboard strings for the Valuation Lab.
- The backtest's default `majority` rule disagrees with the score signal on 159 of 365 MSFT days (43.6%, rerun 2026-12-17, as-of scores without the sentiment shift).

### Still open

The US cold start in the time machine is about 8–9 s at best; HON's 2026 spin-off inflates its replayed market cap for a few weeks; the change ledger labels a 10-Q by its filing date; there is no login or CSRF token by default, so keep the server on localhost.

---

## v15.0.0 — Time machine: go back to a past day with today's rules (2026-12-17)

This is a major release: **default scores change**, some JSON and REST shapes change, and the "Kelly size" is renamed "position size".

### The time machine

Replay a past day: today's 18 rules, using only the data known that day.

```bash
augur timemachine AAPL --date 2024-12-02 --compare 2025-12-01 --lang en
```

![augur timemachine AAPL --date 2024-12-02 --compare 2025-12-01 --lang en](../images/screenshots/v15/cli-timemachine.png)

- Uses only data public on that day: daily bars up to it (the price actually traded, not an adjusted one) and the latest 10-K **filed** before it, converted by the real stock splits in between.
- Runs today's master rules and consensus engine with default weights: no learned weights, no news sentiment, no position size, nothing written to the learning record. The sector is today's classification, labelled as such.
- Lists the fields each master could not see that day, then the 1/3/6/12-month total return of the stock and a benchmark (SPY; 510300.SS for A-shares; 2800.HK for HK) and the excess return. Horizons still in the future say when they will be known.
- `--compare` reads a second day the same way and lists masters whose signal changed; without it the comparison is "today (point-in-time)", not the live `augur analyze`.
- No hit rate, IC or "called it" verdict: one example says nothing about whether the rules work.
- Also as the MCP tool `augur_timemachine`, `GET /api/timemachine/{ticker}` and the dashboard's Time Machine page (`/timemachine`). Stocks without SEC filings (A-shares, HK) get price and after-returns only. See [TIME_MACHINE.md](../TIME_MACHINE.md).

![Dashboard time machine page: AAPL 2024-12-02 vs 2025-12-01](../images/screenshots/v15/dashboard-timemachine.png)

### Why default scores change

- **The signal follows the score**: bullish at a consensus score ≥ 7.0, bearish ≤ 4.0, neutral in between. It used to be a weighted vote that could disagree with the score.
- **Industry weights count once**: on top of the industry weights the engine also multiplied tech by 1.3 and financials / health care by 1.2. Examples: KO 7.12 bullish → 6.45 neutral; 600519.SS 7.38 bullish → 6.96 neutral; 0700.HK 7.39 → 7.13.
- **"Kelly size" is now "position size"**: it never was a Kelly fraction but `min(20%, edge × confidence × 0.5)` with edge = (score − 5) / 5, for a bullish company only. The 1% floor at zero edge is gone, so the size is 0 or roughly 14–20%. The old `kelly_pct` fields stay until v16.
- Crypto (`BTC-USD`): company masters abstain; ARPS, Dalio, Marks and Soros give readings; no position size.
- Missing data prints `n/a` instead of `0.00%` or `PE 0.0`.

### Other fixes

- **Portfolio optimizer**: in some cases it put 100% into the worse asset, and tickers without data were filled with random returns. It now solves the long-only problem exactly, aligns by date, and drops and lists tickers without data.
- **DCF defaults to FCFE**: the free cash flow data providers report is already after interest, so it is discounted at the cost of equity with no net-debt subtraction (it was subtracted twice). `--method fcff` takes unlevered FCF.
- **risk-review** finds Risk Factors without an Item 1A heading (INTC, MCD, GE, C), splits IBM, MRK and NKE correctly and follows WFC's annual-report exhibit; "critical" is kept for existential wording; zh interface text.
- **Backtest replay matches the live analysis**: the replay had no sector, so 13 of the 18 masters read a different model from the live one; it now has one (the same as the time machine, labelled as current). Pre-2018 revenue is filled. Indices and crypto can be backtested.
- **Interfaces**: `POST /api/batch/analyze` now analyses (the old behaviour is `/api/batch/fetch`); `analyze --json` is one envelope `{ticker, lang, asset_type, data_source, consensus_withheld, agents}`; exit codes are uniform (3 = no data, 1 = error); Stooq is retired (its endpoint returns 404).
- The full list and the migration table are in [CHANGELOG.md](../../CHANGELOG.md).

### The signal study erratum is done

v14.5.2 said the v14.4 signal study would be rerun under the same protocol. In both reruns (R-A: data fixes only; R-B: the v14.5.2 code; 37 stocks) **no rule passes; the default stays `majority`**. A fresh re-fetch with the v14.4.0 code reproduces the original (Sharpe differences within 0.046). The review also found that all three runs replayed without a sector classification; this is disclosed in [the study](../research/SIGNAL_STUDY_2026-12.md) §7.9.7 and the study is not rerun.

### Known limitations

- The first time-machine lookup of a ticker takes 6–12 s (SEC download; AAPL measured 8.5–9.3 s); another date for the same ticker in the same process (dashboard, MCP server) usually takes under a second; each CLI call is a new process (about 3 s with a warm local cache).
- The backtest's default `majority` rule is a vote of the masters' signals, not the live consensus signal: over 365 MSFT days they differ on 159 days (43.6%, run on 2026-12-17; the comparison uses the as-of consensus score, without the sentiment shift).
- Remaining open items are in [ROADMAP.md](../ROADMAP.md), items 42–60.

---

## v14.5.2 — No data, no verdict on every surface; replayed valuations on the real price and split basis (2026-12-17)

- **The v14.5 rule now holds everywhere.** The Slack, Lark and WeChat bots never fetched market data and answered on all-zero data; they now fetch like the CLI and explain when nothing came back. Dashboard debate, compare, persona opinion, committee and scanner, plus MCP and REST workflow, skills, cron and portfolio no longer show persona scores computed from zeros.
- **`600519` and `600519.SS` now give the same result** (six surfaces used to differ, and history was split in two).
- **Fund abstainers are no longer shown as "neutral 5.0" or counted as votes.**
- **An unknown persona id in the workspace** is rejected instead of producing a 0.0 verdict.
- **Replayed valuations corrected:**
  - Stock splits were ignored (NVDA on 2025-01-15 showed P/E 11.4 instead of about 114).
  - Ratios used dividend-adjusted prices (early KO/JPM about 12% low).
  - Share counts could fall back to shares issued, including treasury stock (KO/PG market caps about 1.6x too high, live too).
  - See [SPLIT_ADJUSTED_FUNDAMENTALS.md](../SPLIT_ADJUSTED_FUNDAMENTALS.md).
- **The v14.4 signal study was computed with the old replay;** the erratum rerun under the same protocol was completed in v15.0.0 (no rule passes; see v15.0.0 above and [the study](../research/SIGNAL_STUDY_2026-12.md) §7.9). The README backtest figures were re-run for v15.0.0.
- Also: ETF premium uses raw closes on ex-dividend days; learning no longer settles across long gaps or keeps duplicate predictions from concurrent processes; CI now runs the MCP tests.

---

## v14.5.1 — Unit fixes (2026-12-17)

- The MCP committee tool showed the Kelly size 100 times too large (a half-Kelly of 17.5% read 1750%). Fixed (#17, thanks for the report).
- Dayu's short-interest rule compared a fraction against 30 and 15, so it never fired; the thresholds are now 0.30 and 0.15, and Dayu's score changes for heavily shorted stocks.
- The disagreement view multiplied insider ownership by 100 a second time (5.2% shown as 520.0%). Fixed.
- Serenity's Chinese label for price as a percentage of the 52-week high is corrected.

---

## v14.5.0 — When augur can't get data, it says so instead of giving a confident verdict (2026-12-10)

Until now, when every data provider failed (a mistyped ticker, a network outage, a yfinance rate limit), augur had the 18 masters score an all-zero context as usual: `augur consensus ZZZZQX` printed "NEUTRAL 4.6/10, confidence 57%" with bullish findings; the dashboard showed "Data source: yfinance live" and HOLD 4.6; `augur report` printed 757 lines of masters scoring zeros. **From this release, when there is no data augur says so and gives no verdict.**

### What it looks like

```bash
augur --lang en consensus ZZZZQX ; echo $?    # WITHHELD (no data), exit code 3
```

![augur --lang en consensus ZZZZQX: WITHHELD (no data), exit code 3](../images/screenshots/v14/cli-no-data.png)

- **CLI**: `analyze`, `consensus`, `report`, `fetch` and `committee` show `WITHHELD (no data)`, the data source and each provider's error, plus what to do (check the ticker / retry later / pass metrics by hand with `--pe` etc.), and **exit with status 3**. With `--json`, stdout is still parseable JSON. `augur fetch` no longer shows defaults such as RSI 50.0 or MACD 0.0000 as if they were data; it prints `n/a`.
- **Price-only is withheld too**: when yfinance is unavailable augur falls back to stooq, which has only price, volume and change; fundamentals and technicals are all defaults. That gets no consensus either (funds are not affected by this rule).
- **Dashboard**: the stock page shows a red "No market data" banner with the reason; the consensus reads WITHHELD and `--`, with no position size, no per-master scores, no "live data" badge and no deep report.

![Dashboard stock page: the no-data banner for ZZZZQX](../images/screenshots/v14/dashboard-no-data.png)

- **APIs**: `/api/analyze` and `/api/report` add `consensus_withheld`, `withheld_code` (`no_data` or `fund_too_few_applicable`), `withheld_reason` and `data_error`; `data_source` is now the provider that actually served the data (`none` / `error` when nothing did) — it used to say `yfinance` whenever the fetch function did not raise. MCP tools say there is no data.
- Nothing is written to the learning records; failed fetches are not cached, so a retry really fetches again. Metrics you pass by hand are analysed as before.

Full contract: [NO_DATA.md](../NO_DATA.md) (Chinese).

### Backtests: the equity curve runs to the latest day

To leave room for 60-day forward returns, v14.4 cut the whole replay 60 trading days before the latest bar, so the money simulation also stopped about three months ago. There are now two windows: the **IC window** is unchanged (it needs complete forward returns, so it ends 60 trading days before the latest bar); the **P&L window** takes the latest `--days` signals and runs to the latest day. Both are printed, returned and shown on the dashboard. `--days` counts trading days.

So **every ticker's backtest P&L differs from v14.4, including with the default `majority` rule.** Re-measured on 2026-12-10, 365 trading days, default settings:

| Ticker | P&L window | Follow consensus | Buy-and-hold |
|---|---|---|---|
| MSFT | 2025-06-27 to 2026-12-09 | −12.44% (Sharpe −0.71, max drawdown −16.70%) | −6.79% (−0.01, −34.50%) |
| SPY | 2025-06-27 to 2026-12-09 | −3.75% (−0.43, −7.19%) | +18.99% (0.93, −11.46%) |
| QQQ | 2025-06-27 to 2026-12-09 | −1.94% (−0.13, −11.45%) | +19.28% (0.68, −19.91%) |
| 510300.SS | 2025-06-10 to 2026-12-10 | +4.66% (0.43, −11.74%) | +8.05% (0.39, −22.24%) |
| 2800.HK | 2025-06-18 to 2026-12-10 | −5.47% (−0.52, −11.86%) | −0.69% (0.06, −18.97%) |
| AAPL | 2025-06-27 to 2026-12-09 | 0% (neutral on all 365 days) | +75.36% (1.72, −13.80%) |

The conclusion holds: **on total return, following the consensus trailed buy-and-hold on every ticker tried.** Its drawdowns were all shallower, and on 510300.SS its Sharpe was slightly higher (0.43 vs 0.39).

![augur --lang en backtest MSFT --days 365](../images/screenshots/v14/backtest-cli.png)

Other backtest changes: annualisation per market (US 252, byte-identical to v14.4; A-shares 242; Hong Kong 247); the backtest page's signal timeline shows the latest 50 readings (it showed the oldest 50); the "Win Rate" card was really the masters' average hit rate and is now labelled "Avg. master hit rate" (API `avg_master_hit_rate`; `win_rate` stays as a deprecated alias); the sizing dropdown that changed nothing is gone; Stooq's `change_pct` is against the previous close only; CLI output fits 80 columns and the Chinese labels come from the catalog.

### The masters only say what is true

- **Dalio's stochastic is real now**: %K used to be a constant placeholder 50 that Dalio printed and scored; it is now a fast %K(14) from the price bars, and N/A (no adjustment) when it cannot be computed. Dalio's scores change, live and in backtests.
- ARPS lists only the momentum conditions that hold (it always claimed a golden cross with price above the averages).
- Aschenbrenner and Serenity need sector evidence for AGI / AI-compute claims; a known non-AI sector takes the low-fit path (coverage 0.25), and with no sector at all they make no such claim.
- Thiel, Zhang Lei, Dan Bin, Duan Yongping (FCF with its unit, e.g. `FCF=$160.0B`), Marks (PE 25 labelled as a fixed market reference) and Lynch no longer claim what their conditions don't imply.
- **Reproducible consensus**: results are sorted by master id before aggregation, so the same input always gives the same score (it could flip between 6.3 and 6.4). Some scores and the order of findings differ from v14.4.
- The pre-registered study (v14.4) was computed with the placeholder %K and the old coverage, so a v14.5 rerun would not reproduce it exactly; the study is not rerun and carries a dated note.

### Other improvements

- **Ticker spelling**: bare 6-digit A-share / exchange-fund codes get `.SS` / `.SZ` (`600519` → `600519.SS`); Hong Kong `00700.HK` and `700.HK` → `0700.HK`.
- **risk-review aligns the two years** (ROADMAP 28): when the two 10-Ks are split differently (one styled, one by paragraphs, or different heading styles), both are re-split with the paragraph rule so risks are not reported as modified only because they were cut differently; if the re-split leaves one year with under half the other's count (GOOGL FY2025: 2 vs 28), each year keeps its own split and the output says so. To be clear: none of the 32 live filings probed mixed styles; the evidence is a simulation (MSFT and XOM compare better, JPM worse). Category keywords match whole words ("sec" no longer matches "security"); about 18% of labels change (e.g. NVDA's climate risk → regulatory, defects → operational). JSON gains `segmentation_mode` and related fields.
- **Dashboard**: one source for the UI language (cookie > localStorage > browser language; the server honours `Accept-Language`); the sidebar button toggles zh ⇄ en; the stock page is fully localized; hot tickers show English names in the English UI; the theme button no longer covers the navigation; local use is no longer rate-limited on `/api` (`AUGUR_RATE_LIMIT_LOOPBACK=1` restores it); the report page's script error is fixed; Chinese API responses use Chinese master names and fully Chinese consensus reasoning.
- **CLI hygiene**: no more yfinance pandas warnings; `augur skill --help` explains its subcommands; English singular / plural; `augur fetch` shows the debt ratio as a percentage; `augur portfolio` shows n/a for funds, states the assumed $100,000 and takes `--capital`.
- **The shipped example YAML personas** moved to `personas/examples/` (not auto-loaded), so `augur list-personas` no longer ends with a "not loaded" note; `personas/custom/` is for your own files.
- An ETF quote with bid equal to ask shows "no spread data" instead of 0.000%.

### Before you upgrade

- With no data, commands exit with **status 3**; scripts that only check zero / non-zero should handle 3 separately.
- All backtest P&L numbers change (the window now ends at the latest day); the API adds `ic_window`, `pnl_window` and `avg_master_hit_rate`, `win_rate` is a deprecated alias, and `strategy=` is accepted but ignored.
- Some consensus scores, the order of findings and Dalio's scores differ from v14.4.
- If you relied on the shipped `da-yu.yaml` / `thiel.yaml` in `personas/custom/`, they are now in `personas/examples/`.
- See "From v14.4 to v14.5" in the README and [CHANGELOG.md](../../CHANGELOG.md).

### Not done yet

risk-review's Chinese output is still mostly English; with only 4 fund masters the backtest's top 3 and bottom 3 overlap; the report page has English labels in the Chinese UI and shows RISK as `--`; the CLI, report and MCP still use English master names in Chinese output; `stoch_d` is still a placeholder and the beta 1.0 / IV 20% defaults are printed as data; sector matching is a loose substring match ("tech" matches Biotechnology); zeros meaning "missing" print as $0.0B / PE 0.0; risk-review finds almost no risks for INTC, MCD, IBM, MRK, NKE; the Hong Kong 247 days is not yet checked against the exchange calendar. All in the [ROADMAP](../ROADMAP.md) (Chinese).

---

## v14.4.0 — A pre-registered test of the masters' signals (2026-12-10)

v14.3 found that trading the default consensus (an equal-weight majority of 18 masters) lost to buy-and-hold. This release asks the next question: **is there an honest way to turn the masters' readings into a position that adds something over simple benchmarks?** It is answered by a pre-registered study: [SIGNAL_STUDY_2026-12.md](../research/SIGNAL_STUDY_2026-12.md) (Chinese).

### The finding first: no rule passes, and the default stays the majority vote

The protocol (four candidate rules, two controls, sample, windows, statistics and pass criteria) was committed on its own in the development branch before any rule was evaluated; the results were appended in a later commit and the protocol text was not changed. Releases are squash-merged, so that order is not visible on main and readers cannot verify it independently.

- **Candidate rules**: `majority` (the current default), `mean_score` (mean score → fraction of capital), `net_vote` (net vote → fraction), `agreement` (mean score × agreement); **controls**: buy-and-hold and an SMA200 trend rule.
- **Sample**: the project's existing list of 37 US equities (36 evaluated: XOM returned no replay records at the time and was dropped, not replaced), plus 4 ETFs reported separately (SPY, QQQ, 510300.SS, 2800.HK). In-sample 2022-01-04 to 2024-01-02, **out-of-sample 2024-01-03 to 2026-09-01** (668 trading days).
- **Statistics**: Sharpe difference of an equal-weight portfolio, stationary block bootstrap (mean block 20 days, 5000 resamples), Bonferroni over the 4 rules (98.75% intervals). To count as "adding something", a rule's interval had to be above 0 against both controls, the sign had to hold in-sample and on the held-out half of the tickers, and the average position had to be at least 10%.

Out of sample, equal-weight portfolio of 36 equities:

| Rule / control | Sharpe | Total return | Max drawdown | Avg position |
|---|---|---|---|---|
| majority (default) | 1.05 | +4.1% | −1.5% | 3.4% |
| mean_score | 1.42 | +11.2% | −3.5% | 15.6% |
| net_vote | 1.21 | +4.7% | −1.4% | 6.5% |
| agreement | 1.47 | +5.8% | −1.9% | 8.5% |
| Buy and hold | 1.63 | +79.8% | −18.7% | 100% |
| SMA200 trend | 1.42 | +39.2% | −13.5% | 70.7% |

Against buy-and-hold every rule's Sharpe difference is negative as a point estimate (−0.16 to −0.57); against SMA200 it is −0.37 to +0.05; every interval crosses 0. The Sharpe ratios of 1.05–1.47 come with 3–16% average exposure, and the returns are a fraction of buy-and-hold's.

![Pre-registered study: out-of-sample table and Sharpe-difference intervals](../images/screenshots/v14/signal-study.png)

### What this means for you

Use the masters as a **research lens and a checklist** — to see on which dimensions a company holds up and where the masters disagree — not as a trading signal. The result is "no evidence that turning the masters' readings into a position adds anything over simple benchmarks", not "proven useless": the intervals are wide, the out-of-sample window is about 2.7 years of a mostly rising market, and the ticker list has survivor bias. One untested explanation in the study: the readings are mostly annual fundamentals that barely move within a year, so they look more like a statement of how large a position should be than of when to get in or out.

### New option `--rule`

To check it yourself, a backtest can use another rule:

```bash
augur backtest MSFT --days 365 --rule mean_score
```

Choose it with the CLI `--rule`, the API `/api/backtest/run?rule=`, or the "Signal rule" dropdown on the dashboard backtest page. The default `majority` gives results identical to v14.3; the other three give a fractional position and add an "Average position" line. Formulas: [BACKTEST_METRICS.md](../BACKTEST_METRICS.md) (Chinese).

### Other improvements

- **English UI complete**: the create-persona and Hermes setup pages are now in English too; tests keep all 26 dashboard pages free of Chinese in English.
- **The backtest API summary follows the language**: `summary` from `/api/backtest/run` follows the `lang` parameter / cookie / `AUGUR_LANG`, and the response carries `lang`. The CLI backtest no longer prints the consensus IC twice, and long lines wrap within 80 columns.
- **risk-review finds risk headings from styling**: bold / bold-italic / underline in the 10-K HTML is read; the style that opens the most paragraphs marks the risk headings, other styles are sub-topics (kept inside their risk) or section titles (dropped); unstyled filings fall back to the paragraph rule. Risks in the latest 10-K (measured 2026-12-10): AAPL 29 → 28, MSFT 21 → 26, NVDA 31 → 24, JPM 61 → 43, KO 41 → 42, GOOGL 2 → 28.
- **XOM works again**: SEC now maps XOM to a new holding company (ExxonMobil Holdings Corp) with no 10-K yet; the annual reports are under the original Exxon Mobil Corp. That predecessor is now found automatically and its filings are used for fundamentals, backtests, risk-review (20 risks, 9 modified), earnings dates and insider trades, with the filer named in the output. Ordinary tickers make no extra requests. The study's numbers are from the 36-ticker run before this fix and were not rerun.
- SEC JSON data is downloaded compressed too: AAPL companyfacts 3.86 MB → 0.28 MB.

### When upgrading

- The default rule is unchanged and backtest numbers match v14.3; they differ only when you pass `--rule`.
- The CLI backtest no longer prints a separate `Consensus IC (20d):` line (the IC summary above has it); scripts that read that line should use `--json`.
- `summary` from `/api/backtest/run` now follows the language (English with the English UI cookie); the response gains `lang` and `metrics.avg_position`, and `pnl` gains `rule` and, when a predecessor entity was used, `sec_entity`.
- risk-review counts change again; re-run scripts that stored old results.
- See "From v14.3 to v14.4" in the README and [CHANGELOG.md](../../CHANGELOG.md).

### Not done yet

Aligning risk-review when two years' 10-Ks are styled differently; whether MSFT's bold-italic sub-topics should become separate risks (owner decision); the predecessor override table is maintained by hand; ETF profile history in replay; non-US equity replay (no point-in-time fundamentals). All on the [ROADMAP](../ROADMAP.md) (Chinese).

---

## v14.3.0 — Backtests measure money: following the consensus lost to buy-and-hold (2026-12-10)

Until now `augur backtest` told you how well the masters' scores lined up with later price moves (IC, hit rate), but not how much money following the signal would have made. This release trades the replayed signals and puts the result next to buy-and-hold.

### The finding first: with the default rule, following the consensus underperformed buy-and-hold on every ticker tried

365 trading days, filled at the next open, 5 bps per unit of turnover, flat when bearish (measured 2026-12-10; US tickers 2025-04-02 to 2026-09-16, 510300.SS from 2025-03-12, 2800.HK from 2025-03-20):

| Ticker | Follow the consensus | Buy and hold |
|---|---|---|
| MSFT | +11.3% (Sharpe 0.61, max drawdown −8.8%) | +32.4% (Sharpe 0.78, max drawdown −34.5%) |
| SPY | +2.2% | +40.3% |
| QQQ | −0.1% | +55.3% |
| 510300.SS | +3.9% | +20.9% |
| 2800.HK | −4.0% | +7.5% |
| AAPL | 0% (the consensus was neutral on all 365 days, so always flat) | +62.7% |

The main reason is the consensus rule: for a stock it is an equal-weight majority of 18 masters, most of them are neutral on most days, so the strategy is mostly out of the market (in the market 13% of days on MSFT, 35% on SPY) and misses the rallies. Its drawdowns are usually shallower for the same reason (not on QQQ: −13.2% vs −12.0%). This is an honest measurement of the current signal, not a bug; whether to trade a different rule (a score threshold, a weighted vote) is a signal design question and is on the roadmap. The SPY and MSFT buy-and-hold figures were checked against a direct yfinance computation.

### How the backtest is computed

- Signal on the close of day t, filled at the t+1 open (the close when opens are missing); long when bullish, flat when neutral, flat when bearish by default or short if you ask.
- A cost per unit of turnover (default 5 bps, 0 allowed). Reported: total and annualised return, volatility, Sharpe (daily returns, ddof=1, optional risk-free rate), max drawdown with dates, time in market, trades and excess return.
- Fewer than 60 trading days is flagged as a low sample. With no replayed signals at all, the strategy metrics are empty with the reason, and only buy-and-hold is shown.
- New options: `augur backtest MSFT --days 365 --cost-bps 10 --bearish short --risk-free 0.04 --agents --json`. `--agents` lists each master followed alone; `--json` prints the full result (fractions).
- The dashboard backtest page draws the equity curve against buy-and-hold, with the metrics table below; `/api/backtest/run` reports measured return, drawdown and Sharpe. The page's position-sizing dropdown does not change the rule yet (the page says so).
- ETFs are replayed on technicals only with the same rule as the live fund consensus (Dalio, Marks, Soros and ARPS weighted by coverage, no consensus below 3 readings) and without SEC lookups, so a one-year SPY backtest takes seconds.
- Stocks without SEC annual reports (Hong Kong and A-shares, e.g. 0700.HK, 600519.SS) are recognised after one lookup and report "no signals" with buy-and-hold only; fundamentals are not invented.
- Method, assumptions and limits: [BACKTEST_METRICS.md](../BACKTEST_METRICS.md) (Chinese).

### Two correctness fixes

- **Dayu's daily-move thresholds.** The data gives a fraction (0.015 = 1.5%), but the rules were written in percent and never fired, and the reasoning printed 1.5% as +0.0%. The thresholds are now 2% / 5% / 10% / 20%. **Dayu's score changes on days that move more than 2%**, live and in backtests.
- **risk-review finds the right Item 1A.** Page numbers, table-of-contents links and headers repeated on every page are removed first, the longest Item 1A section wins, and sentences cut by page breaks are rejoined. Risks found in the latest 10-K: AAPL unchanged, NVDA 79 → 31, MSFT 3 → 21, JPM from an error to 61, KO 42 → 41. SEC downloads are now compressed: `risk-review MSFT` went from about 190 s to 6–10 s.

### English for the rest of the product

The masters' chat personas and system prompts, the chat model prompts, the dashboard's live channels and pages, and the Telegram, Slack, Lark and WeChat bots' own text can now be English. The dashboard remembers the UI language (cookie `augur_lang`); each bot can be set on its own with a variable such as `AUGUR_TELEGRAM_LANG`, otherwise it follows `AUGUR_LANG`, and the default is Chinese. Tests keep 24 dashboard pages, the main APIs and the CLI free of Chinese in English. Still Chinese: the create-persona page, the Hermes setup page, the bots' Chinese command aliases, the Hermes persona prompts and the API docs summaries.

### When upgrading

- Return, drawdown and Sharpe on the backtest page and API change from "not measured" to measured values; in scripts reading `metrics`, they are `null` only when there are no signals.
- Abstaining masters no longer leave neutral 5.0 backtest records, so record counts and IC change for ETFs and for masters that abstain often; re-run backtests if you compare with older numbers.
- Dayu's score changes on days that move more than 2%, so the live consensus can shift slightly.
- `AUGUR_<BOT>_LANG=en` switches only the bot's own text; in webhook / cron mode the masters' analysis follows `AUGUR_LANG`, so set `AUGUR_LANG=en` for an all-English bot.
- Details in the README's "From v14.2 to v14.3" and in [CHANGELOG.md](../../CHANGELOG.md).

### Not done yet

A consensus rule meant for trading (the majority vote is mostly neutral); replay for non-US stocks (no point-in-time fundamentals); ETF profile history; the sizing dropdown on the backtest page; annualisation uses 252 days for every market. All listed in the [ROADMAP](../ROADMAP.md) (Chinese).

---

## v14.2.0 — The masters' analysis in English, ETF premium history, risk-review that sees rewording (2026-12-09)

Until now the masters wrote their findings and reasoning in Chinese, even in the English UI. This release makes that text available in English, gives ETFs a premium/discount history and total returns, and makes `augur risk-review` tell a reworded risk from a new one.

### The masters' analysis in English

- Run any command with `augur --lang en`, for example `augur --lang en analyze AAPL`, or set `AUGUR_LANG=en` once in your shell. The findings, reasoning and risks of all 18 masters (fund readings included), the consensus notes, the abstention and "no consensus" notes, the ETF health check and the `augur report` Markdown report come out in English.
- The MCP tools `augur_analyze`, `augur_consensus`, `augur_debate` and `augur_committee` take a `lang` argument. The dashboard sends its UI language automatically (Japanese and Korean show English for now). JSON output includes `lang`.
- Without `--lang` or `AUGUR_LANG` the output is Chinese, byte for byte the same as v14.1.
- The masters with Chinese names appear as Dan Bin, Li Lu, Duan Yongping, Zhang Lei and Dayu (BTCdayu) in English.
- Not translated yet: the masters' chat personas and system prompts, the chat bots' own text, the chat model prompts and a few dashboard live channels.

### ETFs: premium history and total returns

- **A-share ETFs** now show a premium/discount history: about the last 58 sessions of NAV from Eastmoney compared with the close on the same day, with the mean, the largest deviation and the number of days beyond 1%. Dividends and splits are handled so they do not show up as a fake discount.
- A new health check flags a **persistent premium or discount**: beyond 1% on at least half of at least 20 sessions. On 2026-12-09 the Nasdaq-100 QDII ETF 513100.SS traded at a mean premium of +16.8%, beyond 1% on all 58 sessions; 510300.SS averaged -0.05%.
- **US and Hong Kong ETFs** now show total returns: year to date, 1 year, and 3 and 5 years annualised (SPY: +6.6%, +6.3%, +17.7%/yr, +10.5%/yr as of 2026-12-07).
- Both appear in `augur fetch`, `augur consensus` and the dashboard ETF card.

### risk-review: a reworded risk is no longer "new + removed"

Risk factors are now paired on their full text, and a reworded risk is listed once as "modified" with how similar it is to last year's text. The section's introductory paragraph is no longer counted as a risk. On Apple's two latest 10-Ks the result went from 4 new / 3 removed (with the intro marked critical) to 1 new (the AI risk), 0 removed, 21 modified and 7 unchanged.

### Data, backtests and records

- **Daily change is now filled** on live data (it was always 0, so `augur watchlist watch` showed +0.00%). This raises Dayu's data coverage on live runs, so **Dayu counts a little more in the live consensus**.
- Backtest replays now have the 52-week position and the 200-day average, so the fund readings and the rules that read them replay like production.
- VIX and the market regime are now part of the market data; no master reads them yet, so scores do not change.
- History saved before v14.1 that stored a "no consensus" fund as 5.0 is now recognised when it is read.
- **New `augur records prune-funds`**: removes the ETF predictions that versions before v14 recorded as if ETFs were companies, and takes them back out of the masters' accuracy. It only shows what it would remove until you add `--apply`, which backs the files up first.
- The example YAML personas had unit errors (fixed) and now get a note when a built-in master with the same id hides them.

### When upgrading

- If your scripts read `unchanged_risks` from `risk-review`, it now counts only risks whose text is (nearly) unchanged; reworded ones are in `modified_risks`.
- Expect slightly different live consensus scores where Dayu matters, from the daily change now being filled.
- An A-share ETF fetch makes up to 3 extra requests to Eastmoney (cached for 6 hours); a US / HK fund fetch makes one more Yahoo request.
- Stop the dashboard and cron before `augur records prune-funds --apply`.
- Details in the README's "From v14.1 to v14.2" and in [CHANGELOG.md](../../CHANGELOG.md).

### Not done yet

Dayu's daily-move thresholds still assume percent and now never fire (needs recalibration); risk-review finds the wrong Item 1A for some filers (NVDA, MSFT, JPM); no master reads VIX or the market regime yet; no NAV history or tracking error for US / HK ETFs. All listed in the [ROADMAP](../ROADMAP.md) (Chinese).

---

## v14.1.0 — A real ETF consensus, no placeholder 5.0, true-range ATR (2026-11-26)

v14.0 stopped scoring ETFs as companies, but only Dalio applied, so ETFs never got a consensus. This release fills that gap and removes a few misleading numbers.

### ETFs get a real consensus

- Marks, Soros and ARPS gained a fund reading that uses only technical, market and ETF-profile data (price vs. the 50/200-day averages, the 52-week range, RSI, MACD, 20-day volatility), never company financials. With Dalio, 4 of the 18 masters now apply to funds.
- With at least 3 applicable masters an ETF gets a result labelled "Fund consensus": equal weights scaled by data coverage, without the industry weights, learned weights or news-sentiment shift tuned for stocks; no position size, and nothing written to the learning records. Live SPY on 2026-11-26: NEUTRAL, 5.0/10, 43% confidence, 4 of 18 masters.
- When technicals are missing (for example only a manual price), these masters abstain with "fund technicals missing" and the ETF is still WITHHELD. The output lists "rules not applicable to funds" and "fund technicals missing" separately.
- Because ETFs now have a real consensus, watchlist monitoring (`augur watchlist watch`), the dashboard watchlist and `augur cron` alerts can fire on them; a withheld consensus never alerts.

### A withheld consensus never shows as 5.0

In v14.0 a fund without a consensus still showed as "HOLD 5.0" in many places. It now reads WITHHELD or `--` everywhere: dashboard history, signals, watchlist, portfolio, scanner, home page and stock-page trend chart, `augur cron` summaries, the Telegram / Slack / Lark / WeChat bots, built-in skills and the dossier, and the MCP debate tool. The `augur cron` case was a real bug: the 5.0 placeholder cleared the default threshold of 3, so it alerted on funds with no conclusion; `augur watchlist watch --alert-above / --alert-below` had the same problem and is fixed too. Also fixed: the committee page said "0 masters" when none were selected, and CLI tables lost alignment with emoji and CJK text.

### Indicators and backtests closer to reality

- **ATR uses the true range** (daily highs and lows, Wilder smoothing). True ATR is about 1.86x the old approximation, so the Munger and Dalio volatility thresholds were recalibrated on 41 tickers and 10,373 windows (Munger > 3% → > 5.75%, Dalio < 2 / > 5 → < 3.75 / > 9.25), keeping overall trigger rates where they were. **Dalio and Munger scores change for individual tickers**; most visibly, Munger's high-volatility rule now almost never fires on US large caps, HK and A-shares. See the [ATR recalibration note](../research/ATR_RECALIBRATION_2026-11.md) (Chinese).
- **Backtests** now give replayed days the same technical fields as production (before only RSI and MACD, so "MACD above signal" became "MACD above 0" and "price above the average" was always true), over a 63-bar window with a warm-up; missing forward returns are skipped instead of counted as 0. **Backtest and regime-IC numbers therefore differ from earlier versions**, as expected.
- **Learning entry price**: a prediction made after the close (HK 16:00, A-shares 15:00, otherwise New York 16:00) enters at the next session's close instead of a close it had already seen.
- Live SPY's dividend yield read as 100% (yfinance changed the field's unit); no master reads that field, so scores are unaffected.

### When upgrading

- Scripts that parse ETF output: ETFs usually have a signal and score now; don't assume WITHHELD.
- If you compare backtest numbers across versions, re-run your baseline after upgrading.
- Full list: "Upgrading from v14.0 to v14.1" in the README and [CHANGELOG.md](../../CHANGELOG.md).

### Not done yet

Backtest contexts still lack the 52-week position and the 200-day average; compact history records from before v14.1 still store a withheld fund consensus as 5.0; whether 20-day volatility should use sample variance is undecided; persona text is Chinese only; VIX and regime features do not reach persona contexts; funds have no daily change percentage. All listed in the [ROADMAP](../ROADMAP.md) (Chinese).

---

## v14.0.0 — ETF-native analysis, correctness fixes, a clear LLM role (2026-11-26)

This release answers two things: a user asked "can it analyse ETFs?" and "does Augur actually use an LLM?" (Issue #5), and another user pointed out that the RSI formula was wrong (PR #10). Three threads.

### Thread one: ETFs are no longer scored as companies

Before, entering SPY made the 18 masters apply company-financials rules to a fund, which produced conclusions like "small cap" or "gross margin too low". Now `augur fetch / consensus / analyze / report` first recognise an ETF (by yfinance's instrument type for US and HK funds, by code prefix for A-shares) and show an ETF overview: AUM (in USD), expense ratio, yield, NAV and its date, premium/discount, top-10 holdings weight, bid/ask spread and look-through P/E, followed by a health checklist (high expense ratio, AUM small enough to risk closure, premium/discount above 1%, concentrated holdings, wide spread).

The premium/discount always compares against the close on the NAV date. US and HK NAVs come without a date, so it is inferred as the session before the latest bar and marked as inferred; A-share ETF NAVs and their real dates come from Sina's public quote endpoint.

Masters whose rules are built on company financials explicitly **abstain** on a fund and say why. In this release only Dalio's rules apply to funds (decided by a test: change company fields on an ETF and see whose score moves). With fewer than 3 applicable masters there is no consensus: the output says WITHHELD, gives no position size and writes nothing to the learning records. The dashboard stock page has a new ETF card.

### Thread two: calculation errors that biased scores

- **RSI**: it looked only at the last 14 changes (Cutler's RSI); it now uses Wilder smoothing, the industry standard, matching TA-Lib. The seven masters that read RSI score differently. The two tests from PR #10 are in the suite as written, and the fix adds no dependency.
- **Non-USD stocks**: HK and A-share market caps and free cash flow were used as if they were USD, so Tencent looked like a $3 trillion company. Amounts are now converted at the FX rate; Tencent is about $397.5B. Without a rate nothing is converted and the output names the local currency.
- **Dayu's volatility rule** had a unit bug and never fired, so every stock got the "low volatility, size up" bonus; now higher volatility costs more points.
- Also: Thiel counts Google, Meta and Tencent as tech; a neutral verdict sizes the position at 0; `--json` prints pure JSON that scripts can parse directly; the fear/greed gauge is recalibrated (VIX 28 reads as Fear); the backtest page no longer "derives" drawdown and Sharpe from the hit rate.

### Thread three: what Augur does and doesn't do with LLMs

Augur's scoring **does not call any LLM**. It is deterministic rules, so the same inputs give the same scores, which is what makes backtesting possible. LLMs come in two places: through MCP, where an agent such as Claude Code calls Augur and interprets the scores and evidence with its own model (`claude mcp add augur -- augur-mcp`); and the optional persona chat, using an OpenAI-compatible key you configure. The README has a new section, "How Augur uses LLMs". Clean-up: the MCP tool `augur_configure` wrote a setting nothing ever read and is now deprecated; the `[llm]` extra no longer installs the unused `anthropic` package.

### When upgrading

- Scripts that read progress text from stdout with `--json` must read stderr instead.
- Code that reads `MarketContext`: amounts for non-USD instruments are now USD.
- The full list is in the README section "Upgrading from v13 to v14" and in [CHANGELOG.md](../../CHANGELOG.md).

### Not done yet

ATR with true range, ETF premium/discount history and tracking error, more master rules that apply to funds, and a clean-up of ETF learning records written before v14 are listed as v14 deferred items in the [ROADMAP](../ROADMAP.md) (Chinese).

---

## v10.15.0 — Public sync release (2026-07-15)

The last public release was v10.0.0 on 2026-06-29 (Terminal Workspace + 13 MCP tools). This release brings over three and a half weeks of development since then -- it's a lot, organized into four threads.

### Thread one: fundamentals are now real (SEC EDGAR)

The PE, ROE, gross margin, etc. the 18 masters see used to be simplified calculations from yfinance, with historical depth only back to roughly 2022. They now come from the SEC EDGAR system's official filings (real numbers from 10-K/10-Q reports), with historical depth back to roughly 2011 depending on the company (US tickers and US-listed Chinese ADRs only). The same data pull also unlocked two new signals: **insider buying signal** (tracks executives'/directors' real trailing-90-day open-market trades) and **institutional flow signal** (tracks quarterly position changes at Berkshire Hathaway, Renaissance Technologies, Bridgewater, and others). Also new: `augur guidance TICKER` (opt-in, off by default), which uses an LLM to extract management outlook sentiment from the latest filing.

### Thread two: three places that looked like they were working but weren't

- Consensus scores used to be diluted by half through a never-validated stub model -- now off by default.
- The Dashboard's "backtest" page used to default to synthetic, program-generated data -- now defaults to real historical data; synthetic data is still available but requires an explicit opt-in and is clearly labeled.
- The system had always advertised "the masters get more accurate with use," but the learning engine never actually accumulated data -- predictions now persist immediately, with a scheduled job auto-resolving due predictions. Also quietly retired two mechanisms that had no real validation behind them: the always-fake X (Twitter) sentiment weight, and the hand-picked regime-weight multipliers, which real-data validation found didn't help.

### Thread three: new tools

- **`augur doctor [--offline]`**: a one-shot local environment diagnostic -- checks the Python/SSL toolchain for known bad combinations that break yfinance, optional API key configuration, live data-source connectivity, and learning-engine data accumulation progress. Every run also records a connectivity data point locally (`~/.augur/provider_stats.json`), building a 7-day trend so a dead data source surfaces early (this release's own sync run is what caught and documented stooq's dead endpoints, for instance).
- **Weekly real-network data-source smoke test**: a new scheduled GitHub Actions job that runs real connectivity checks automatically.
- **Two new research scripts**: `scripts/factor_attribution.py` (computes real predictive power for each of ~90 named investment factors individually, with a built-in multiple-comparison guard) and `scripts/generate_rolling_ic.py` (fills in the generator script the consensus engine's "dynamically reweight by recent performance" logic had always been missing). The first full real-data runs of both scripts turned up an honest finding: the historical backtest-replay pipeline has never had real historical data for "insider ownership %" or "institutional ownership %," which silently degrades some masters' related judgments in any historical validation -- not a new problem introduced by this release, but the first time it's been systematically found and documented, and there's currently no free data source to fix it with. See `docs/FACTOR_ATTRIBUTION_FINDINGS_2026-07.md` for the full writeup.

### Thread four: engineering health

`cli.py` (1476 lines) and the old `dashboard/` God file (4338 lines) have both been split into focused modules; a real packaging bug -- `pip install` producing a package missing the entire dashboard directory -- was found and fixed with a regression test. Right before this sync, an additional real bug was found and fixed: an avatar-image path miscalculated by one directory level during that refactor, 404-ing every persona avatar site-wide -- no existing test caught it; it only surfaced from actually opening the app in a real browser.

### Test coverage

2461 tests passing (2136 at the time of the v10.0.0 release).

---

## v10.14.0 — rolling_ic.json generator (2026-07-14)

The consensus engine has always had a "dynamically reweight masters by
recent performance" blend, but there was never actually a script that
generated the data file it reads -- so that logic has been silently
no-opping since it shipped, the exact same situation as the diversity-
penalty feature before its own fix (code waiting on a file nobody ever
generated). This release adds that generator: it computes each master's
real "how accurate were recent predictions" score from historical data and
writes it as a weights file. Whether these weights actually improve
consensus quality hasn't been validated with a before/after comparison yet
-- writing the file just stops the logic from being inert, it doesn't by
itself prove the blend helps.

## v10.13.0 — Factor-level attribution analysis (research script) (2026-07-14)

The 18 masters each carry roughly 70-90 named judgment factors under the
hood (Buffett's "moat", Graham's "margin of safety"), but nobody had
systematically checked which of these actually predict future returns
versus which just sound plausible. This release adds a research script
that computes a cross-sectional predictive-power score (rank-IC) for each
factor individually against real historical filing data, with a built-in
"check both halves of the window separately" safeguard -- only factors
that agree in direction and clear a minimum strength in both halves count
as stable candidates; everything else, even if it looks strong over the
whole window, gets explicitly flagged as "possibly coincidence, not a
conclusion." This discipline exists because the project got burned by
exactly this trap before: the regime-weight multipliers looked fine over
one full window and only fell apart once checked half-by-half.

This is a research script (`scripts/factor_attribution.py`), not a feature
wired into the automatic analysis pipeline -- it's run manually, and a
full real-data run takes tens of minutes.

## v10.12.0 — Weekly real-network data-source smoke test (2026-07-14)

The stooq data-source breakage found earlier (2026-07-09) was pure luck --
noticed by hand while debugging something else. This release adds a
GitHub Actions job that runs every Monday and makes real network requests
against SEC EDGAR and yfinance: an EDGAR failure fails the job (SEC rarely
rate-limits CI runner IPs, so a failure there is a real signal); a yfinance
failure only warns without failing the job (Yahoo Finance blocking/
rate-limiting cloud IP ranges is common enough that failing the build on it
would just create alert fatigue, not catch real regressions). Breakage like
this should now surface on its own instead of depending on luck.

## v10.11.0 — Data-source connectivity history (2026-07-12)

The previous release's `augur doctor` could only show whether a data source was reachable *right now*, with no trend. This release has every `augur doctor` run record that probe's outcome to a small local history file (`~/.augur/provider_stats.json`, local-only, nothing phoned home), keeping the last 7 days. A dead endpoint like stooq's would now show up in `augur doctor`'s output as "0/7 reachable this week" instead of requiring someone to notice by accident.

## v10.10.0 — augur doctor environment check (2026-07-12)

Diagnosing local environment problems used to be guesswork -- in fact, development on the previous release ran straight into one: a machine whose Python was linked against Apple's LibreSSL instead of real OpenSSL, which silently broke every yfinance request with no indication of why, and took manual step-by-step digging to track down. This release adds an `augur doctor` command that checks for exactly this class of problem in one shot:

- Whether the Python/SSL toolchain is a known-bad combination for yfinance (with a fix suggestion)
- Whether optional config like FINNHUB / Alpha Vantage / OpenAI keys and the EDGAR contact email are set
- Whether each data source (yfinance / finnhub / alphavantage / stooq) is actually reachable right now
- How many predictions the learning engine has accumulated and how many have been resolved

Pass `--offline` to skip the network checks.

## v10.9.0 — Credibility overhaul + real SEC EDGAR data (2026-07-09)

No flashy new UI in this release — instead, a top-to-bottom pass on "how much should you actually trust these 18 masters' scores," from the consensus math itself, to whether the learning loop was ever really learning, to whether the fundamentals feeding every persona were real. Everything that could be verified against real data was.

### Consensus scores are no longer quietly diluted by half

A default-on "MetaModel" used to blend the masters' carefully weighted score 50/50 with a plain median — cutting the weight of their actual judgment in half, and it had never been validated as an improvement in the first place. That default weight is now zero, so the consensus score you see actually reflects the weighting differences between masters.

### Backtests no longer default to fake data

The Dashboard's Backtest page and the `augur backtest` CLI command used to default to programmatically generated synthetic data that looked like a real backtest result but wasn't. Real historical data is now the default; synthetic data is still available but requires an explicit `--demo` flag and is clearly labeled "demo data, not counted on the leaderboard."

### The learning loop actually accumulates data now

Augur has advertised "the masters get more accurate the more you use it" since v8, but the underlying learning mechanism never actually accumulated real data — predictions weren't persisted, and nothing ever checked back on what actually happened. Predictions are now persisted immediately, and a scheduled job automatically resolves predictions once they're due. Starting today, you'll see the first real "prediction accuracy" numbers in roughly 30 days.

### SEC EDGAR: real filings, not simplified ratios

The PE, ROE, gross margin, etc. that all 18 masters see used to come from yfinance's simplified calculations. They now come from the U.S. Securities and Exchange Commission's official EDGAR filings (real numbers straight out of 10-K/10-Q reports), with historical depth extended from roughly 2022 back to around 2011 depending on the company. This doesn't change how you call `augur analyze`/`augur consensus` — just how real the numbers behind it are. (US-listed tickers and US-listed Chinese ADRs only; A-shares, Hong Kong stocks, and crypto are unaffected and keep using the existing data source.)

The same SEC pipeline also unlocks two new signals every master can optionally draw on:

- **Insider buying signal**: tracks executives'/directors' real open-market buy/sell activity over the trailing 90 days (excluding RSU vesting and tax-withholding noise), with clustered buying amplified.
- **Institutional flow signal**: tracks quarter-over-quarter position changes at well-known institutions like Berkshire Hathaway, Renaissance Technologies, and Bridgewater Associates.

### New (opt-in): AI reads the filing and extracts management's outlook

New `augur guidance TICKER` command: an LLM reads the "Management's Discussion and Analysis" section of a company's latest 10-K/10-Q and extracts management's outlook sentiment (positive/negative/neutral), any explicit forward guidance numbers, and notable risk-factor language. Since this makes real, billable LLM API calls, it's **off by default** — set `AUGUR_EDGAR_GUIDANCE_EXTRACTION=1` to opt in, and it only ever runs when you explicitly call it (no automatic runs, no push notifications).

### Sentiment analysis fix

The "X (Twitter)" component of social sentiment analysis had always been a fake placeholder (X's API access was never actually available) but still carried a 20% weight in the score. It's now fully removed from the calculation; StockTwits and Reddit (the two real data sources) absorb that weight proportionally.

### Regime weights: honestly retired after validation

Earlier versions had a set of hand-picked rules for shifting master weights based on bull/bear market regime (e.g. "trust Howard Marks more in a bear market"), and those specific numbers had never been validated against real historical data. A real out-of-sample validation across 4 years and 37 stocks was run using the new SEC data, and the honest finding was: **no clear benefit observed**. Rather than keep an unvalidated rule quietly shaping your consensus score, it's been disabled.

### Internal engineering health

The CLI (`cli.py`) was split from a single 1476-line file into 9 purpose-grouped modules. Purely internal — doesn't change how any command is used.

---

## v10.0.0 — Public launch (2026-06-29)

This is the first official public release of **Augur v10**. The v8.2→v10.0 jump is a full-stack upgrade.

### Terminal Workspace (Bloomberg Terminal style)

The `/settings` page gains a complete layout system so you can make the Dashboard your own:

- **4 layout presets**: `analyst` (default, full features) / `trader` (minimal, fastest signal) / `committee` (committee-centric) / `minimal` (most nav hidden). Switching preset changes the default landing page, Ticker Tape toggle, and which nav items are visible.
- **Multiple named profiles**: save several workspace configs and switch between them without losing the others — e.g. "day trading" and "weekend deep research" can be completely different setups.
- **Enabled-master subset**: tick only the masters you trust in Settings; the consensus system renormalizes weights among only those masters — not a simple equal split, but a proper redistribution.
- **Committee preset bound to profile**: switching profiles also switches your default committee lineup.
- Persisted in `~/.augur/workspace.yaml`, with export/import — take your setup to a new machine.

### Agents can operate your terminal

Any MCP client (Claude Desktop, Hermes, OpenClaw, Claude Code) can now read and modify your workspace config directly — no manual Dashboard clicks needed:

- `mcp_augur_workspace_get` — read your current terminal layout and enabled masters
- `mcp_augur_workspace_set` — let an agent switch your preset, update your committee lineup, etc.
- `mcp_augur_workspace_profiles` — list, create, delete, switch profiles

### `augur_workflow` — full analysis chain in one call

```bash
augur workflow NVDA --steps fetch,analyze,consensus,committee
```

Or via MCP: `mcp_augur_workflow`. A single call chains `fetch → analyze → consensus → committee → debate → sentiment`. Any step that fails records its error and the chain continues. Default steps follow your layout preset — `trader` mode defaults to `fetch,consensus` only (faster), `committee` mode adds `committee`.

### WebSocket real-time streaming

- **`/ws/workspace`**: get the current workspace state on connect, then live-push updates whenever any client (Dashboard or MCP) changes the config.
- **`/ws/workflow`**: per-step progress — `step_start`, `step_done` (with results), `done`.

### 13 MCP tools (3 new workspace tools added in v10)

Full list: analyze, consensus, committee, debate, fetch, sentiment, list_personas, configure, create_persona, workflow, **workspace_get, workspace_set, workspace_profiles**.

### 19 Hermes Skills + augur-terminal meta-skill

Each master has its own Hermes skill. Chinese masters respond in Chinese. New: `augur-terminal` meta-skill as a unified entry point for the full Bloomberg-style terminal (all 13 tools, 15 pages, 4 presets). New: `committee.yaml` Hermes agent for the Committee Chair role.

### Dashboard improvements

- 4-language i18n (zh/en/ja/ko), keyboard shortcuts panel (`?`), PWA installable
- History 52-week heatmap (GitHub style), Optimizer efficient frontier
- CSV export on all main pages, WebSocket-driven Ticker Tape

### Consensus engine

Industry-matrix weights, regime routing (hysteresis + confirmation), point-in-time fundamentals (no look-ahead), MetaModel blending, probability calibration, rolling IC.

### Test coverage

2136 tests passing.

---

## v10.16.9 — OOS Validation (internal, included in v10.0.0)

## What this update fixes

v10.16.8 resolved whether regime detection (bull/bear/sideways crossed with high/low volatility) could flip-flop from a single noisy day. It explicitly left the second half of that gate open: "whether the hand-picked `_REGIME_ADJUSTMENTS` multipliers themselves actually help has never been validated — left for a later P2-4."

This release (v10.16.9) is that validation: in a bear, high-vol market the system boosts Howard Marks's weight and dials down certain growth-style agents' weights. Do those hand-picked numbers, run against real historical data, actually make the consensus's predictions better?

**A more basic problem turned up first.** Before any validation could run, it became clear that historical backtest replay had never fed any day real fundamentals data (PE, PB, ROE, etc.) — those fields stayed at 0 for every single historical day. Value-style agents like Marks and Graham score primarily off those fundamentals. Feeding them a constant 0 pins their score to a constant — and a constant score's rank never moves no matter how it's reweighted. In other words, before this fix, "does regime weighting help" was not a question the system could actually answer — testing it would have looked like testing something, while testing nothing.

This release first adds real, look-ahead-safe historical fundamentals data (see "point-in-time fundamentals" below), then runs the actual validation on top of it.

## What the validation found

**Result: across 37 stocks and roughly 4.4 years of out-of-sample data, the regime-weighted consensus showed no clear, consistent improvement over a flat equal-weight consensus — the size and direction of the effect was small and inconsistent across all five regime buckets.**

This is not a claim that the hand-picked weights are "wrong," nor that they're "validated" — it's the first time this was honestly measured, and the honest result is a wash. Whether to keep, retune, or drop these multipliers is a product decision left for later; this release doesn't make that call.

A per-agent cross-sectional IC breakdown gives a finer directional read: in those 9 bear-high-vol days, Benjamin Graham's cross-sectional IC was +0.086 (consistent with the hypothesis that Graham's value framework works in bear markets), while Howard Marks was −0.030 (counter to the hypothesis for these specific 9 days). This is not a general claim about either agent — it's what happened in those two specific market episodes. The statistically meaningful bucket is SIDEWAYS (n=746), where the delta between regime-weighted and flat consensus is +0.0009, essentially zero.

One caveat worth calling out specifically: the bear-market, high-volatility bucket has very few qualifying days — across the 37-stock universe, only 9 trading days had at least 5 stocks with real point-in-time fundamentals available on a day classified as bear-high-vol — and those 9 days aren't spread out; they cluster into two short historical episodes (the August 2024 yen-carry-unwind selloff, and the April 2025 tariff-shock selloff). A confidence interval computed on a sample like that is a mechanical number, not statistically meaningful evidence — it can only be read as "directionally, this is what happened in those two specific weeks," not generalized into a claim about bear markets overall. The 2022 bear market is not covered at all — FY2022 annual filings only become available (with the 90-day lag) around late March 2023, after the bear market had ended.

## What's fixed (two bugs found along the way)

- **Point-in-time fundamentals**: added a new fundamentals lookup specifically for historical backtest replay — given a stock and a historical date, it returns only the financial-statement data that would actually have been publicly available as of that date (annual filings are conservatively assumed to need 90 days after fiscal year-end before they're "available," since real per-filing dates aren't accessible in this environment). If no filing is yet available for a given date, that day is dropped outright rather than silently filled with zeros.
- **Bug 1: Yahoo Finance's oldest retained annual data column is sometimes entirely empty, but this used to be mistaken for real data.** Once an annual statement column ages out of Yahoo Finance's full retention window, every value in that column goes blank (NaN) — but the column's date label is still there. The old logic only checked whether that date label passed the 90-day lag rule, not whether the column actually contained any real numbers — so for some historical dates, the system would "successfully" return a complete set of all-zero fundamentals instead of correctly flagging the day as having insufficient data. This is exactly the same problem described above in a different guise: the whole point was to avoid look-ahead and avoid faking zeros, and this specific edge case slipped past both protections. Fixed by requiring at least one core financial figure to be a real, non-blank number before treating a period as "available."
- **Bug 2: Yahoo Finance's API itself occasionally returns an empty result for no good reason, and the old logic would permanently remember that empty result as the truth.** Direct testing showed that three back-to-back, fresh-process requests for the same stock's data returned valid numbers twice and a completely empty result once — i.e., this is a real, occasional flakiness on Yahoo Finance's end, not a bug in how the request was made. But the old design fetched each stock's statements exactly once per run and cached whatever came back, permanently. If that one fetch happened to land on the empty response, that stock would be wrongly treated as having no financial data for the rest of that run. Fixed by retrying a few times before accepting and permanently caching an empty result as genuine.

## Test status

- New: `tests/test_pit_fundamentals.py`, 16 tests, all offline/deterministic (no network), all passing.
- Full suite: **2104 tests passing**, 0 failures (run both before and after this work to confirm no regressions).

## What this release does NOT conclude

- It does not render a final verdict on whether regime weighting should be kept, changed, or removed — that's a product decision; this release's job was only to deliver the data and the validation honestly.
- The bear-market, high-volatility result specifically is backed by limited evidence (two short historical episodes, 9 trading days) and should be read as a directional observation about those two periods, not a general statement about how bear markets should be weighted.

See [CHANGELOG.md](../../CHANGELOG.md) for the full technical change log.
