# Changelog

All notable changes to augur-agents are documented in this file.

## [15.1.0] - 2026-12-17 The time machine covers A-shares and Hong Kong (technical half panel)

Default scores do not change: on frozen contexts for AAPL, MSFT, NVDA, JPM,
KO, XOM, 600519.SS, 0700.HK, SPY and BTC-USD every persona and consensus
score, signal and confidence is bit-identical to v15.0.1.

**One breaking change for reverse-proxy users:** the WebSocket endpoints now
check `Origin`. Pass the browser's `Host` in **both** nginx locations, or
live analysis and workspace sync are refused:

```nginx
location /    { proxy_pass http://127.0.0.1:8000; proxy_set_header Host $http_host; ... }
location /ws/ { proxy_pass http://127.0.0.1:8000; proxy_set_header Host $http_host; ... }
```

Full block and the verification record: [docs/self-hosted-guide.md](docs/self-hosted-guide.md),
[docs/SECURITY.md](docs/SECURITY.md) (v15.1 section; Japanese and Korean in `docs/ja/`, `docs/ko/`).

### Time machine: A-shares and Hong Kong (technical half panel)

v15 gave A-share and Hong Kong companies only the price and the returns
afterwards: there is no free filings source queryable by filing date, like
SEC companyfacts. v15.1 does the honest half. Only the bars known on D are
read; the four masters that read technicals and market state (arps, dalio,
marks, soros) vote; the 14 company masters **abstain** ("abstains: no
point-in-time filings"). Coverage `technical_half_panel`, the same on the
CLI, MCP, REST, the strip and the page.

Fixed samples (dates by a rule fixed in advance: the first trading day of June
2025; comparison = D + 12 months; run on 2026-12-17 with yfinance data; the
abstaining rows and the footer are shortened to `...`):

```
$ augur timemachine 600519.SS --date 2025-06-03 --compare 2026-06-03 --lang en
600519.SS @ 2025-06-03  close 1,509.00 CNY (price actually traded that day)
Technical half panel (no point-in-time filings)

Consensus: neutral  5.4/10  confidence 42%
Market regime that day: not used (US VIX/SPY does not describe non-US markets and usually closes after them)

Masters (4 applicable)
Master                | Signal                             | Score | Did not see
--------------------------------------------------------------------------------
ARPS Crypto/Gold      | neutral                            | 6.2   |
... (14 company masters: "abstains: no point-in-time filings")
Ray Dalio             | neutral                            | 5.7   | sector
Howard Marks          | neutral                            | 5.3   |
George Soros          | neutral                            | 4.6   |

Data not visible on D: pe, pb, roe, ... (all filing fields), sector, industry

What happened next (total return incl. dividends, benchmark 510300.SS)
Horizon | Stock  | Benchmark | Excess
-------------------------------------
1m      | -4.3%  | +3.8%     | -8.1%
3m      | +0.0%  | +17.6%    | -17.5%
6m      | -3.4%  | +20.0%    | -23.5%
12m     | -11.9% | +31.6%    | -43.5%
Benchmark priced in CNY; no currency conversion.

Compared with 2026-06-03
Technical half panel (no point-in-time filings)
Consensus: neutral  5.4/10  confidence 51%
No master changed signal

$ augur timemachine 0700.HK --date 2025-06-02 --compare 2026-06-02 --lang en
0700.HK @ 2025-06-02  close 498.40 HKD (price actually traded that day)
Technical half panel (no point-in-time filings)

Consensus: neutral  5.4/10  confidence 50%
Market regime that day: not used (US VIX/SPY does not describe non-US markets and usually closes after them)

Masters (4 applicable)
Master                | Signal                             | Score | Did not see
--------------------------------------------------------------------------------
ARPS Crypto/Gold      | neutral                            | 6.1   |
... (14 company masters: "abstains: no point-in-time filings")
Ray Dalio             | neutral                            | 6.1   | sector
Howard Marks          | neutral                            | 4.7   |
George Soros          | neutral                            | 4.9   |

Data not visible on D: pe, pb, roe, ... (all filing fields), sector, industry

What happened next (total return incl. dividends, benchmark 2800.HK)
Horizon | Stock  | Benchmark | Excess
-------------------------------------
1m      | +0.6%  | +4.9%     | -4.3%
3m      | +20.5% | +10.9%    | +9.6%
6m      | +23.8% | +14.1%    | +9.7%
12m     | -2.2%  | +15.3%    | -17.5%

Compared with 2026-06-02
Technical half panel (no point-in-time filings)
Consensus: neutral  6.7/10  confidence 60%
Masters whose signal changed (2)
  Ray Dalio: neutral -> bullish (+2.0)
  Howard Marks: neutral -> bullish (+3.0)
```

Both read neutral on D; afterwards one lagged its benchmark by a wide margin
and the other led, then lagged. **A single example says nothing about whether
the rules work**; a half panel is not a full reading and is not comparable
with a US full panel.

- An abstention is not a neutral reading: in the JSON an abstaining master
  has `signal: "abstain"`, `score` / `confidence` `null`, `abstain_reason`
  (`no_pit_filings`, `fund_data_missing`) and `abstain_text`. This applies on
  every time-machine path (it used to be `"neutral"` with `applicable: false`).
- The US VIX/SPY market regime is not used for **any non-US listing or
  index** (A-shares, Hong Kong, `.T`, `.DE`, `.L`, `^HSI`, `^N225` ...): its
  bar dated D closes after those markets and does not describe them.
  `consensus.regime` is `null`, `regime_not_applied` is `true`. On the
  technical path the regime never moved a score.
- `^HSI` is benchmarked against 2800.HK and `^HSCE` against 2828.HK (was SPY).
- A Hong Kong listing whose instrument type Yahoo did not report is withheld
  (`withheld_type_unknown`) rather than read as a stock: HK ETFs have no code
  rule to tell them from companies.
- No sector or profile fetch for the half panel (today's classification is not
  the one at the time); technical readings get their own weights footnote.
- `augur timemachine --strip --benchmark X` lists X's closes next to the price
  (`benchmark_prices` in the JSON, `?benchmark=` on REST); `--benchmark` used
  to be ignored with `--strip`.

### Research loop from the CLI

Theses, research questions, prior guidance and decisions could only be created
from the dashboard, so `augur cycle` could not reach "ready" from the command
line. New subcommands (the top-level command count stays 39):

```
augur records thesis add|list|status
augur records questions add|answer|list
augur records guidance add|list
augur records decisions record
```

- One code path for the dashboard and the CLI (`augur.research_records`):
  same ticker rule, action whitelist, length limits and audit-log entry.
  Whitespace-only thesis statements are rejected everywhere.
- Runs now carry **claim ids**: `augur workflow` (a `claims` step) and the
  `personas.analyze` skill record one claim per persona key finding
  (`cl_` + 12 hex, stable for the same text). `records citations report` and
  `records comments add claim ...` check the id; runs saved before v15.1 have
  none and are still accepted with a note.
- An end-to-end test walks workflow → thesis → guidance → decision → `cycle`
  ready in an empty data directory using only the CLI. Walkthrough:
  [docs/RESEARCH_LOOP.md](docs/RESEARCH_LOOP.md) (en, ja, ko in `docs/en|ja|ko/`).
- The dashboard now reads these stores on every request. It used to cache them
  for the life of the server, so CLI records did not show and the next
  dashboard write saved a stale copy over them (found in the release review).

### Security follow-ups

- **`/ws/*` checks `Origin`** with the same rule as cross-site writes:
  same origin (`Host` / `X-Forwarded-Host`) or an allowed CORS origin;
  `Origin: null` and other sites are closed with 1008. Clients that send no
  `Origin` (scripts) are not affected. See the reverse-proxy note above.
- **Settings GETs never return secrets.** `/api/notifications/config` and
  `/api/cron/config` return `{"set": true, "last4": ...}`; `/api/config` masks
  webhook URLs, short values and nested key maps too; `/api/config/export`
  redacts unless `?include_secrets=1`.
- **Writes merge.** An omitted, blank, `null`, `***…` or read-back
  `{"set": true}` secret keeps the stored value; `{"set": false}` clears it.
  This also fixes saves from the signals page or one settings channel wiping
  the other tokens. `/api/config/import` merges notifications into the stored
  settings (data-dir file and config.yaml), not config.yaml alone.
- The pre-v15.0.1 `<install dir>/config/notifications.yaml` is copied once to
  `<data dir>/notifications.yaml` (0600) and never written; the log and the
  settings / signals pages say to delete it.
- `AUGUR_CORS_ORIGINS=""` (set but empty) now means no cross-origin access at
  all; unset keeps the local-origins default. The deprecated
  `AUGUR_CORS_ALLOW_ORIGINS` is read only while `AUGUR_CORS_ORIGINS` is unset.
- The static XSS sweep covers `innerHTML` / `insertAdjacentHTML` sinks without
  an HTML literal, multi-line concatenations and `.replace()` after `t()`.
- Checked behind a real nginx reverse proxy (old guide config: same-origin
  writes and WebSockets 403; new config: 200 / 101; foreign origins 403 in
  both).

### Dashboard in Japanese and Korean

- ja and ko catalogs complete (every en key, matching placeholders; a test
  enforces it for all four languages). 260 strings that were hard-coded
  English in twelve pages (optimizer, login / register, scorecard, thesis
  journal, valuation lab, earnings queue, inbox, chat, home, personas, create
  persona) now come from the catalog, including the earnings dossier
  internals and the CONFIRMED / ESTIMATED badges.
- Number units and relative times per language (億/万, 억/만; no more 亿/万
  and 分钟前 in ja / ko).
- Server-supplied names (markets, sectors, providers) are still English or
  Chinese in ja / ko.

### Valuation and currency

- **Non-USD 10-K filers** (for example Imperial Oil, CAD): EDGAR amounts and
  per-share fields (FCF, revenue, P/E, P/B, P/S) are no longer used as USD;
  the provider's FX-converted values are kept and the data-source line says
  `10-K in CAD`. Ratios (ROE, margins, debt ratio) still come from EDGAR.
  **Scores of such filers can change**; USD filers are unaffected.
- `fundamentals_source` is `edgar` only for the fields EDGAR supplied; the
  valuation CLI labels FCF as `operating cash flow - capex, latest 10-K`,
  `provider free cash flow` or `as given`, and no longer calls it levered.
- Filing-delta evidence carries the filing currency.

### Cold start

First US-company lookup in the time machine: the split history is fetched
alongside the SEC downloads; an expired ticker map is served at once and
refreshed in the background; `augur serve` warms the ticker map at start.
Interleaved measurement (AAPL, MSFT, NVDA × 5, fresh data directory each run,
whole CLI process): **median 7.5 s → 6.45 s** (v15.0.1 6.2–12.5 s, v15.1
5.2–10.0 s). What is left is network-bound (ticker map → companyfacts on
sec.gov), so a slow network still takes it past 8 s.

### Smaller fixes

- A custom persona named like a real investor (`cathie-wood`) no longer
  picks up that investor's persona document.
- MCP: `debt_ratio` or `fcf` given alone count as manual metrics.
- Dashboard: signal labels escaped once (`signalText` / `signalLabel`);
  valuation page reads `rate_labels`; 98 shadowed duplicate zh / en keys
  removed; placeholders in saved-view and inbox labels are filled literally.
- Removed dead code: `RiskManager.apply_veto`, `registry._custom_persona_dir`.

### Migration

| Change | Before | Now | What to do |
|---|---|---|---|
| WebSocket `/ws/*` | any origin | foreign / `null` `Origin` closed (1008) | **Reverse proxy: `proxy_set_header Host $http_host;` in `location /` and `location /ws/`** |
| Notification / cron settings GET | token values | `{"set", "last4"}` | Scripts read `<data dir>/notifications.yaml` or `/api/config/export?include_secrets=1` |
| `/api/config/export` | secrets included | redacted | Add `?include_secrets=1` for a full backup |
| Settings writes | replace the section | merge; `{"set": false}` clears | Send only what changes |
| Legacy `config/notifications.yaml` | read in place | copied once to the data dir, notice shown | Delete the old file |
| `AUGUR_CORS_ORIGINS=""` | same as unset (local origins) | no cross-origin access | Unset the variable for the old behaviour |
| `AUGUR_CORS_ALLOW_ORIGINS` (deprecated) | read alongside | read only when `AUGUR_CORS_ORIGINS` is unset, warns | Rename to `AUGUR_CORS_ORIGINS` |
| Time machine, A-share / HK company | price only (`withheld_no_pit_fundamentals`) | `technical_half_panel` reading | Key on `coverage`; expect 4 voters |
| Time machine abstaining master | `signal: "neutral"`, `applicable: false` | `signal: "abstain"` + `abstain_reason`, `abstain_text` | Treat `"abstain"` as no vote |
| Time machine regime, non-US listings and indices | US VIX/SPY | not used (`regime: null`, `regime_not_applied: true`) | None (no score changes) |
| Time machine benchmark for `^HSI` / `^HSCE` | SPY | 2800.HK / 2828.HK | None |
| HK listing with no instrument type from Yahoo | read as a stock | `withheld_type_unknown` | Retry later |
| Time machine weights footnote for technical readings | equity note | `weights_note` technical wording | None |
| `--strip --benchmark` | benchmark ignored | `benchmark`, `benchmark_prices` (`benchmark_error`) | None |
| Run bundles | no claim ids | `claims` step / `claims` output | Old runs still accepted with a note |
| `records citations report`, `records comments add claim` | id never checked | unknown id → exit 1 (runs since v15.1) | Use ids from the run |
| Thesis statement | whitespace accepted | rejected (422 / exit 1) | None |
| Research-record stores in the dashboard | cached per server | read per request | None |
| Non-USD 10-K filers | EDGAR amounts used as USD | provider FX values for amounts / per-share | Expect different P/E, P/B, P/S, FCF and scores for such filers |
| Valuation CLI FCF label | "levered" | source named | Parse the number, not the label |
| SEC ticker map older than 7 days | blocking re-download | served, refreshed in the background | None |
| Custom persona with a real investor's id | loaded that investor's document | no document | None |
| MCP `debt_ratio` / `fcf` alone | ignored (live fetch) | manual metrics | Send all manual metrics you mean |
| `RiskManager.apply_veto`, `registry._custom_persona_dir` | present (unused) | removed | None |

### Known limitations

- The half panel is not a full reading: 14 of 18 masters cannot take part
  without point-in-time filings for A-shares and Hong Kong.
- Other non-US listings (`.T`, `.DE` ...) are still withheld in the time
  machine (no point-in-time filings source) and keep SPY as the default
  benchmark.
- A US index symbol missing from the built-in list is treated as non-US for
  the regime note (the score is not affected).
- Cold start is network-bound: a slow link to sec.gov still exceeds 8 s.
- `records` validation messages are English inside a localized wrapper.
- The research-record stores are not locked across processes: the dashboard
  and the CLI writing in the same instant can still lose one write.
- The Origin checks trust `Host`; DNS rebinding is not defended against. Keep
  the server on localhost or behind an authenticating proxy.
- In ja / ko, server-supplied names (markets, sectors, providers) are not
  translated; `augur` CLI text is zh / en only.

## [15.0.1] - 2026-12-17 Security fixes, and the numbers made consistent

**Upgrade if you ever opened the dashboard or the REST API to anything other
than your own machine.** v15.0.0 and earlier had stored XSS on two dashboard
pages, answered cross-origin requests from any web page, and wrote bot tokens
inside the install directory. Details and steps: [docs/SECURITY.md](docs/SECURITY.md)
(Japanese and Korean translations in `docs/ja/`, `docs/ko/`).

### Security

- **Stored XSS on `/thesis` and `/compare`.** Thesis statements, decisions and
  questions (`/api/thesis/create`, `/api/decisions/record`,
  `/api/questions/add`) and custom persona names and weight keys
  (`/api/custom-persona`, shown on `/compare`) were put into the page as HTML.
  Anyone who could write to the server could run script in the browser of
  whoever opened those pages. Every template now escapes server data
  (`escapeHtml`, `jsArg` for inline handlers, `encodeURIComponent` for URLs),
  `renderMarkdown` escapes its input, the write APIs validate tickers, actions
  and lengths, and persona names / weight keys may not contain `` < > " ` ``.
  `tests/test_dashboard_xss_sweep.py` scans every template.
- **CORS default `*` → local origins only** (dashboard and REST API). Before,
  any web page could read the responses of the unauthenticated local server
  (portfolio, notification settings with bot tokens). `AUGUR_CORS_ORIGINS`
  sets other origins; `*` must now be explicit.
- **Cross-site writes refused.** CORS hides responses but does not stop a
  `text/plain` POST, so any page could still change settings (for example
  point the alert webhook elsewhere, or overwrite config through
  `/api/config/import`). POST / PUT / PATCH / DELETE from a browser whose
  `Origin` is neither the server itself nor an allowed CORS origin, or with
  `Sec-Fetch-Site: cross-site`, now get 403 `cross_site_request`. curl,
  scripts and MCP clients are not affected.
- **Secrets file location.** Notification settings (bot tokens) were written
  to `<install dir>/config/notifications.yaml` (in a git checkout:
  `src/config/notifications.yaml`, easy to commit by mistake). They are now
  written to `<data dir>/notifications.yaml` with mode 0600; `config.yaml` is
  saved 0600 too. Custom personas moved from the package directory to
  `<data dir>/personas/custom/`. Old locations are still read, never written.
- `/api/export` PDF escapes the title, headers, cells and parameters
  (weasyprint fetches resources named in the HTML); the dashboard's fallback
  error page escapes its text; persona ids cannot end in a newline; a custom
  persona cannot take a built-in id (dashboard and MCP).

**Who should act**

- You exposed the dashboard or `augur serve` beyond localhost (LAN, port
  forward, internet): upgrade, look through your thesis journal, decisions,
  questions and custom personas for entries you did not write, and rotate the
  bot tokens in your notification settings.
- You saved notification settings from the dashboard: delete the old
  `src/config/notifications.yaml` (or `<install dir>/config/notifications.yaml`);
  the new file is `<data dir>/notifications.yaml`.

### Numbers

- **One rounding rule.** Shown scores round half-up on their decimal form
  (`augur.rounding`; dashboard `augurFixed`) in the CLI, MCP, reports, time
  machine, dashboard and bots: 2.25 → 2.3 everywhere (Python printed 2.2, the
  dashboard 2.3). Includes the report's debate, school-average and dispersion
  lines and the dashboard's factor bars.
- **A consensus score never contradicts its signal** on any surface
  (6.9909 NEUTRAL shows 6.99, not 7.0; the dashboard now has the same
  last-resort truncation as the CLI, 6.99996 → 6.9999).
- **Report grade from one source.** The `/report` page and the stock page
  show the grade printed in the report (cutoffs 8.5 / 7.5 / 6.5 / 5.5 / 4.5 /
  3.0); the page used 8 / 7 / 6 / 5 / 4 and could show a different letter.
- **Live free cash flow from the 10-K** (operating cash flow − capex) instead
  of Yahoo's `freeCashflow`, labelled with its basis: AAPL $105.7B →
  $136.1B, MSFT $3.0B → $67.0B. `augur valuation AAPL` now auto-fills
  $136.1B and gives $161.06 per share (FCFE).
- Annual financials use the same share-count preference as the replay
  (cover shares, then outstanding, then diluted weighted; never issued).
- EDGAR gross profit (revenue − cost of revenue) and total liabilities
  (assets − equity) are derived when a filer does not tag them (GOOGL, AMZN,
  WMT); they also reach the backtest and the live overlay (`derived` marks
  them).
- Gas utilities are utilities; RiskManager's size multiplier is applied
  (it only shrinks a position).
- Backtest records match canonical tickers (`600519` = `600519.SS`); eval and
  the leaderboard say how many demo / untagged records were left out.
- The wheel ships `agent_correlation.json` and the persona documents, so the
  diversity penalty is the same installed as in a checkout (it was off in the
  wheel).

### Valuation Lab

- FCFE by default, like `augur valuation`, with an FCFE / FCFF selector,
  "discount rate" labels and the matching hints; zh / en / ja / ko.
- API: `method`, `discount_rate`, `rate_min` / `rate_max`; `wacc*` stay as
  deprecated aliases until v16. A request with `net_debt` and no `method`
  is treated as FCFF, so v15.0.0 clients get the same numbers.

### Time machine

- `augur timemachine --strip`: the consensus on each month's first trading
  day, same as `/api/timemachine/{ticker}/strip`.
- Funds skip SEC companyfacts and the ticker map (SPY cold start about
  2–3 s); non-SEC stocks skip the market regime; package exports load lazily
  (a threaded first import could deadlock).

### Surfaces and wording

- An index is called an index (WITHHELD (index), "index consensus" in
  `workflow` / `monitor`), MCP accepts `asset_type=crypto`, and every surface
  reads the asset class the engine decided.
- MCP and CLI reject NaN / infinite / negative manual metrics like the REST
  API; MCP also checks `rsi` (0–100), `volatility_20d`, `short_interest`,
  `volume`. A NaN persona weight is rejected.
- `/inbox` loads real events (it showed hard-coded samples as news);
  `no_usable_weight` / `no_personas` withholds are explained on the stock
  page; `/health` and MCP report the package version; the bots use
  localized master names; the change ledger says its run-date labels are
  calendar quarters (`period_basis`); `report from-run` markdown hides the
  `kelly_pct` alias (JSON keeps it).
- `earnings-prep` declares every host its data chain can reach
  (finance.yahoo.com, sec.gov, finnhub.io, alphavantage.co, and the A-share
  fund NAV hosts) and no longer lists stooq.com.
- Deleting a custom persona file that shadowed a built-in id no longer
  unregisters the built-in master.

### Docs

- Korean README; Japanese and Korean translations of the quick start, time
  machine, no-data, consensus scoring, backtest metrics, security, risk
  review, data sources and agent guide, with a glossary.
- v15 screenshots in one frame; the Valuation Lab, report, cycle,
  earnings-prep and filing-delta shots retaken on this version.
- The MSFT "majority vote vs score signal" figure is one number everywhere:
  159 of 365 days (43.6%), rerun on 2026-12-17; it compares against the
  as-of consensus score (no sentiment shift).
- The backtest fund rule is documented as a coverage-weighted vote of the
  masters' signals; the live fund consensus reads its signal off the score.

### Migration

| Change | Before | Now | What to do |
|---|---|---|---|
| CORS default | `*` | local origins only | Set `AUGUR_CORS_ORIGINS` for other front ends (`*` explicitly if needed) |
| Browser writes from other sites | accepted | 403 `cross_site_request` | Behind a reverse proxy, pass `Host` (or `X-Forwarded-Host`) or list the public origin in `AUGUR_CORS_ORIGINS`; same for a front end on another origin |
| Notification settings file | `<install dir>/config/notifications.yaml` | `<data dir>/notifications.yaml` (0600) | Delete the old file; rotate tokens if exposed |
| Custom personas | `<install dir>/personas/custom/` | `<data dir>/personas/custom/` (old dirs still read) | Move old YAML files; built-in ids are refused |
| Persona names / weight keys | any text | no `` < > " ` `` or control characters; weights finite in [0, 1] | Rename offending personas |
| Journal APIs | any ticker / action / length | validated (400) | Send watchlist-style tickers, buy / sell / hold / wait |
| Manual metrics (CLI / MCP) | NaN, inf, negatives scored | rejected (CLI exit 1, MCP error text) | Omit a metric instead of sending NaN |
| Shown scores | Python half-to-even, dashboard toFixed | half-up on the decimal form everywhere | Parse the numeric fields, not printed strings |
| Report page grade | 8 / 7 / 6 / 5 / 4 cutoffs | the report's grade (8.5 / 7.5 / 6.5 / 5.5 / 4.5 / 3.0) | None |
| Live FCF | Yahoo `freeCashflow` | 10-K operating cash flow − capex | Expect different FCF, valuation auto-fill and FCF-reading scores |
| Annual share count | could use issued shares | cover → outstanding → diluted weighted | None |
| Valuation API | `wacc`, FCFF only | `method` (fcfe default; fcff when `net_debt` is sent without `method`), `discount_rate` | Send `method` explicitly; `wacc*` removed in v16 |
| `workflow` / `monitor` for indices | "fund" | "index" / "crypto" | None |
| Time machine without the data extra (REST) | not distinguished | 503 | Install `augur-agents[data]` |
| Wheel resources | correlation file missing (no diversity penalty) | shipped in `augur/resources` | Scores from a wheel can change slightly |
| Risk size multiplier | computed, not applied | applied to position size (only shrinks) | Expect smaller sizes in high-risk cases |
| Gas utilities sector | could fall into energy | utilities | Sector-reading masters' scores can change |
| EDGAR gross profit / total liabilities | missing when untagged | derived (revenue − cost; assets − equity) in live, replay and backtest | Expect new values for GOOGL, AMZN, WMT and similar |
| Rounded scores in dashboard JSON | `round(x, 1)` (half-to-even: 2.25 → 2.2) | half-up (2.25 → 2.3) | None |
| Persona documents, `agent_correlation.json` | repo `personas/`, `data/` | `augur/resources` inside the package | None (custom personas unaffected) |
| `/api/custom-persona` response | absolute paths | no paths; `hot_loaded: false` if the saved file fails to load | Don't parse paths from the response |
| MCP technical inputs | unchecked | `rsi` 0–100; `volatility_20d`, `short_interest`, `volume` finite and ≥ 0 | Omit unknown values |
| Backtest record tickers | exact string | canonical (`600519` = `600519.SS`) | None |
| Time machine without the data extra (`--strip` too) | exit 3 / misleading "retry" | exit 1 naming `augur-agents[data]` | Install the extra |
| `earnings-prep` network list | yahoo, sec.gov, stooq | yahoo, sec.gov, finnhub, alphavantage, sina, eastmoney | Review if you restrict skill domains |

### Known limitations

- US-filer cold start in the time machine stays about 8–9 s at best (serial
  sec.gov requests; worse on a slow network).
- HON's 2026-06-29 reverse split plus spin-off: replayed market cap is about
  2x too high until the new cover share count was filed (2026-07-23).
- The change ledger labels runs by run date (calendar quarter), so a 10-Q is
  labelled by when it was filed, not by its fiscal period.
- No CSRF token and no login by default: the Origin check stops browser
  writes from other sites, but WebSocket `/ws` does not check `Origin` and
  GET endpoints (including the notification settings) are readable from
  local origins. Keep the server on localhost or behind an authenticating
  proxy.

## [15.0.0] - 2026-12-17 Time machine: replay a past day with today's rules on the data known that day

This is a major release. **Default scores change** (see "Scoring" and the
migration table below), several JSON and REST shapes change, and the "Kelly"
size is renamed to "position size".

### New: the time machine

"Go back to a past day: today's 18 rules on the data known that day."

```bash
augur timemachine AAPL --date 2024-12-02 --compare 2025-12-01 --lang en
```

- Uses only data public on D: daily bars up to D (the close actually traded
  that day, not a dividend-adjusted one) and the latest 10-K *filed* on or
  before D, converted by the real stock splits between filing and D.
- Runs today's 18 persona rules and today's consensus engine with default
  weights: no learned weights, no news sentiment, no position size, nothing
  written to the learning record. The sector is today's static
  classification, labelled "current classification, not as of D".
- Lists, per master, the fields it could not see on D (ownership, short
  interest, 1-year beta, ...), then the 1/3/6/12-month total return of the
  stock and a benchmark (SPY; 510300.SS for A-shares; 2800.HK for HK) and
  the excess return. Horizons that have not happened yet say when they will
  be known.
- `--compare` reads a second day on the same basis and lists the masters
  whose signal changed. Without it the comparison is "today (point-in-time)",
  the latest bar through the same replay, not the live `augur analyze`.
- Equities without SEC filings (A-shares, HK) get price and after-returns
  only, withheld; funds, indices (`^GSPC`, `000001.SS`) and crypto
  (`BTC-USD`) use the technical path.
- No hit rate, IC or "called it" verdict: one example says nothing about
  whether the rules work.
- Surfaces: CLI `augur timemachine`, MCP tool `augur_timemachine` (15 tools
  now), `GET /api/timemachine/{ticker}` (JSON `augur.timemachine/1`),
  `GET /api/timemachine/{ticker}/strip` (consensus on the first trading day
  of each month), and the dashboard page `/timemachine`.
- See `docs/TIME_MACHINE.md` (`docs/en/TIME_MACHINE.md`).

### Changed: scoring (default scores change)

- **The signal now follows the score**: bullish at a consensus score ≥ 7.0,
  bearish ≤ 4.0, neutral in between. It used to be a weighted vote that
  could disagree with the score.
- **Industry weights on one scale**: weight = base × industry multiplier,
  built-in multipliers rescaled to mean 1.0 per sector, a trained
  `industry_matrix.json` rescaled to mean 1. The engine's extra sector boost
  (×1.3 tech, ×1.2 financial / health care), which double-counted on top of
  the matrix, is removed. `RegimeRouter` (an empty no-op) is deleted;
  `regime_weights` in the config is inactive.
- Examples: KO 7.12 bullish → 6.45 neutral; 600519.SS 7.38 bullish → 6.96
  neutral; 0700.HK 7.39 → 7.13.
- **"Kelly" is now "position size" (仓位建议)**: `min(20%, edge × confidence
  × 0.5)` with `edge = (score − 5) / 5`, only for a bullish consensus on a
  company. It was never a Kelly fraction. The 1% floor at zero edge is gone,
  so the size is 0 or roughly 14–20%. `kelly_pct`, `kelly_fraction` and
  `withheld_kelly_text` stay as deprecated aliases until v16. Dashboard
  rules read `position_fraction` (they read a field that did not exist and
  never fired).
- Low participation keeps its computed confidence (no 0.2 floor); the
  `low_participation` flag stays.
- Non-finite persona scores are dropped; if no usable weight is left the
  consensus is withheld with `withheld_code="no_usable_weight"` (CLI exit 3).
- The diversity penalty is symmetric (it hit only the later agent of a
  correlated pair, so the order of agents changed scores).
- Sector and industry keywords match whole words ("tech" no longer matches
  Biotechnology).
- Crypto (`X-USD`, quote type CRYPTOCURRENCY): company masters abstain
  (`crypto`); ARPS, Dalio, Marks and Soros give readings; no position size.
  Bitcoin no longer scores "debt 0%" as a strength.
- IC uses `score − 5` everywhere (backtest, OOS harness); it mapped bearish
  to −score and neutral to 0, which is not monotonic. Stored IC / OOS files
  from earlier versions are stale (schema 15), and the shipped
  `rolling_ic.json` is removed. Top / bottom lists use k = min(3, n // 2),
  so a 4-master fund backtest no longer overlaps.
- Missing source values are listed in `field_availability`
  (`missing_fields`) and printed as `n/a` (fetch, MCP fetch, report tables,
  several persona lines) instead of `0.00%`, `PE 0.0` or `$0.0B`. Scoring is
  unchanged by this.

### Fixed: algorithms

- **Optimizer** (`/api/optimize`, dashboard optimizer): the long-only
  solution is exact (support enumeration). When the unconstrained weights
  summed below zero the signs flipped and put 100% into the worse asset.
  At most 10 assets; returns aligned by date, mean and covariance on the
  same common window, at least 20 common days (else 422); a ticker without
  data is dropped and reported instead of being filled with random returns.
- **DCF**: the default basis is FCFE: the levered free cash flow data
  providers report is discounted at the cost of equity, with no net-debt
  bridge. Before, levered FCF was discounted at WACC and net debt subtracted
  again. `--method fcff` takes an unlevered `--fcf` and subtracts net debt.
  `--discount-rate` (alias `--wacc`); a rate ≤ terminal growth is an error
  (CLI exit 1, API 400); the sensitivity grid uses ±0.02 (it used ±2.0);
  reverse DCF uses a relative tolerance and returns `None` when unsolvable.
  AAPL fair value moved from $122.47 to $125.07 on the same inputs.
- **risk-review**: finds Risk Factors without an Item 1A heading (INTC,
  MCD, GE, C), splits IBM, MRK and NKE correctly, and follows an EX-13
  incorporated by reference (WFC); JSON has `sec_new_source` /
  `sec_prev_source`. Severity is recalibrated: `critical` only for
  existential wording (0 of 1,026 risks in the test panel), `high` for
  material / significant adverse wording, so escalation counts change (JPM
  2 → 5). The zh output, `summary` and error messages are localized.
- **Replay parity**: the backtest replay had no sector, so 13 of 18 masters
  read a different model from the live analysis (only ARPS, Duan Yongping,
  Fisher, Marks and Soros matched). Replay now uses the same current static
  sector as the time machine (labelled), plus 52-week high / low and volume
  from the bars; replay and time machine agree for all 18 masters (tested).
  The v14.4 signal study was measured on the sector-less model; this is
  disclosed in its §7.9.7 and `docs/BACKTEST_METRICS.md`, and the study is
  not rerun.
- **Pre-2018 revenue**: the `SalesRevenueNet` tag was missing, so revenue,
  margins and growth were empty for older filings (MSFT FY2011–17).
  Replay also derives `revenue`, `ps`, `roa` and `quick_ratio`.
- **Index and crypto replay**: backtests of `^GSPC`, `000001.SS` or
  `BTC-USD` produced 0 records; they now replay on the technical path.
  `^GSPC` is labelled a price return, not total return.

### Fixed: surfaces

- Index symbols (`^GSPC`, `000001.SS`, `399001.SZ`) are accepted with
  asset type `index`.
- `/api/report/{ticker}?format=markdown|json` (the duplicate route that
  shadowed it is removed); other formats give 400. `/api/*` errors are
  always JSON.
- Sentiment: `data_source` live / partial / none / mock; no data gives
  `overall_score: null`; mock numbers only with `--demo` or
  `AUGUR_SENTIMENT_DEMO`; `x_score` removed, `available` added.
- `POST /api/batch/analyze` now runs the analysis (it only fetched); the old
  behaviour is `POST /api/batch/fetch`. `augur batch` runs the consensus per
  ticker and exits 3 if no ticker had data.
- Exit codes: 3 = no data / nothing to conclude on every command; 1 = an
  error, including a named target that does not exist.
- Workflow prices in the trading currency (no `$` for CNY / HKD); P/E 0
  shows `n/a`; MCP workflow takes `lang`.
- Manual metrics: negative or non-finite price, P/E, P/B, debt ratio,
  market cap, ownership or current ratio → 400; `augur api` has `lang`;
  `/health` and `/analyze` report `version`.
- Market cap in billions on hot tickers, movers and crypto overview.
- "Latest analysis run" is the newest run with persona results (export,
  report from-run, dossier, cycle, scorecard, thesis-delta, ledger), not a
  skill run.
- `chat` defaults to Buffett, rejects unknown personas and labels template
  vs model replies. `insider` says "not covered by SEC EDGAR" (exit 3) for
  non-EDGAR tickers and shows filer names. `records comments add` validates
  its target; `citations report` needs a saved run.
- Stooq is retired from the default provider chain (its quote endpoint
  returns 404 for every symbol); `augur doctor` lists it as retired.
- filing-delta and the change ledger label annual filings `FY<year>`
  (entry ids change) and format amounts as B / M / T and ratios as %.
  `augur filing-delta` rejects files it does not understand (exit 1).
- `augur portfolio --weights` means current holdings (validated, exit 2 on
  bad input) and prints CURRENT vs SUGGESTED (`current_vs_suggested` in
  JSON); `--days` is removed. `600519` and `600519.SS` are sized once.
- `/api/portfolio/risk`: `data_source` none / partial / live; risk metrics
  are `null` unless every holding has history.
- Covenant checks with nothing to check are `not_assessable`, not
  "compliant (0/0)".
- `/report` page: labels through i18n, the empty RISK tile removed. CLI,
  report Markdown and MCP show Chinese persona names in zh. Bots label
  abstainers as abstaining, not "Neutral".
- Flat command names (`watchlist-add`, `ic-report`, ...) print a
  deprecation line on stderr; they are not removed.
- EDGAR ticker map: a failed download is retried after 60 s instead of
  being cached as empty for the whole process.
- Layout: skill list, profiles and doctor fit 80 columns; `ic-report` too.

### Breaking changes and migration

| Change | Before | Now | What to do |
|---|---|---|---|
| Consensus signal | weighted vote | from the score: ≥ 7.0 bullish, ≤ 4.0 bearish | Re-run before comparing with saved signals; stored history keeps the old signals |
| Default scores | engine sector boost on top of industry weights on different scales | one scale, built-in multipliers with mean 1 per sector | Expect different scores (KO 7.12 → 6.45, 600519.SS 7.38 → 6.96) |
| Position size | "Kelly" `kelly_pct`, 1% floor | `position_pct` / `position_fraction`, 0 or about 14–20% | Read the new fields; `kelly_*` aliases go away in v16 |
| `analyze --json` | a bare agent-keyed dict (a bare persona dict with `--persona`); a different shape when withheld | `{ticker, lang, asset_type, data_source, consensus_withheld, agents: {...}}` | Read agents from `.agents` |
| `consensus --json` | `consensus_withheld` only when true | always present | None, or drop special cases |
| `POST /api/batch/analyze` | fetched data only | runs the analysis | Use `POST /api/batch/fetch` for the old behaviour |
| Backtest API | `win_rate` alias, `strategy=` | removed | Use `metrics.avg_master_hit_rate`, `rule=` |
| `MarketContext` | `bb_upper` / `bb_middle` / `bb_lower` / `stoch_d` | removed (never computed) | Drop references |
| Sentiment | `x_score`; mock numbers when sources fail | `available`, `overall_score: null` without data | Handle `null`; use `--demo` for mock data |
| Exit codes | mixed for "no data" | 3 = no data, 1 = error / named target not found | Treat 3 separately in scripts |
| DCF | levered FCF at WACC minus net debt | FCFE at cost of equity; `--method fcff` for the old basis with unlevered FCF | `--net-debt` without `--method fcff` is now an error |
| `augur portfolio` | `--weights` ignored, `--days` | `--weights` = current holdings; `--days` removed | Remove `--days` |
| `/api/optimize` | bar-position alignment, random fill, `mock` | date join, `no_data`, `requested_tickers`, `common_days`; 422 below 20 common days | Read `tickers` as the optimised set |
| `/api/portfolio/risk` | metrics from partial data | `null` unless every holding has history | Handle `null` |
| `/api/report/{ticker}` | duplicate route | `format=markdown\|json`, other → 400 | — |
| Crypto (`X-USD`) | scored as an equity | company masters abstain (`crypto`), 4 masters vote, no position size | Expect different crypto readings |
| No usable weight | score 0.0 | withheld, `withheld_code="no_usable_weight"`, CLI exit 3 | Handle the new code |
| Manual metrics (`/api/analyze`, `augur api`) | negative / non-finite values scored | 400 | Validate inputs |
| `/api/*` errors | HTML without an `Accept` header | always JSON | Parse JSON errors |
| Market cap on hot tickers, movers, crypto overview | raw units | billions | Rescale if you read them |
| Covenant review with nothing to check | "compliant (0/0)" | `not_assessable` | Handle the new status |
| Stooq | last fallback provider | retired from the default chain | None (it returned 404) |
| filing-delta / ledger | quarter-style labels for annual filings | `FY<year>`, entry ids change | Re-create saved ledgers |
| risk-review severity | broad `critical` | `critical` only for existential wording | Re-run stored reviews |
| IC / OOS files | sign mapping, no version | `score − 5`, schema 15, shipped `rolling_ic.json` removed | Regenerate with `augur eval` / the OOS harness |
| `/api/models`, `/api/config/persona/*` | per-persona model settings | deprecated, `used: false`; `/api/config` adds `_unused_keys` | Stop relying on them |

### Known limitations

- A cold time-machine lookup takes 6–12 s (it downloads SEC companyfacts;
  measured 9.3 s and 8.5 s for AAPL); another date for the same ticker in
  the same process (dashboard, MCP server) usually takes 0.5–1 s. Each CLI
  call is a new process (about 3 s with a warm local cache).
- Replay and the time machine use today's sector classification for past
  days.
- The backtest's `majority` rule (a vote of the masters' signals) is not the
  live consensus signal (from the score): on 365 MSFT days they differed on
  159 days, 44% (the vote bullish, the score neutral;
  `scripts/majority_vs_live_consensus.py MSFT 365`). The backtest output and
  page say so.
- No rolling-IC file ships; rolling-IC weights stay experimental and off.
- Persona scores at exactly x.x5 can print one decimal apart on the CLI
  (2.2) and the dashboard (2.3).
- A-shares and HK equities get price and after-returns only in the time
  machine.
- Remaining open items are listed in `docs/ROADMAP.md` (items 42–60).

### Signal study erratum (v14.4 study)

The erratum planned in v14.5.2 is done (`docs/research/SIGNAL_STUDY_2026-12.md`
§7.9): R-A (v14.4.0 rules with the v14.5.2 replay data fixes) and R-B (the
v14.5.2 release code) both find **no rule that passes the pre-registered
criteria; the default stays `majority`**. The reruns cover 37 stocks (XOM had
no replay records in the original run of 36). A fresh re-fetch with the
v14.4.0 code reproduces the original within 0.046 in every Sharpe
difference. All three runs replayed without a sector for 13 of the 18
masters; this is disclosed in §7.9.7 and the study is not rerun.

## [14.5.2] - 2026-12-17 No data, no verdict on every surface; replayed valuations on the real price and split basis

### Fixed: "no data, no verdict" is enforced at the entry points

v14.5 withheld the consensus on the CLI, MCP and dashboard analyze paths,
but an audit found the rule leaking on other surfaces. It is now enforced
where every surface passes (see `docs/NO_DATA.md`):

- The Slack, Lark and WeChat bots never fetched market data and gave a
  verdict on an all-zero context (AAPL 4.47 instead of 6.26). All bots now
  fetch through one context builder (`augur/context_builder.py`) and reply
  with the withheld reason when nothing comes back.
- The coordinator runs no persona on a no-data context, and a blank
  untagged context (no metric at all) counts as no data. Dashboard debate,
  compare, persona opinion, committee, scanner, websockets, REST and MCP
  workflow, skills, cron, watch and portfolio no longer show persona scores
  computed from zeros.
- A bare A-share code (`600519`) and its canonical form (`600519.SS`) gave
  different scores and position sizes on six surfaces, because industry
  classification used the raw string. The engine now canonicalises the
  ticker; history, learning records and saved runs are keyed by the
  canonical ticker.
- Fund abstainers were shown as "neutral 5.0" and counted as votes in MCP
  debate and the dashboard debate/opinion. They are now `abstain`, score
  `null`, `not_applicable: true`, and not counted.
- An unknown persona id in the workspace gave a `0.0/10` verdict. Saving
  an unknown id is rejected (MCP error, dashboard 400); a consensus with no
  participants is withheld with `withheld_code="no_personas"`.
- A one-persona saved run was reported as "Strong consensus among personas
  (1/1)"; fewer than 3 personas now give no strength label.
- `augur workflow` exits 3 on no data.

A parametrised test (`tests/test_surfaces_no_data_v1452.py`, 141 cases)
runs every surface on a no-data ticker, both spellings of an A-share code
and a fund.

### Fixed: replayed SEC valuations

- Replayed P/E, P/B and market cap ignored stock splits: NVDA on
  2025-01-15 showed P/E 11.4 and a market cap of $334B instead of 114.2 and
  $3,337B. Each EDGAR per-share or share figure is now converted by the
  real splits between its filing date and the as-of date (a 10-K filed
  after a split already reports post-split figures, e.g. WMT FY2024).
- Replayed valuation ratios used dividend-adjusted prices, understating
  them in earlier years (KO about 0.87x, JPM 0.88x, PFE 0.76x at the start
  of 2022). They now use the price actually traded that day; technicals,
  returns and P&L stay on adjusted prices.
- Each EDGAR concept uses the latest record filed on or before the as-of
  date (no later restatement leaks into the past).
- Shares outstanding fell back to shares *issued*, which include treasury
  stock: KO and PG market caps were about $656B and $693B instead of about
  $400B, live as well as in replay. Shares now come from the cover-page
  `dei:EntityCommonStockSharesOutstanding`, then annual shares outstanding,
  then weighted diluted shares; never shares issued.
- Replay now derives `fcf` and `current_ratio` from EDGAR.
- See `docs/SPLIT_ADJUSTED_FUNDAMENTALS.md`.

These corrections change replayed persona readings for split stocks and
dividend payers. The v14.4 signal study
(`docs/research/SIGNAL_STUDY_2026-12.md`) was computed with the old
replay; an erratum will rerun it under the unchanged protocol. The README
backtest figures were computed with v14.5.0 and will be refreshed.

### Fixed: other

- ETF premium on ex-dividend days compared NAV with dividend-adjusted
  closes (QYLD showed -0.996% instead of 0.000%); it now uses raw closes.
- Learning: a prediction is no longer settled against an entry bar more
  than 10 calendar days after the prediction; outcome checks fetch history
  back to the oldest pending prediction; same-day duplicates written by
  concurrent processes (dashboard and CLI) are collapsed.
- CI installs the `mcp` extra, so the MCP tests (including the #17
  regression test) run in CI.

## [14.5.1] - 2026-12-17 Unit fixes (MCP committee Kelly size)

### Fixed

- MCP `augur_committee` printed the Kelly size 100 times too large
  (`Kelly Size: 1750%` for a half-Kelly of 17.5%): the engine stores
  `position_pct` as a percent number and the tool formatted it with
  `{:.0%}`. It now prints `17.5%`. Reported in #17. A test renders a real
  engine consensus through the MCP committee and consensus tools.
- Dayu's short-interest rule compared `short_interest` (a fraction from
  yfinance `shortPercentOfFloat`) against 30 / 15, so it never fired. The
  thresholds are now 0.30 / 0.15. This changes Dayu's score for heavily
  shorted stocks.
- The disagreement view printed insider ownership
  multiplied by 100 again (5.2% shown as 520.0%).
- Serenity's Chinese label for price as a percentage of the 52-week high
  read "distance from the 52-week high"; it now reads "现价 / 52周高点",
  matching the English label.

A sweep classified every percent format and `*100` / `/100` in `src/`
(CLI, MCP, REST, dashboard, bots, skills, reports) as fraction or percent;
no other display mismatch was found.

## [14.5.0] - 2026-12-10 When augur can't get data, it says so instead of giving a confident verdict

Headline: until v14.4, when every data provider failed (a mistyped
ticker, a network outage, a yfinance rate limit) augur scored an all-zero
context and printed a verdict anyway. `augur consensus ZZZZQX` said
`NEUTRAL 4.6/10, confidence 57%` with bullish findings; the dashboard
showed "Data source: yfinance live" and HOLD 4.6 on all-zero data;
`augur report` printed 757 lines of masters scoring zeros. From v14.5 a
context the data layer marks as having no data gets no consensus:

- CLI `analyze` / `consensus` / `report` / `fetch` / `committee` print
  `WITHHELD (no data)`, the data source and the providers' errors, and
  exit with **status 3** (`augur.cli_helpers.NO_DATA_EXIT_CODE`); `--json`
  still prints parseable JSON on stdout. `augur fetch` shows `n/a`
  instead of placeholder RSI 50.0 / MACD 0.0000.
- A price-only fetch (yfinance down, stooq returns only price, volume and
  change) is withheld too (`data_quality = "price_only"`); funds are not
  affected by this rule.
- REST (`/api/analyze`, `/api/report`, the `augur.api` app) adds
  `consensus_withheld`, `withheld_code` (`no_data` /
  `fund_too_few_applicable`), `withheld_reason`, `data_error`, and
  `data_source` is the provider that actually served the data (`none` /
  `error` when nothing did; it used to say `yfinance` whenever the fetch
  function did not raise). `/api/fetch` adds `data_available`. Committee,
  batch, workflow and `/ws/*` payloads carry `withheld_code`.
- MCP `augur_analyze` / `augur_consensus` / `augur_debate` /
  `augur_committee` / `augur_fetch` say there is no data.
- The dashboard stock page shows a red "No market data" banner with the
  reason, WITHHELD and `--`, no Kelly size, no per-master scores and no
  live-data badge; the deep report is not generated.
- Nothing is written to the learning records; failed fetches are not
  cached, so a retry really fetches again.

Contract, exit codes and fields: `docs/NO_DATA.md`. Contexts built from
user-supplied metrics (`--pe`, `?pe=`, MCP arguments) are analysed as
before.

![augur --lang en consensus ZZZZQX](docs/images/screenshots/v14/cli-no-data.png)

### Added

- Ticker normalisation in the data layer: bare 6-digit A-share / ETF codes
  get the Yahoo suffix (60/68/90/51/56/58 -> `.SS`, 00/30/20/15/16 ->
  `.SZ`; Beijing codes are left alone); Hong Kong codes are padded to 4
  digits (`00700.HK`, `700.HK` -> `0700.HK`). The normalised ticker is
  recorded in history and learning.
- `augur portfolio --capital` (default $100,000, now stated in the
  output); funds show `n/a` for Kelly (JSON rows gain `fund: true`).
- `risk-review` JSON: `segmentation_mode`, `segmentation_modes`,
  `segmentation_reason`, `segmentation_realigned_counts`.
- `/api/backtest/run`: `ic_window`, `pnl_window`,
  `metrics.avg_master_hit_rate`.
- `AUGUR_RATE_LIMIT_LOOPBACK=1` restores the `/api` rate limit for
  loopback clients (see Changed).

### Changed

- **Deterministic consensus.** Persona results are sorted by agent id
  before aggregation, so identical inputs give identical scores (a score
  could flip between 6.3 and 6.4 run to run). Some scores and the order of
  top findings can differ from v14.4.
- **Backtest P&L runs to the latest bar.** v14.4 trimmed the whole replay
  60 bars before the latest bar for the 60-day forward-return IC, so the
  money simulation silently stopped about three months ago. There are now
  two windows: the IC window (unchanged, ends 60 trading days before the
  latest bar; same scored and persisted records) and the P&L window (the
  latest `--days` signals, traded through the latest bar; signals after
  the IC window are replayed for the P&L only, never scored or stored).
  Both are printed, returned (`pnl.ic_window`, `ic_window`) and shown on
  the dashboard. **Backtest P&L numbers differ from v14.4 for every
  ticker, including the default `majority` rule.** `--days` counts trading
  days. Re-measured 2026-12-10 (365 trading days, default settings):

  | Ticker | P&L window | Follow consensus | Buy-and-hold |
  |---|---|---|---|
  | MSFT | 2025-06-27..2026-12-09 | -12.44% (Sharpe -0.71, max DD -16.70%) | -6.79% (-0.01, -34.50%) |
  | SPY | 2025-06-27..2026-12-09 | -3.75% (-0.43, -7.19%) | +18.99% (0.93, -11.46%) |
  | QQQ | 2025-06-27..2026-12-09 | -1.94% (-0.13, -11.45%) | +19.28% (0.68, -19.91%) |
  | 510300.SS | 2025-06-10..2026-12-10 | +4.66% (0.43, -11.74%) | +8.05% (0.39, -22.24%) |
  | 2800.HK | 2025-06-18..2026-12-10 | -5.47% (-0.52, -11.86%) | -0.69% (0.06, -18.97%) |
  | AAPL | 2025-06-27..2026-12-09 | 0.00% (neutral all 365 days) | +75.36% (1.72, -13.80%) |

  The consensus still trails buy-and-hold on total return for every
  ticker tried; its drawdowns are shallower, and on 510300.SS its Sharpe is
  slightly higher (0.43 vs 0.39). MSFT, SPY and AAPL buy-and-hold match a
  direct yfinance computation.
- **Per-market annualisation**: Sharpe, volatility and annualised return
  use 252 trading days for US tickers (byte-identical to v14.4), 242 for
  A-shares and 247 for Hong Kong (`periods_per_year_for`; the 247 is not
  yet checked against the exchanges' calendars). The signal study keeps
  252.
- Dashboard backtest page: the signals timeline shows the latest 50
  readings (it showed the oldest 50); the "Win Rate" card, which was the
  mean of the masters' hit rates, is now "Avg. master hit rate"
  (`metrics.win_rate` stays as a deprecated alias); the position-sizing
  dropdown, which changed nothing, is removed (`strategy=` is accepted and
  ignored).
- `augur backtest` CLI: prints both windows, wraps at 80 display columns,
  drawdown periods under the table, zh labels from the catalog; the
  bottom-3 heading says it is ranked by IC.
- **Persona honesty** (findings state only what is true):
  - Dalio's Stochastic %K is a real fast %K(14) from OHLC, live and in
    replay; it was a constant placeholder 50 that Dalio printed and
    scored. When it cannot be computed Dalio skips the adjustment and
    prints N/A. Dalio's scores change, live and in backtests.
  - ARPS lists the momentum conditions that hold instead of always
    claiming a golden cross with price above the averages.
  - Aschenbrenner and Serenity need sector / industry evidence for
    AGI / AI-supply-chain claims; a known unrelated sector takes the
    low-fit path (coverage 0.25), no sector at all withholds the claims;
    their "not tech / not AI" risks use the same test.
  - Thiel's founder proxy, Zhang Lei's and Dan Bin's FCF claims, Duan
    Yongping's FCF with its unit (`FCF=$160.0B`), Marks' PE 25 labelled as
    a fixed market reference (a missing PE is not "fear"), Lynch's
    operating leverage only when earnings grow.
- Signal-study comparability: v14.4's study replayed Dalio with the
  placeholder %K and the old Aschenbrenner / Serenity coverage; a rerun on
  v14.5 would not reproduce its numbers exactly. The study is not rerun; a
  dated note is in `docs/research/SIGNAL_STUDY_2026-12.md`.
- **risk-review**: when the two 10-K years are split differently (one
  styled, one paragraph rule, or different heading styles) both are
  re-split with the paragraph rule so risks are not reported as modified
  only because they were cut differently (ROADMAP 28). If the common
  re-split collapses one year to under half the other's count (GOOGL
  FY2025: 2 vs 28), each year keeps its own split and the note says so.
  No live filing among the 32 probed had mixed styles; the evidence is a
  simulation (MSFT and XOM compare better, JPM worse). Category keywords
  match whole words ("sec" no longer matches "security"), the opening
  sentence counts more, and a few keywords were added; about 18% of labels
  change (NVDA's climate risk -> regulatory, defects -> operational).
- Dashboard: one UI language source (cookie > localStorage > browser; the
  server honours `Accept-Language` before `AUGUR_LANG`, so a first visit
  from an English browser gets English persona cards); the sidebar toggle
  flips zh <-> en (ja / ko stay in Settings); the stock page is fully
  localized; hot tickers have English names in the English UI; the theme
  button no longer covers the navigation or card scores; zh API responses
  use localized persona names, and the zh consensus reasoning is fully
  Chinese ("18 位大师的共识；市场环境：震荡市；行业：中国市场").
- Direct loopback clients are exempt from the `/api` rate limit (the
  home page alone makes ~22 calls); proxied requests are still limited.
- Example persona YAMLs (`da-yu.yaml`, `thiel.yaml`) moved from
  `personas/custom/` to `personas/examples/`, which is not auto-loaded:
  they reuse built-in ids, so every checkout ended `list-personas` with a
  "not loaded" note. `personas/custom/` is for your own files.
- CLI hygiene: yfinance's pandas deprecation warnings are filtered;
  `augur skill --help` describes `profiles`; English verdicts use singular
  verbs for counts of one; `augur fetch` shows the debt ratio as a
  percentage.

### Fixed

- Report page (`/report`) JavaScript error: a literal newline inside a
  regex character class broke the page script.
- Stooq `change_pct` was open -> close under the same name as the other
  providers' change vs previous close (ROADMAP 27); it is now given only
  when the response has a previous close.
- An ETF quote with bid == ask (or ask < bid) is "no spread data", not
  0.000%.

### Deferred

- `risk-review` zh output is mostly English; MSFT bold-italic sub-topics
  (ROADMAP 29) and the hand-kept predecessor table (ROADMAP 30) unchanged.
- `augur backtest`: with only 4 fund masters the top-3 and bottom-3 lists
  overlap.
- Report page: English labels in the zh UI, RISK shown as `--`.
- CLI / report / MCP persona names are still English in zh output (the
  dashboard is localized).
- `stoch_d` is still a placeholder; beta 1.0 and IV 20% defaults are
  printed as if they were data; zero-as-missing values print as `$0.0B` /
  `PE 0.0`.
- Sector matching by loose substring ("tech" matches "Biotechnology").
- `risk-review` finds almost no risks for INTC, MCD, IBM, MRK, NKE.
- `personas.py` compare / chat run on an untagged empty context.
- `augur ic-report` prints an 85-column table.
- The Hong Kong 247-day figure is not verified against the exchange's
  calendars.
- pandas version drift in the venv.

## [14.4.0] - 2026-12-10 A pre-registered test of the masters' signals

Headline: v14.3 showed that trading the default consensus (an equal-weight
majority of 18 masters) lost to buy-and-hold. v14.4 asks whether any
honest way of turning the masters' readings into a position does better,
and answers it with a pre-registered study
(`docs/research/SIGNAL_STUDY_2026-12.md`). The protocol (four candidate
rules, two controls, sample, windows, statistics and the pass criteria)
was committed on its own in the development branch before any rule was
evaluated, and the results were appended in a later commit without
changing the protocol text. Releases are squash-merged, so that commit
order is not visible on main and cannot be checked independently here;
the protocol section of the study is unchanged from the version written
before the evaluation.

- Rules: `majority` (the current default), `mean_score`, `net_vote`,
  `agreement`; controls: buy-and-hold and an SMA200 trend rule.
- Sample: the project's existing 37-ticker US equity list (36 evaluated:
  XOM returned no replay records at the time and was dropped, not
  replaced) plus 4 ETFs reported separately (SPY, QQQ, 510300.SS,
  2800.HK). In-sample 2022-01-04..2024-01-02 (19 tickers), out-of-sample
  2024-01-03..2026-09-01 (668 trading days).
- Statistics: Sharpe difference of an equal-weight portfolio, stationary
  block bootstrap (mean block 20 days, 5000 resamples), Bonferroni over the
  4 rules (98.75% intervals); a rule passes only if its interval is above 0
  against both controls, the sign holds in-sample and on the held-out half
  of the tickers, and its average position is at least 10%.

**Verdict: no rule passes. `majority` stays the default.** Out of sample
(equal-weight portfolio of 36 equities):

| Rule / control | Sharpe | Total return | Max drawdown | Avg position |
|---|---|---|---|---|
| majority | 1.05 | +4.1% | -1.5% | 3.4% |
| mean_score | 1.42 | +11.2% | -3.5% | 15.6% |
| net_vote | 1.21 | +4.7% | -1.4% | 6.5% |
| agreement | 1.47 | +5.8% | -1.9% | 8.5% |
| buy-and-hold | 1.63 | +79.8% | -18.7% | 100% |
| SMA200 | 1.42 | +39.2% | -13.5% | 70.7% |

Every Sharpe difference against buy-and-hold is negative as a point
estimate (-0.16 to -0.57); against SMA200 it is -0.37 to +0.05; every
interval crosses 0. The Sharpe ratios of 1.05-1.47 come with 3-16%
average exposure. The reading is "no evidence that the masters' readings
add anything as a timing signal", not "proven useless": the intervals are
wide, the window is one mostly rising market, and the ticker list has
survivor bias. Treat the masters as a research lens, not a trading signal.

### Added

- **`--rule` for backtests** (`PnLConfig.rule`; CLI `augur backtest
  --rule`, API `/api/backtest/run?rule=`, a rule dropdown on the dashboard
  backtest page): `majority` (default, identical to v14.3), or the
  fractional-exposure rules `mean_score`, `net_vote`, `agreement` from the
  study. ETFs use the coverage-weighted equivalents. Non-default rules add
  `avg_position` to the metrics; `pnl.rule` and `pnl.position_rule` state
  the rule that ran. SMA trend control in `augur/backtest_pnl.py` for the
  study. Method: `docs/BACKTEST_METRICS.md`.
- `scripts/signal_study.py`, the study script; results in
  `docs/research/signal_study_2026-12.json` and
  `signal_study_2026-12_tickers.csv` (per ticker).
- **Predecessor SEC entities.** When SEC's ticker map points at a
  successor with no 10-K yet (XOM -> ExxonMobil Holdings Corp, CIK
  2115436), the predecessor that holds the 10-K history (Exxon Mobil Corp,
  CIK 34088) is found from a jointly filed 10-K/10-Q or the documented
  `_PREDECESSOR_OVERRIDES` table, and its filings are used for
  fundamentals, replay, `risk-review`, earnings-date backfill, Form 4 and
  guidance. The filer is named in the output (`augur fetch` source line,
  the backtest "Fundamentals filed by ..." line and `pnl.sec_entity`,
  `risk-review` 10-K lines and `sec_new_entity` / `sec_prev_entity` in
  JSON). Ordinary tickers make no extra requests. `docs/data-sources.md`
  section 10.
- English for the last two dashboard pages, `/create-persona` and
  `/hermes-setup`; all 26 dashboard pages are pinned CJK-free in English
  (`tests/test_i18n_sweep.py`, sweep 0 residual).

### Changed

- **`risk-review` finds risk headings from the filing's HTML styling**
  (bold / bold-italic / underline): the emphasis that opens the most Item
  1A paragraphs marks the headings, other emphasis is a sub-topic kept
  inside its risk or a dropped section title; unstyled filings fall back to
  the paragraph heuristic. Risk counts on the latest 10-K (measured
  2026-12-10): AAPL 29 -> 28, MSFT 21 -> 26, NVDA 31 -> 24, JPM 61 -> 43,
  KO 41 -> 42, GOOGL 2 -> 28; XOM now compares its predecessor's two 10-Ks
  (20 risks, 9 modified).
- `/api/backtest/run`: `summary` (the IC / hit-rate text) follows the
  request language (`?lang=`, the `augur_lang` cookie, `AUGUR_LANG`; zh
  unchanged); the response carries a top-level `lang`.
- `augur backtest` prints the consensus IC once (the separate
  `Consensus IC (20d):` line is gone; the IC summary above states it);
  long rule / window / low-sample lines wrap within 80 columns.
- EDGAR JSON requests (companyfacts, submissions) ask for gzip: AAPL
  companyfacts 3.86 MB -> 0.28 MB on the wire.
- The dashboard backtest hint states the study's verdict.

### Fixed

- XOM: fundamentals, replay, risk-review and the rest returned
  `no_sec_annual_report` because the ticker had moved to a successor
  entity with no 10-K. The study's numbers are from the run before the fix
  (36 tickers) and were not rerun.

### Deferred

- risk-review: when two years' 10-Ks are styled differently (or one falls
  back to the paragraph heuristic), the two lists are grouped differently
  and the comparison can show spurious modifications. Whether MSFT's
  bold-italic sub-topics should be split into separate risks (they are
  kept inside their risk now) is an owner choice.
- `_PREDECESSOR_OVERRIDES` is maintained by hand (one entry, XOM).
- ETF profile history in replay; non-US equity replay (no point-in-time
  fundamentals); the backtest page's sizing dropdown; 252-day
  annualisation for every market.
- Still Chinese in English: bot input aliases, Hermes soul prompts,
  OpenAPI summaries.

## [14.3.0] - 2026-12-10 Backtests measure money; Dayu units; risk-review Item 1A; English everywhere else

Headline: a backtest now says how much money following the signal would
have made, next to buy-and-hold, and the honest answer for the default
settings is "less than buying and holding". Over 365 trading days
(US tickers 2025-04-02..2026-09-16; 510300.SS from 2025-03-12, 2800.HK
from 2025-03-20; fill at the next open, 5 bps, bearish = flat; measured
2026-12-10) the replayed consensus underperformed buy-and-hold on every
ticker tried: MSFT +11.3% (Sharpe 0.61, max drawdown -8.8%) vs +32.4%
(0.78, -34.5%); SPY +2.2% vs +40.3%; QQQ -0.1% vs +55.3%; 510300.SS +3.9%
vs +20.9%; 2800.HK -4.0% vs +7.5%; AAPL's consensus was neutral on all
365 days, so 0% vs +62.7%. The window ends about 60 sessions before today
because the replay keeps room for forward returns.
The strategy was in the market 13% of the time on MSFT and 35% on SPY;
its drawdown was shallower on MSFT, SPY, 510300.SS and 2800.HK but not on
QQQ (-13.2% vs -12.0%). The SPY and MSFT buy-and-hold figures match a
direct yfinance computation (first open after the first signal to the
last close).

### Added

- **P&L simulation of replayed signals** (`augur/backtest_pnl.py`). The
  replayed consensus (and each master alone) is traded on the real daily
  bars: signal on the close of t, filled at the t+1 open (the close when
  any bar in the window lacks an open); bullish = long, neutral = flat,
  bearish = flat by default or short; cost in bps per unit of turnover
  (default 5). Reported against buy-and-hold over the same window: total
  and annualised return, volatility, Sharpe (daily, ddof=1, optional
  risk-free rate), max drawdown with peak / trough / recovery dates, time
  in market, trades, turnover and excess return. Fewer than 60 bars sets
  `low_sample`. When the replay has no signals the strategy metrics are
  `null` with a `reason_code`, and only buy-and-hold is shown. Method and
  limits: `docs/BACKTEST_METRICS.md`.
- `augur backtest` options `--cost-bps`, `--bearish flat|short`,
  `--risk-free`, `--agents` (each master's own P&L) and `--json` (the full
  P&L block, fractions); the table prints in the CLI language.
- Dashboard backtest page: cost and bearish inputs, a low-sample banner,
  an equity curve against buy-and-hold and the metrics table.
  `/api/backtest/run` takes `cost_bps`, `bearish`, `risk_free` and fills
  `metrics` (return, drawdown, Sharpe) from the simulation, with the full
  `pnl` block alongside; `metrics.not_measured` lists them only when there
  are no signals.
- **Fund replay.** ETFs are replayed on technicals only with the
  production fund rule: only dalio / marks / soros / arps give readings,
  weighted by coverage, no consensus (traded flat) below 3 readings. No
  SEC lookups, so a 365-day SPY backtest takes a few seconds (2.5 s
  measured, network included) instead of minutes. The ETF profile (premium, spread, AUM) has no history and is
  not replayed.
- English output for the rest of the product (`docs/I18N.md`):
  - persona identity and LLM system prompts, and the chat LLM prompts
    (`augur/locales/persona.py`, `chat.py`);
  - `/ws/analyze`, `/ws/workflow`, watchlist, compare / debate /
    committee, personas, history and chat routes take `lang`
    (explicit > `?lang=` > the `augur_lang` cookie the UI now writes >
    `AUGUR_LANG` > zh);
  - the Telegram, Slack, Lark, WeChat and WeCom bots' own labels, help and
    errors from `augur/locales/bots.py`, chosen by `AUGUR_<BOT>_LANG` >
    `AUGUR_LANG` > zh;
  - dashboard error / toast text, page titles, the analysis, personas
    and settings pages; 24 dashboard pages, the main APIs and the CLI are
    pinned CJK-free in English (`tests/test_i18n_sweep.py`);
  - `augur --lang en list-personas` and the `augur backtest` IC summary.
- `scripts/i18n_sweep.py` lists Chinese still shown to an English user
  (pages, APIs, CLI), offline.

### Changed

- **The dashboard backtest page and API report measured return, drawdown
  and Sharpe** (before v14 they were derived from the hit rate; since v14.0
  they were `null` / "not measured").
  The position-sizing dropdown on that page does not change the rule
  (labelled on the page).
- **Abstaining personas no longer leave neutral 5.0 backtest records.**
  Record counts, per-agent IC and `augur eval` inputs change for funds
  and for personas that abstain.
- **Non-SEC filers return `no_signals`** (`reason_code =
  no_sec_annual_report`) after one EDGAR lookup instead of one per day:
  0700.HK and 600519.SS report buy-and-hold only. Equity personas need
  fundamentals, so no technical-only equity replay is offered.
- Replayed contexts carry `change_pct` (fraction, from bars t-1 and t
  only).
- The dashboard writes the `augur_lang` cookie when the UI language
  changes; server-rendered text follows it after a reload.

### Fixed

- `augur backtest --demo` no longer appends its synthetic records to
  `~/.augur/backtest/records.jsonl`. The file keeps only its last 5000 lines
  when it rotates, so demo runs could push real replay records out.

- **Dayu's `change_pct` unit.** Every provider gives a fraction, but the
  momentum thresholds were `> 2 / 5 / 10 / 20` (percent) and never fired;
  they are now 0.02 / 0.05 / 0.10 / 0.20 and the reasoning shows x100
  (0.015 printed as +0.0%). `da-yu.yaml` rules likewise. **Dayu's score
  changes on days that move more than 2%**, live and in backtests. The
  persona-baseline inputs were set in percent against their own docstring;
  they are now fractions and reproduce the v13 outputs exactly.
- **`augur risk-review` Item 1A extraction.** Page furniture (page
  numbers, table-of-contents links, PART headers, short lines repeated on
  5+ pages) is stripped first; the longest span from a line-start
  "Item 1A" to the next Item heading wins; sentences cut by page breaks
  are rejoined, bullets folded into their risk, the summary bullets and
  glossary dropped. The previous 10-K is found in older submissions pages
  when it is no longer in `filings.recent` (JPM). Errors now say whether a
  download failed or the filing has no Item 1A. Risk counts on the latest
  10-K: AAPL unchanged 29 / 1 / 21 / 7, NVDA 79 -> 31, MSFT 3 -> 21, JPM
  error -> 61, KO 42 -> 41.
- SEC document downloads request gzip: an MSFT 10-K took 60-130 s and
  `risk-review MSFT` about 190 s; now 6-10 s.
- Committee presets on the dashboard are labelled in the UI language
  (they were built before `i18n.js` loaded).

### Deferred

- The consensus used for trading is an equal-weight majority of 18; most
  personas are neutral most days, so the strategy is mostly flat. Whether
  to trade a different rule (score threshold, weighted vote) is a signal
  design question, not a bug.
- Non-US equities have no point-in-time fundamentals, so no replay; ETF
  profile history is not replayed.
- The position-sizing dropdown on the backtest page does not apply yet.
- Annualisation uses 252 days for every market.
- risk-review finds headings by text, not by bold styles; `_http_get_json`
  is not gzipped; Stooq's `change_pct` is open -> close; MACD seeding and
  the volatility ddof are unchanged.
- Still Chinese in English: `/create-persona`, `/hermes-setup`, bot input
  aliases, Hermes soul prompts, OpenAPI summaries.

## [14.2.0] - 2026-12-09 English output for the masters' analysis, ETF premium history, risk-review rewording

### Added

- English output for the masters' analysis. A message catalog
  (`augur.i18n`, `augur/locales/*.py`, one module per built-in persona plus
  `common`, `consensus`, `etf`, `report`) holds zh and en text for the
  reasoning, key findings and risks of all 18 personas (including the fund
  readings), the consensus engine's notes, fund abstention and withheld
  notes, ETF health-check findings, the `augur report` Markdown body and
  the persona philosophy keywords in analysis metadata. Language is chosen
  as explicit argument > `AUGUR_LANG` > `zh`:
  - CLI: global option `augur --lang en <command>` (before the
    subcommand);
  - MCP: `augur_analyze`, `augur_consensus`, `augur_debate` and
    `augur_committee` accept `lang`;
  - dashboard: analysis, report, persona, committee and compare requests
    send the UI language (`ja` / `ko` fall back to English);
  - Python: `MarketContext(..., lang="en")`.
  JSON output carries a top-level `lang`. In English the Chinese-named
  personas are Dan Bin, Li Lu, Duan Yongping, Zhang Lei and Dayu
  (BTCdayu). See `docs/I18N.md`.
- ETF premium/discount history for A-share ETFs: Eastmoney NAV history
  (`api.fund.eastmoney.com`, 3 pages of 20, 5 s timeout, 6 h on-disk cache,
  stale cache when offline) compared with unadjusted closes on the same
  dates, about 58 sessions: `premium_hist_mean_pct`,
  `premium_hist_max_abs_pct`, `premium_hist_days_above` (|premium| > 1%)
  and the date span. Dividend-adjusted closes are used only after the last
  distribution, and sessions before the last split or share conversion
  are ignored.
- Health check "persistent premium/discount": |premium| > 1% on at least
  half of at least 20 sessions. Live 2026-12-09: the QDII ETF 513100.SS
  (Nasdaq-100) at a mean premium of +16.76% on 58 of 58 sessions; 510300.SS
  mean -0.05%, max 0.54%, no flag.
- Trailing total returns for US / HK funds (YTD, 1 year, 3 and 5 years
  annualised, with the as-of date) from Yahoo's `fundPerformance`
  overview. Live SPY: YTD +6.6%, 1y +6.3%, 3y +17.7%/yr, 5y +10.5%/yr.
  No NAV history or tracking figure is invented for these funds.
- Both appear in `augur fetch` / `augur consensus` ETF blocks and as full
  rows on the dashboard ETF card.
- `augur risk-review` reports reworded risks under `modified_risks`, each
  with a 0-1 `similarity` to the prior text, most changed first.
- `augur records prune-funds`: removes pre-v14 fund predictions from
  `learned_weights.json` and `prediction_outcomes.jsonl` and takes their
  resolved outcomes back out of the accuracy counters and weights. Funds
  are detected (A-share codes offline, yfinance `quoteType` otherwise; a
  failed lookup keeps the record) or given with `--tickers`. Dry run by
  default; `--apply` backs both files up to `*.bak-<timestamp>` first;
  `--json` for scripts. Counters out of step with the files on disk are
  rebuilt or corrected and named in the report.
- `MarketContext.vix`, `market_regime` and `market_trend`, filled from the
  consensus engine's cached VIX / SPY snapshot; unknown (None / "") and
  marked missing offline, on error or under `AUGUR_SKIP_MACRO_FETCH`. No
  persona reads them yet, so **no score changes**.
- Replayed backtest contexts carry `price_vs_52w_high`,
  `price_vs_52w_low` and `sma200` (252-bar range, 200-bar average);
  `run_live_backtest` fetches a 251-bar warm-up. Days with too little
  history leave the fields out.
- A YAML persona whose `agent_id` a built-in already uses is recorded
  (`AgentRegistry.shadowed_yaml`), logged once per process at info level,
  and named in a note by `augur list-personas` and `augur skill profiles`.

### Changed

- **`change_pct` is now filled on live yfinance contexts** (equities and
  funds) as price / previous close - 1, a fraction like the stooq, finnhub
  and history values. It used to be 0 on every yfinance context, so
  `augur watchlist watch` showed +0.00%. **Dayu's coverage on live runs
  rises from 0.7 to 1.0** (its "volume and a non-zero move" check now
  passes), so Dayu weighs more in the live consensus; its confidence also
  counts the field on up days. Offline and manual runs are unchanged.
- **`augur risk-review` matching.** Risks are paired one-to-one on
  full-text word-sequence similarity (difflib), best pairs first, match
  threshold 0.40; a pair with the same normalised heading (>= 6 words)
  ranks at 0.5 + 0.5 x body similarity. The section's boilerplate intro is
  no longer scored. **`unchanged_risks` now counts only matched risks
  with similarity >= 0.95 that did not escalate**; before it was every
  risk not reported as new or escalated. new + modified + unchanged =
  total. AAPL, latest two 10-Ks: before 4 new / 3 removed with the intro
  marked critical; now 1 new (the AI risk) / 0 removed / 21 modified /
  7 unchanged.
- **ETF profile `source`** can now be `yfinance+sina+eastmoney` (A-share
  ETF with NAV history) besides `yfinance+sina` and `yfinance`.
- **Extra requests.** An A-share ETF fetch makes up to 3 Eastmoney
  requests (cached 6 h); a US / HK fund fetch makes one more Yahoo
  quoteSummary request for `fundPerformance`.
- History reads flag the exact v14.0 placeholder (neutral, 5.0, 0%
  confidence) as withheld (`withheld_inferred`) unless the record says
  equity or its saved opinions show enough applicable personas. Files are
  not rewritten.
- `uv.lock` regenerated (it still recorded 10.16.2 and Python 3.9 forks).

### Fixed

- `da-yu.yaml` and `thiel.yaml` compared `market_cap` (USD billions) and
  0-1 fractions (`revenue_growth`, `debt_ratio`, `short_interest`) with
  raw-dollar and percent thresholds, so those rules were always or never
  true; small-cap rules also need `market_cap > 0`. Both files are
  shadowed by the built-ins, so only `yaml:*` baseline rows move.
- A YAML persona shadowed by a built-in was skipped silently.
- The earnings backfill test fixture dated its "future" filing 2026-12-01
  and failed once that day passed.

### Deferred

- Not translated yet: persona identity / system prompts, the chat bots'
  own text (Telegram, Slack, Lark, WeChat), the chat LLM prompts,
  `/ws/analyze` and `/ws/workflow`, and the Chinese text in other
  dashboard routes. Japanese and Korean analysis text falls back to
  English.
- Dayu's momentum thresholds (`change_pct > 2 / 5 / 10 / 20`) still assume
  percent, so with the fraction now provided they never fire; the unit
  conflict needs a recalibration, not a silent rescale.
- `augur risk-review` still locates Item 1A wrongly for some filers
  (NVDA, MSFT, JPM).
- No persona reads `vix` / `market_regime` / `market_trend` yet.
- Still open: backtest return / drawdown / Sharpe (`null`), `augur memo`,
  ETF tracking error, NAV history for US / HK funds, 20-day volatility
  ddof and MACD seeding, removal of the old flat command names.

## [14.1.0] - 2026-11-26 Real ETF consensus, no 5.0 placeholders, true-range ATR

### Added

- Fund readings for Marks, Soros and ARPS. Each has a fund path that reads
  only technical, market and ETF-profile fields (price vs. 50/200-day
  averages, 52-week range, RSI, MACD, 20-day volatility), never company
  financials. With Dalio, 4 of the 18 personas now apply to funds; the
  list is still decided by the score-invariance test, which now runs each
  persona's fund path.
- Real fund consensus. With at least 3 applicable personas a fund gets a
  consensus labelled "Fund consensus": equal weights scaled by data
  coverage (no equity-fitted industry, learned or correlation weights, no
  sector boosts, no news-sentiment shift), `metadata.fund_basis` listing
  the adjustments that do and do not apply, no Kelly position and no
  learning record. Live SPY on 2026-11-26: NEUTRAL 5.0/10, confidence 43%,
  4 of 18 personas.
- Fund paths abstain with reason `fund_data_missing` when price, the
  50/200-day averages or all MACD fields are missing, so such funds (for
  example a manual `--price` run without technicals) are still WITHHELD.
  CLI, committee, workflow, MCP, `report from-run`, the disagreement map
  and reports name the two groups separately: "rules not applicable to
  funds" and "fund technicals missing". Skill runs now record abstention
  the same way as workflow runs.
- `augur.consensus_display`: shared helpers that render a withheld
  consensus as `WITHHELD (fund)` / `--` and build compact records that keep
  the `consensus_withheld` flag. They key off the flag, never off the
  asset type.
- `scripts/atr_recalibration.py` and
  `docs/research/ATR_RECALIBRATION_2026-11.md` (41 tickers, 10,373 63-bar
  windows).

### Changed

- ATR is a true-range Wilder ATR (14 periods, seeded with the simple mean
  of the first 14 TRs) built from the provider's daily highs and lows;
  the close-to-close approximation is kept only when no high/low data
  exists. True ATR reads about 1.86x the old proxy, so the ATR% thresholds
  were quantile-matched to keep the old trigger rates: Munger > 3% →
  > 5.75%, Dalio < 2 / > 5 → < 3.75 / > 9.25. **Dalio and Munger scores
  change** for individual tickers, most visibly Munger's high-volatility
  rule on US large caps, HK and A-shares, which now almost never fires
  (see the research note).
- **ETF consensus is now a real reading** instead of always WITHHELD.
  `augur watchlist watch`, the dashboard watchlist and `augur cron`
  alerts can now fire on a fund whose consensus clears the threshold; a
  withheld consensus never alerts.
- Backtest contexts get the same technical fields as production
  (`macd_signal`, `macd_histogram`, `sma20/50`, `atr`, `volatility_20d`;
  before only `rsi` / `macd`, so `macd > signal` became `macd > 0` and
  `price > sma` was always true), computed over a trailing 63-bar window
  with a warm-up before the first replayed day. Unknown forward returns
  are excluded instead of counted as 0.0. **Backtest and regime-IC numbers
  are not exactly reproducible against earlier versions.**
- Learning entry price: a prediction made at or after the exchange's
  close (.HK 16:00, .SS/.SZ 15:00, else New York 16:00, exchange-local
  time) enters and exits at the next session's close instead of a close
  it had already seen. Holidays and half-days are ignored; records
  without a timestamp keep the old rule.
- History summaries expose `consensus_withheld` (including v14.0 records
  saved with a full `to_dict()`), and a withheld record no longer matches
  the neutral signal filter.

### Fixed

- No surface shows a withheld consensus as HOLD / NEUTRAL 5.0 any more:
  dashboard history, signals (average, sort, HOLD filter, CSV), watchlist,
  portfolio, scanner (matrix and CSV), home recent list and leaderboard,
  stock-page trend chart, chat data card, `/ws/workflow`; `augur cron`
  console line, fallback message and history record; Telegram, Slack,
  Lark and WeChat messages (abstaining personas show N/A); skill handlers
  and the dossier; the workflow debate step, MCP `augur_debate` and
  `compare_with_previous_run`.
- `augur cron` sent alerts for withheld fund consensuses: the 5.0
  placeholder passed the default threshold of 3. Thresholded
  notifications now skip a withheld consensus.
- `augur watchlist watch` compared the 5.0 placeholder of a withheld
  consensus (or an abstaining `--persona`) with `--alert-above` /
  `--alert-below` and could alert; it now prints `--` and skips the
  alert.
- Dashboard stock page showed a real fund consensus as "Council
  Consensus" with Kelly 0.0% and the engine's Chinese reasoning; it is now
  labelled Fund Consensus, Kelly n/a, with a localized explanation (new
  i18n keys `fund-consensus-label`, `fund-consensus-tip`,
  `fund-consensus-oracle` in zh/en/ja/ko).
- Dashboard committee page said "0 masters" convene when none were
  selected; it now says all N.
- CLI tables and boxes measured cells with `len()`, so emoji signal icons
  and CJK names pushed columns out of line; they use the terminal display
  width. The box title border was one column short.
- `MarketContext.dividend_yield` read 1.0 (100%) on live SPY: yfinance 1.x
  reports `dividendYield` in percent and the guard only divided values
  above 1. The provider now prefers dividend rate / price, the fund
  `yield`, the trailing yield and the trailing rate / price, and divides
  `dividendYield` by 100 only as a last resort. Equities that report a
  dividend rate are unchanged; no persona reads the field.
- Soros and ARPS no longer read all-zero MACD fields as a death cross;
  ARPS no longer scores price > SMA20 when SMA20 is missing; Marks treats
  an unknown 52-week range as unknown rather than at the highs.

### Deferred

- `price_vs_52w_high` / `price_vs_52w_low` and `sma200` are still missing
  from backtest contexts, so fund paths and the rules that read them do not replay
  exactly.
- Compact history records written before v14.1 store a withheld fund
  consensus as a plain 5.0 without the flag.
- 20-day volatility stays population variance (ddof=0); switching to
  ddof=1 moves about a tenth of windows across some persona threshold.
- MACD EMA seeding is documented and unchanged.
- Persona findings and reasoning are Chinese only, also in the English UI.
- VIX / regime features do not reach persona contexts.
- `change_pct` is not populated for fund contexts (Soros dropped its
  volume-direction rule on funds for this reason).
- Still open from 14.0: backtest return / drawdown / Sharpe (`null`),
  `augur risk-review` rewording, `augur memo`, ETF historical premium and
  tracking error, clean-up of pre-v14 ETF learning records, YAML persona
  units and shadowing, `uv.lock` (still 10.16.2).

## [14.0.0] - 2026-11-26 ETF-native analysis, correctness fixes, honest LLM role

### Added

- ETF-native analysis. `augur fetch`, `augur consensus`, `augur analyze` and
  `augur report` recognise funds (yfinance `quoteType` ETF / MUTUALFUND, or an
  A-share code: `.SS` 51/56/58, `.SZ` 15) and show an ETF overview instead of
  company fundamentals: AUM in USD, expense ratio, yield, category, NAV with
  its date, premium/discount against the close on the NAV date, top-10
  weight, bid/ask spread and look-through P/E. US/HK funds take NAV from
  yfinance (undated, so the date is inferred as the session before the
  latest bar and marked as inferred); A-share ETFs take unit NAV and its real
  date from Sina's public quote endpoint.
- ETF health checklist (`augur.etf.assess_etf`): expense ratio > 0.50% / >
  1.00%, AUM < $50M (closure risk), |premium| > 1%, top-10 weight > 50%,
  spread > 0.5%; items it could not check are listed as unchecked.
- Fund abstention: personas whose rules read company financials return a
  neutral "not applicable" result on a fund instead of scoring it. In 14.0
  only Dalio applies (decided by a test that changes company fields on an
  ETF context and checks which personas' scores move). With fewer than 3
  applicable personas the consensus is **withheld**: no signal, confidence
  0, no Kelly size, and fund analyses never write learning predictions.
  `committee`, `workflow`, `report from-run`, `dossier`, `portfolio` and
  the dashboard stock, home and committee pages show "WITHHELD" rather than
  a neutral 5.0; persona cards on the stock page show N/A for abstainers.
- Dashboard stock page: ETF overview card. MCP: `augur_analyze`,
  `augur_consensus`, `augur_debate` and `augur_committee` accept
  `asset_type`; `augur_fetch` is fund- and currency-aware.
- `MarketContext` fields `asset_type`, `etf`, `financial_currency`,
  `fx_rate_usd`, and `data_warnings` when FX conversion was not possible.
- New dependency-free `augur.indicators` module (RSI, SMA, EMA, MACD).
- `scripts/readme_smoke.py` uses the grouped command names and checks an
  offline fake ETF through `augur fetch` and `augur consensus`.

### Fixed

- RSI used only the last 14 changes (Cutler's RSI). It now uses Wilder
  smoothing seeded with the simple mean of the first 14 changes (matches
  TA-Lib); a flat series returns 50 instead of 100. Thanks to `Mattbusel`
  for the report and the two tests from PR #10, which are kept as written;
  the fix is inline pure Python instead of a new dependency.
  `scripts/data_fetcher.py` uses the same function.
- Non-USD instruments: market cap and EV are converted to USD at the
  trading-currency rate, FCF, revenue, EBITDA, cash and debt at the
  financial-statement currency rate (yfinance `<CCY>USD=X`). Tencent
  (0700.HK) read as a $3,097.6B company and now reads as about $397.5B.
  Pence quotes (`GBp`, also `ZAc`, `ILA`) use the major unit for amounts.
  If a rate is missing nothing is converted, `fx_rate_usd` is 0 and the
  output labels amounts with the local currency. `augur valuation` compares
  fair value with price in the same currency.
- `--json` / `--format json` stdout is pure JSON; progress lines go to
  stderr.
- Dayu's volatility rule compared an annualised fraction with percent
  thresholds, so it never fired and every stock got the low-volatility
  bonus. The position-risk factor now changes by 0 / -1 / -2 / -3 / -4
  versus v13 for 20-day volatility below 15% / 15-25% / 25-40% / 40-60% /
  above 60% (the factor weighs 20% of Dayu's score).
- Thiel and the consensus engine's sector weighting count Communication
  Services and internet/software industries (GOOGL, META, Tencent) as tech.
- A neutral consensus sizes the position at 0% (`analyze` used to show a
  small position such as 0.6%; `portfolio` already gave 0).
- The SEC EDGAR overlay now replaces the evidence items of the fields it
  overwrites, so evidence cites the value personas actually read.
- Dashboard fear/greed: VIX is mapped through anchors at 15 / 20 / 30 / 45
  (75 / 50 / 25 / 0), so the long-run VIX of about 20 is neutral and VIX 28
  reads as Fear (it read as Neutral before).
- Dashboard version strings (health, OpenAPI, cache-busters, export footer)
  come from `augur.__version__`.
- The backtest page no longer derives return, drawdown and Sharpe from the
  hit rate; they are reported as not measured (`null`).
- Disagreement wording: "majority" counts all votes including neutral, and
  "strong" needs at least 75%.
- YAML persona rules accept list literals (`sector in [...]`), and
  `da-yu.yaml` / `thiel.yaml` use the real sector names.
- `src/skills/README.md` install paths point at `src/skills/`.
- Dashboard committee page (`/api/committee`, `/ws/committee`) for funds:
  shows WITHHELD with no score or Kelly size, abstained masters as N/A
  cards left out of the vote, and the withheld reason (it showed NEUTRAL
  5.0 with 18 neutral votes).
- Dashboard stock page: the header shows the fund or company name and the
  price in its trading currency (HK$, CN¥) instead of always `$`; the ETF
  card shows NAV with its currency and mutes unknown cells; abstained
  masters show N/A in the detail modal and the inline deep report; the
  Deep Report button keeps the ETF profile and shows WITHHELD for funds
  (it produced an "EQUITY" report with every ETF field unknown).
- Dashboard stock page history trend chart never rendered (a recursion
  between `renderHistoryChart()` and `setHistoryRange()`); it also skips
  withheld fund records, whose stored score is a 5.0 placeholder.
- Dashboard backtest page shows `--` instead of a red 0% win rate and
  0.0000 IC when a window has no scored predictions.
- Dashboard i18n: home stats, market board, sector names, advanced metric
  labels and analysis progress text were Chinese in the English UI. The
  onboarding banner and report footer no longer call the masters "AI"
  (scoring is rule-based), and the parchment buttons are readable in the
  dark theme.

### Breaking

- `--json` progress messages moved from stdout to stderr. Scripts that read
  progress text from stdout need to read stderr.
- `MarketContext.market_cap`, `fcf`, `revenue` and the other amounts mean
  USD billions for non-USD instruments when FX is known.
- Fund contexts have `pe` / `pb` = 0; the look-through values are in
  `etf["portfolio_pe"]` / `etf["portfolio_pb"]`.
- The `[llm]` extra no longer installs `anthropic` (nothing imported it).
- MCP `augur_configure` is deprecated: it returns a note and writes
  nothing. Augur's scoring never called a model.
- The dashboard backtest API returns `null` for return, drawdown and
  Sharpe.
- The ETF overview block, health checklist, withheld note and data-source
  footer printed by `augur fetch`, `consensus` and `analyze` (and the MCP
  fetch / consensus text, and the `backtest` footer) are in English; they
  were Chinese. Scripts that parse those strings need to match the new
  labels. `--json` output, the `augur report` Markdown and the engine's
  `etf_findings` are unchanged (still Chinese).

### Deferred

- ATR true range and recalibrated ATR thresholds (munger > 3%, dalio < 2 /
  > 5); MACD seeding.
- Backtest fidelity; `augur risk-review` rewording; `augur memo`.
- Fund-aware rules for Marks, Soros and ARPS; ETF historical premium and
  tracking error.
- Clean-up tool for ETF learning records written before v14.
- Remaining percent-vs-fraction rules in `da-yu.yaml` / `thiel.yaml`; YAML
  personas shadowed by a built-in with the same id.
- Other surfaces still print the withheld fund consensus as 5.0:
  dashboard watchlist / portfolio / scanner / history / Signals page
  (notifications and live feed), `augur cron` summaries, the chat bots and
  built-in skill handlers.
- `uv.lock` is stale (still records 10.16.2).

## [13.0.0] - 2026-10-29 earnings dates from SEC, Python 3.10, smaller public API

### Breaking

- Python 3.10 or newer is required (3.9 reached end of life in October
  2025). CI tests 3.10, 3.11 and 3.12.
- Modules that no CLI, dashboard or MCP path uses moved to
  `augur.experimental` (library-only, API may change):
  `augur.accounting`, `augur.capital_allocation`, `augur.debate_engine`,
  `augur.relative_val`, `augur.portfolio_risk` →
  `augur.experimental.<same name>`.
- Compatibility re-export modules are removed: `augur.coordinator` (import
  from `augur.registry`), `augur.skill_spec` (import from
  `augur.schemas.skill_spec` or `augur.schemas`), `augur.mcp_entry` (the
  `augur-mcp` script already points at `augur.mcp_server:run_server`).

### Fixed

- The dashboard home status bar and sidebar footer hardcoded `v8.1.0`; they
  now show the installed version.
- The Earnings Queue dossier list drew a second bullet in front of lines that
  already start with one.
- Empty-watchlist hints named the deprecated `watchlist-add`; they now say
  `augur watchlist add`.
- Documentation checked against the code: a WACC example that used a
  percentage where the API takes a fraction (every DCF figure after it was
  wrong), a wrong `ThesisJournal.create` call, commands and environment
  variables the code never had (`augur configure`, `AUGUR_DEFAULT_PERSONA`,
  `AUGUR_LOG_LEVEL`), an MCP check script that skipped the handshake, the
  claim that `augur api` has no authentication, the claim that provider keys
  can come from `.env`, wrong response shapes in the API reference, and
  broken links in the English guides. README screenshots were retaken on the
  current interface from real data.

### Added

- `augur earnings --backfill`: reads each watchlist ticker's SEC 8-K
  filings with Item 2.02 (results of operations) to fill past earnings
  dates, and adds one next date estimated from the recent reporting
  cadence, marked `estimated`, never `confirmed`. Entries you wrote in
  `earnings_calendar.json` are kept. This is what `augur cycle` needs to have
  events to work on without a hand-maintained calendar.

## [12.2.0] - 2026-10-29 one command tree and clearer dashboard

### Changed

- The CLI is grouped: `augur watchlist add|show|watch`, `augur cron
  run|start`, `augur report run|from-run`, `augur records
  citations|comments|audit|decisions|ledger|verify-pack`, `augur eval ic`,
  `augur skill compat|profiles`. The 15 old flat names (`watchlist-add`,
  `cron-run`, `research-report`, `ledger`, ...) keep working until the next
  major release; they print a one-line note on stderr (stdout and exit codes
  are unchanged) and are hidden from `augur --help` (38 entries instead of
  47). `augur report AAPL` works as before.
- `augur update` is hidden outside a git checkout and tells pip users to run
  `pip install -U augur-agents`.
- Dashboard: the sidebar spans the full page height, phone layouts no longer hide page titles under the menu button, and asset cache keys are current (stylesheets were still requested as ?v=8.1.0).
- Dashboard sidebar is grouped into Research / Investors / Tools / System;
  Earnings Queue, Thesis Journal, Scorecard and Research Inbox were not
  linked from the sidebar and now are (zh/en/ja/ko labels). The stale
  "v8 Features" group is gone.
- Earnings Queue: missing dossier items show readable labels and the command
  that fills each; the dossier panel no longer looks disabled.
- Scorecard page: the event picker loads the ticker's upcoming events instead
  of staying on "Loading…"; no-data states explain the reason and next steps.
- Thesis Journal: compact empty states, error states instead of endless
  loading skeletons, clearer forms, stacked layout on phones.

### Fixed

- Learning: the dashboard server and the cron job each rewrote the whole
  weights file from memory, so the last writer silently dropped the other's
  new predictions and outcomes. Saves now lock the file, merge what is on
  disk and write atomically.

## [12.1.0] - 2026-10-29 earnings cycle in one command

### Added

- `augur cycle [--days N] [--format text|markdown]`: runs the watchlist's
  upcoming earnings events through readiness, dossier, ledger and thesis
  delta from saved state (no network), ending with `ready X/Y` and a next
  step per ticker.
- `augur scorecard TICKER [--pre RUN --post RUN]`: checks which research
  questions the pre- and post-event runs answered. Says `unavailable` with
  the reason when runs or questions are missing.
- `augur thesis-delta TICKER`: active theses against the two latest runs.
- README smoke test covers the three commands (24 commands, offline).

## [12.0.0] - 2026-10-29 earnings loop and honest learning

v12 is a correctness release for the two loops Augur is built around: the
earnings research cycle and learning from past predictions. Both ran end to
end on paper but broke at the joints. Version jumps from 11.0.0rc1 straight
to 12.0.0 because the learned-weights file format and its stored history
change incompatibly.

v11.0.0 GA was never released, so the three 2026-09-17 rounds below ship for
the first time as part of 12.0.0.

### Breaking

- `learned_weights.json` schema 2. On first load, outcomes recorded by
  v11 and the accuracy/weights built from them are discarded (pending
  predictions are kept): v11 applied one ticker-wide "latest 30-day return"
  to every eligible prediction, whatever day it was made, so those outcomes
  were not attributable to the predictions they were stored on. Learned
  weights stay off by default (`AUGUR_FORCE_LEARNED`).

### Fixed

- Prediction outcomes: each prediction now resolves at its own horizon,
  from the first close on/after its day to the first close on/after day+30
  (`LearningEngine.resolve_from_prices`). Predictions no longer age out
  after 60 days, the 30-day boundary is compared by calendar day (a 09:00
  cron could miss predictions recorded at 09:00:07 by milliseconds and slip
  a day each time), and price history covers a year instead of two months.
- Every resolved prediction is appended to `prediction_outcomes.jsonl`
  instead of being pruned to the last 100, so accuracy can be audited and
  recomputed.
- Analysis records one prediction per ticker, agent and UTC day; re-running
  a ticker replaces that day's prediction instead of adding duplicates.
- Recording 18 agents' predictions writes the weights file once, not 18
  times (`LearningEngine.batch()`); the Kelly property tests went from ~79s
  to ~2s.
- Research questions are stored in `<data dir>/thesis/questions.json`, so
  dashboard questions survive a restart and `augur dossier` shows them.
- Runs started in the same second kept distinct ids by pushing `created_at`
  forward a second, which could make an older run look latest. `created_at`
  is now left alone; collisions pick another hash slot and runs sort by
  creation time plus a monotonic start sequence.
- `RunTracker` records the real package version instead of a hard-coded
  `11.0.0rc1`.
- `augur earnings` without `-t` read a `tickers` key that `watchlist-add`
  never writes, so the queue was always empty; it now reads the real
  watchlist. Dossier readiness looked for file names that are never written,
  so no dossier was ever ready; it now uses the latest saved run, that run's
  SEC/EDGAR evidence and the per-ticker guidance record.
- The dashboard dossier returned hard-coded risk items, persona names and
  "Pending" rows, and the scorecard API was an empty stub behind a route the
  page never reached. The dossier now comes from the same builder as
  `augur dossier`; with no data, dossier and scorecard return
  `status: unavailable` with a reason.
- `add_to_watchlist` appended to the shared default config, leaking tickers
  into every later watchlist created in the same process.

### Changed

- Historical execution records (loop reports and logs, v9 test plan, UI
  plan, `docs/iterations/`) moved to `docs/archive/`.

## [12.0.0, earlier round] - 2026-09-17 docs and hardening round

Found by running every new command on live data and screenshotting the
dashboard for the README.

### Added

- README (zh/en): table of contents and a v11 feature tour with screenshots
  of real AAPL runs (`docs/images/screenshots/v11/`).
- CI: `scripts/readme_smoke.py` runs 21 README commands offline against the
  installed wheel and sdist in `Hermetic Smoke`.
- Tests block real network access by default (sockets, DNS, curl_cffi);
  `@pytest.mark.network` or `AUGUR_TEST_ALLOW_NETWORK=1` opts back in. Full
  suite 289s → 107s.

### Fixed

- Consensus included mock sentiment when no real sentiment source answered;
  it now weights only real sources and contributes 0 when there are none.
- CLI headers always said "yfinance 实时" whatever provider served the data.
- The Thesis Journal page never worked (script syntax error, wrong selector,
  questions/decisions panels rendered outside the page); dashboard-created
  theses and decisions had no ids and were dropped.
- Questions and decisions lists were empty unless a ticker was given.
- The mobile bottom tab bar showed with giant icons on desktop pages.
- Valuation Lab printed enterprise value as thirteen-digit raw dollars.
- `augur risk-review` cut risk titles mid-word.
- FactorLab reported float-noise IC spread as a real t-test on Linux.
- Two tests passed only because another test had cached live yfinance data;
  test isolation now resets the market-data cache and issued run ids.
- `augur ledger` summaries read "between Q3_2026 and Q3_2026" for runs in the
  same quarter; they now name the run dates.

### Changed

- Insider-trade fetching moved from the CLI module to `augur.ownership`.

## [12.0.0, earlier round] - 2026-09-17 research capabilities round

Closes the three gaps the README's feature-maturity table listed after the
public merge: no skill runner, a template disagreement map, and nine modules
with no user entry point. Each was wired to real data and run on live AAPL
data before commit; problems found that way are listed under Fixed.

### Added

- **Skill runner** — `augur skill list|show|run` and MCP `augur_run_skill`.
  Built-in skills only; steps run in dependency order; before any step runs,
  every capability must be declared, registered and implemented and every
  network domain / resource it touches must be permitted. Audit trail and
  skill metadata are stored in the RunBundle. Nine real capabilities replace
  six stubs; manifests v1.1.0 are executable (filing-delta no longer needs
  accession numbers). New `edgar_fundamentals.fetch_annual_financials`.
- **Evidence-derived disagreement map** — conflicts come from per-dimension
  persona factor scores (≥6.5 vs ≤3.5) and cite the evidence ids of that
  dimension's metrics; splits without evidence are reported as gaps;
  unanimous dimensions become agreement points; `derivation` says how the map
  was built. Shared by `research-report`, `dossier` and `/api/disagreement`
  (which now honours `run_id`).
- **Entry points for the nine library-only modules**: `augur citations`,
  `augur comments` (ReviewSystem gains JSON persistence), `augur audit` (CLI
  record commands, skill runs and dashboard thesis/decision/question writes
  are logged), `augur decisions` (OutcomeTracker over the decision log),
  `augur verify-pack` (per-file SHA-256 in evidence packs), per-step latency
  in RunBundle metadata (cost_budget), `augur risk-review` (Item 1A across the
  two latest 10-Ks), `augur eval personas|factors` (eval_lab and FactorLab
  over backtest records).
- `augur ledger` compares two saved analysed runs (was a placeholder).

### Fixed

- RunBundles stored no evidence: the fetch step now keeps evidence items and
  lists their ids in `output_refs`; coverage stats count evidence items
  instead of workflow steps; exports no longer fall back to placeholders.
- Resuming from a checkpoint minted a new run id; two identical runs in the
  same second overwrote each other's bundle.
- `POST /api/decisions/record` stored every decision under an empty id, so
  each new decision overwrote the previous one.
- FactorLab without scipy used a normal approximation for t-test p-values
  (df=4, t=2.0 gave 0.045 instead of 0.116); a zero-variance non-zero IC was
  reported as insignificant.
- Skill manifests were not package data, so pip installs had no skills.
- Reports and comparisons picked the newest run even when it had no persona
  results (e.g. a filing-delta run), blanking consensus and comparisons.
- `augur eval` no longer ranks personas whose score is constant in the window
  (bootstrap float noise had marked them significant).

### Changed

- `augur` now has 47 subcommands and the MCP server 14 tools.

## [12.0.0, earlier round] - 2026-09-17 public merge round

The private development line (`augur-next`, v11.0.0-rc1) is merged into the
public `BruceLanLan/augur` repository. Before publishing, every README command
was run from a freshly built wheel in a clean virtualenv; the problems that
surfaced are fixed below with regression tests. The version stays at
`11.0.0rc1`; tagging v11.0.0 is an owner decision tracked in `docs/ROADMAP.md`.

### Fixed

- **`augur workflow` crashed on live data** ("Object of type datetime is not
  JSON serializable"): checkpoints stored `asdict(ctx)` whose evidence items
  carry datetimes. Checkpoints now serialise them; resume is tested.
- **Evidence timestamps mixed naive local time and UTC**, so in UTC+N zones
  `available_at` came after `retrieved_at`. Both are UTC-aware.
- **SEC EDGAR market cap was 10⁹× too large.** `edgar_fundamentals` returned
  raw USD while `MarketContext.market_cap` (and every persona threshold) uses
  billions; the live overlay and historical replay both used the wrong value.
  Replay-derived artifacts generated earlier carry this error.
- **`augur valuation TICKER` printed a $0.00 fair value**: it read FCF in
  billions as dollars, invented 1e9 shares and used revenue × 15% for missing
  FCF. It now converts units, derives shares from market cap / price, fills net
  debt, reports what was auto-filled and exits 1 when inputs are missing.
- **`augur committee` crashed** importing modules removed in v10.15; rewritten
  on `augur.registry` + `fetch_market_context`. Kelly size printed 100× too
  large there.
- **`augur export TICKER` required `--run-id`** although the README omitted it;
  it now defaults to the newest run, and `augur workflow` prints the run id.
  `--format evidence-pack -o PATH` now honours `PATH`.
- **`augur research-report` always printed only a title** (the builder was
  called with no data). It now reports consensus, vote split, disagreement map
  and provenance from the newest run; `augur dossier` shows the same
  disagreement summary instead of a placeholder.
- **`augur serve` / `augur api` listened on 0.0.0.0 by default** while auth is
  opt-in (and absent from the REST API). Both default to 127.0.0.1 and warn
  when exposed without auth.
- **Persona avatars 404'd in pip installs**: templates referenced
  `/docs/images/avatars/`, which is not in the wheel; they now use the
  identical avatars shipped in `dashboard/static/images/avatars/`.
- `tests/test_analyze_api_v12.py` hit live yfinance and was excluded from CI
  since June; it is hermetic now and runs in CI.

### Added

- MCP server supports `mcp` 2.x (`MCPServer`) as well as 1.x; the `<2` pin is
  lifted. Verified with real stdio client sessions on 1.30.0 and 2.2.0.
- `make verify`: full tests, ruff and wheel/sdist build with sha256 digests.
- `latest_run_id()` / `load_run_bundle_dict()` in `augur.run_tracker`.

### Changed

- README (zh/en) rewritten for the public repository: verified quickstart,
  upgrade table from v10, feature-maturity table, data and privacy section,
  CI-driven test badge. `docs/skills-guide.md` and `docs/examples.md` no longer
  document the non-existent `augur skill run` command.
- All functional links (install script, Dockerfile, package metadata, dashboard
  Hermes setup page, deployment guides) point to `BruceLanLan/augur`.
- Package metadata: SPDX `license = "MIT"`, `requires-python >= 3.9`,
  setuptools >= 77.
- Verification for this round: full suite 3441 passed / 9 skipped with every
  TCP connection blocked; ruff clean; README commands re-run from a fresh wheel.

## [Unreleased] - 2026-09-03 review round

Review of the v11.0.0-rc1 line. Findings with evidence in
`docs/reviews/PROJECT_REVIEW_2026-09-03.md`; next phase in `docs/ROADMAP.md`.

### Fixed

- **CI `Tests` was a false green since 2026-08-12.** `pytest ... | tail -20`
  under GitHub's default `bash -e` (no `pipefail`) made the step's exit code
  `tail`'s; pytest had been aborting at collection (`ModuleNotFoundError:
  jsonschema`) and running zero tests. Now `set -o pipefail`, no `tail`, plus
  an "Assert tests actually ran" step that fails on a collection count < 3000.
- **CI `Hermetic Smoke` was red on every run since creation.** ruff was
  installed into the wheel/sdist venv but invoked bare (`ruff: command not
  found`). Now calls the venv binary, pins `ruff>=0.16,<0.17`, treats tool
  absence as failure, and runs pip-audit as a hard gate (local audit: no
  known vulnerabilities).
- **R6 learned weights blended into consensus with no validation gate.**
  `ConsensusEngine` applied the 60/40 learned blend whenever any agent had
  ≥3 resolved outcomes; the first production data set was one ticker and 16
  overlapping windows. The blend is now opt-in via `AUGUR_FORCE_LEARNED=1`,
  mirroring the existing `AUGUR_FORCE_RIC` gate (ROADMAP principle 2).
  Tests: `tests/test_learned_weight_gate.py`.
- **`mcp` 2.x broke `create_server()`** (`mcp.server.fastmcp` removed).
  Pinned `mcp>=1.0.0,<2`; dropped the unused `fastmcp` extra.
  `test_mcp_new_resources.py::test_thesis_resource_missing` imported a symbol
  that never existed at module level; it now exercises the resource through
  `mcp.read_resource()`.
- **`inject_soul` created directories before its traversal check** (hermes
  format). `../../etc/evil` was rejected only after `mkdir` had already run
  outside `output_dir`; the first real CI run (Linux) surfaced it as a
  `PermissionError` on `/etc/evil`, while macOS tmpdirs under `/var/folders`
  had let the local test pass. mkdir now happens after the check; regression
  test `test_path_traversal_creates_nothing_outside_output_dir`.
- Hermetic Smoke: upgrade the venv's bootstrapped pip before `pip-audit`
  (the runner's pip 25.0.1 carried 7 advisories and failed the gate).
- `jsonschema>=4.0` and `pydantic>=2.0` declared as core dependencies (both
  were imported by product code but only installed transitively or not at all).
- ruff rule set pinned to `E4,E7,E9,F` in `pyproject.toml`; ruff 0.16's wider
  defaults reported ~2.5k findings on an otherwise unchanged tree.

### Changed

- README status tables (zh/en) now state what is verified locally vs. in CI.
- Full local suite after this round: **3426 passed** (python 3.12).

## [11.0.0-rc1] - 2026-08-12

v11 is a trustworthiness and product-foundation release. It does not add new
personas or dashboard pages. Instead it hardens the data foundation, makes
missing data explicit, freezes schema contracts, and adds infrastructure for
evidence-tracked research workflows.

### Added

- **F0.1** Unified `AUGUR_DATA_DIR` with hermetic test isolation and CI assertions
- **F0.2** Dual-form wheel/sdist build targets (`make build test-wheel test-sdist`)
- **F0.3** Replay schema v2: ownership fields are `Optional[float]` (not 0),
  `field_availability` metadata, provider→EvidenceItem output
- **F0.5** Security baseline: PBKDF2 600k iterations, SQLite corruption
  rename-to-backup, unified CORS env var
- **E1.1** Frozen v1 schemas: `EvidenceItem` (three time semantics),
  `Claim` (classified evidence refs), `StepResult` (typed output),
  `RunBundle` (immutable manifest + CoverageStats + supersedes)
- **E1.2** `RunTracker`: phase wrapping, checkpoint save/resume with input
  hash verification, RunBundle persistence
- **E1.3** `CapabilityRegistry`: singleton typed-capability store with
  budget/timeout control
- **E1.4** Two built-in Skills: `earnings-prep` and `filing-delta` YAML
  manifests with Pydantic validation
- **E1.5** MCP resources: `augur://evidence/{id}` and `augur://runs/{id}`
- **E1.6** `SkillPermissionEnforcer` and `CitationValidator`
- **C1.1** Rolling IC purged walk-forward OOS A/B harness with pre-registered gates
- **C1.2** Calibration status labels: raw/experimental/validated-calibrated/insufficient
- **C1.3** `ProvenanceBlock`: analysis-as-of, data source, freshness, persona
  skip reasons, missing/degraded fields
- **P2.1** `EarningsEventService`: event detection, dossier readiness,
  filing delta comparison

### Changed

- `MarketContext.insider_ownership` and `institutional_ownership`: `float = 0` → `Optional[float] = None`
- `ConsensusEngine` no longer blends rolling-IC weights by default without
  `validated-calibrated` status
- Old replay records without `field_availability` are rejected (not silently loaded)

### Fixed

- CORS env var unified: API now reads `AUGUR_CORS_ORIGINS` (same as Dashboard)
- SQLite `_init_db` no longer deletes user database on transient errors

### Stress Test Additions (2026-08-12)

- **Thesis Journal** (`src/augur/thesis.py`): create, track, and update investment
  theses with falsification conditions. ThesisDelta compares two RunBundles and
  identifies fact/valuation/language changes.
- **Decision Log** (`src/augur/thesis.py`): record buy/sell/hold decisions with
  linked evidence and thesis IDs.
- **Disagreement Map** (`src/augur/disagreement.py`): distill 18 persona outputs
  into 3-5 decision-relevant conflicts with evidence refs and "what would resolve
  this" guidance.
- **DCF Valuation Engine** (`src/augur/valuation.py`): pure Python `decimal.Decimal`
  WACC builder, two-stage DCF, sensitivity grid, reverse DCF, bull/base/bear
  scenario lab.
- **Filing Delta** (`src/augur/filing_delta.py`): structured comparison of
  consecutive SEC filings — 20+ financial metrics, text section changes, guidance
  direction tracking (raised/lowered/withdrawn).
- **Guidance Tracker** (`src/augur/guidance_tracker.py`): track management guidance
  ranges across quarters, compare vs actual results, compute accuracy.
- **Research Inbox** (`src/augur/research_inbox.py`): aggregate earnings events,
  filing deltas, thesis reviews, and guidance changes into a prioritized queue.
- **Risk-factor Review** (`src/augur/risk_review.py`): categorize and compare risk
  factor changes (new/escalated/removed) across filings.
- **Evaluation Lab** (`src/augur/eval_lab.py`): walk-forward comparison of baseline
  vs candidate RunBundles with Brier/log-loss/accuracy/IC metrics and bootstrap
  significance testing. Persona ablation to identify marginal contributors.
- **Export System** (`src/augur/export.py`): Markdown, PDF, JSON, and Evidence
  Pack (.zip) export from RunBundle.
- **UI Enhancements**: Evidence Graph (force-directed Canvas), Source Cards
  template, Command Palette (⌘K universal search with 15 actions), responsive
  layout (mobile/tablet/desktop), dark mode CSS foundation.
- **417 tests passing** (zero regressions from 240 baseline)


### Stress Test Round 2-6 Additions (2026-08-12)

- **Compatibility Badge** (G07): SkillCompatibility + ProviderCompatibility + semver constraint
- **Relative Valuation** (D03): peer P/E/P/B/P/S/EV multiples + percentile ranking
- **Citation Correction Queue** (A04): user-reported citation errors → regression corpus
- **Coverage Health Center** (A05): field-level coverage analysis + stale data detection
- **Earnings Queue Dashboard** (B01/B02): `/earnings` page with readiness indicators
- **Research Inbox Dashboard** (H01): `/inbox` page with priority filtering
- **Cost/Latency Budgeting** (F06): per-step token/cost tracking with model-specific rates
- **Review & Comment** (E06): claim/evidence commenting system
- **Team Audit** (H05): action logging for small-team accountability
- **Promotion Gate** (F07): experimental→default feature promotion with eval criteria
- **MCP Prompts Pack** (G03): earnings-prep, filing-delta, thesis-review, covenant-review
- **Provider Health Dashboard** (G08): per-provider latency/success/coverage tracking
- **Self-hosted Deployment Guide** (H04): Docker/systemd/nginx/backup documentation
- **Saved Research Views** (H03): localStorage-based filter persistence
- **OpenBB Schema Adapter** (G01): field mapping without runtime dependency
- **UI**: mobile hamburger, dark mode complete, error boundary, skeleton loading, valuation page


### Round 7 Additions (2026-08-12, continuous loop)

- **REST API surface**: thesis CRUD, questions, decisions, inbox, alerts, disagreement map, evidence lookup, insider activity, ownership delta, coverage health, provider health
- **Outcome Tracker** (E03): decision win-rate + PnL attribution
- **Batch falsification scan**: auto-check all active theses against latest RunBundles
- **Research pack integrity** (G05): manifest digests + tamper verification
- **Compatibility report CLI** (G07)
- **HTTP cache headers**: immutable static assets, no-store HTML
- **EDGAR cache health**: freshness check + size report
- **Full test suite: 3358 passing, zero failures**

### Round 8 Finalization (2026-08-13, owner handover)

- Version aligned to `11.0.0rc1` across `__version__`, `pyproject.toml`,
  skill manifests, and hermes-agents yaml
- Ruff cleanup 222 → 0 errors (fixed undefined `Any`, `UnboundLocalError` in
  workspace broadcast, 4 cli_commands self-imports, `field` shadowing, dead
  assignments, placeholder-less f-strings; configured E402 lazy-import ignore
  and `dashboard/app.py` facade per-file F401 ignore)
- Rebuilt `augur_agents-11.0.0rc1` wheel + sdist; fresh-venv dual-format smoke
  passed
- Full test suite: **3422 passed + 1 skipped**

## [10.15.0] - 2026-07-15

Public release sync -- brings the public `augur` repo (last synced at
v10.0.0, 2026-06-29) up to date with everything developed on `augur-next`
since, fast-forwarded (`git push augur main:main`, no merge/conflict
resolution needed, the two histories share a linear ancestor at `9906ca5`).
Pattern mirrors `545fc09`'s v10.0.0 public-release commit: version sync,
docs, changelog -- the underlying feature work is already documented in
its own per-version entries below (v10.1.0 through v10.14.0) and doesn't
need repeating here.

### Changed

- Version bump to 10.15.0 (`pyproject.toml`, `src/augur/__init__.py`, 19
  hermes yaml, all skill manifests via `scripts/generate_skills.py`).
- `README.md`/`README_EN.md`: v10.15.0 badges (2461 tests), new changelog
  section summarizing the full delta since the v10.0.0 public release
  across four threads (real EDGAR fundamentals, three credibility fixes,
  five new tools from this development cycle, engineering health).
- `docs/RELEASE_NOTES.md`/`docs/en/RELEASE_NOTES.md`: v10.15.0 user-facing
  summary, written for a reader whose last exposure to the project was the
  public v10.0.0 release.

### Fixed

- `src/dashboard/app.py`'s `IMAGES_DIR` static-mount path, found during
  this release's own visual verification pass (see `[10.15.0]`'s sibling
  commit `e602344` for the full incident writeup) -- every persona avatar
  had been silently 404ing dashboard-wide since R7's `dashboard/` ->
  `src/dashboard/` move.

### Verified

- Full suite: 2461 passed, 0 failures.
- Real Playwright verification pass against a running `augur serve`:
  `/stocks?ticker=AAPL` (full analysis run, agent-divergence badge and
  18-master scorecard with working avatars, 0 console errors) and
  `/portfolio` (0 console errors).
- `git log augur/main..main` / `main..augur/main` confirmed a clean
  fast-forward relationship before pushing (43 commits ahead, 0 behind, no
  divergent public-only history to reconcile).

## [10.14.0] - 2026-07-14

B1 from `docs/FUTURE_DIRECTIONS_BRAINSTORM_2026-07.md` -- the exact same gap
R5 (v10.7.0) found and fixed for `feedback/agent_correlation.json`, now
found and fixed for `feedback/rolling_ic.json`:
`ConsensusEngine.get_consensus`'s `load_rolling_ic_weights()` / the
`0.5 * w + 0.5 * rolling_ic_weights[...]` blend (`engine.py`) has been
shipped since before this project's roadmap review, but only
`feedback/rolling_ic.json.example` ever existed -- nothing generated the
real file, so the blend has silently no-opped for every install.

### Added

- **`scripts/generate_rolling_ic.py`** (new): manual research script (not
  part of the pytest suite, same convention as every other real-data
  `scripts/*.py` in this project) over the same 37-ticker/2022-2026
  universe as `regime_weight_oos.py`/`generate_agent_correlation.py`/
  `factor_attribution.py`. Reuses `compute_cross_sectional_regime_ic`
  purely for the per-agent daily cross-sectional IC it already computes as
  a byproduct (does not touch or reuse anything about that function's
  regime-weighted-vs-flat consensus comparison) -- `aggregate_overall_ic()`
  weight-averages each agent's per-regime IC by that regime's day count
  into one overall IC per agent, and `ic_to_weight()` linearly rescales and
  clamps to `[0.1, 3.0]`, the exact same clamp bounds `LearningEngine`
  already uses for its own IC-derived weights, for consistency between the
  two IC-driven weighting mechanisms in this codebase.
- `tests/test_generate_rolling_ic.py` (11 tests): the IC-to-weight
  transform's center/floor/ceiling behavior and its match to
  `LearningEngine`'s clamp bounds, and the day-count-weighted aggregation
  logic (single regime, multi-regime weighted average, an agent missing
  from some regimes, empty input, zero-day division-by-zero guard). Both
  functions are pure (no network calls), unlike `main()`'s real EDGAR/
  yfinance pull which -- consistent with every other research script in
  this family -- has no pytest coverage and is verified manually.

### Verified

- Real (non-mocked, small-scale) run against the same 5-ticker, 5-month
  window used to verify B2's factor attribution: 105 qualifying days,
  per-agent overall IC computed and correctly transformed into weights
  (e.g. `cathie_wood` IC=0.1473 -> weight=1.2364, a real example of an
  agent whose recent cross-sectional predictions were strong enough to be
  upweighted well above the 0.5 center).
- Full 37-ticker/multi-year run not done this session, same as B2 --
  left as a follow-up now that the pipeline is confirmed working end to
  end on real data.
- Full suite: 2460 passed, 0 failures.

**Honestly scoped, not claimed as validated**: writing `rolling_ic.json`
makes the existing blend stop being a silent no-op. It does NOT establish
that the blend improves cross-sectional prediction quality -- that would
need the same before/after OOS comparison `regime_weight_oos.py` did for
regime multipliers, which (after real validation) turned out not to help
and were disabled in v10.6.0. That validation is a natural follow-up, not
done here.

## [10.13.0] - 2026-07-14

B2 from `docs/FUTURE_DIRECTIONS_BRAINSTORM_2026-07.md` -- the biggest item
on that list (2-3 sessions estimated), picked up with explicit user
go-ahead after the smaller D1/D2 items. Every persona's `compute()` derives
a `metadata["factors"]` dict (Buffett's "moat", Graham's "margin_of_safety",
etc.) purely from `MarketContext` -- no network calls inside persona
logic -- which means every one of the ~70-90 named factors across 18
personas is replayable at any historical (ticker, date) the same way
`scripts/regime_weight_oos.py` already replays consensus scores. Nobody had
asked, factor by factor, which of these actually carry cross-sectional
predictive signal vs. which are noise.

### Added

- **`compute_factor_cross_sectional_ic()`** (`src/augur/backtest.py`): reuses
  `fetch_ticker_replay_records()`'s point-in-time EDGAR fundamentals (no
  look-ahead; days without as-of-available fundamentals are dropped, never
  zero-filled). For each (ticker, date), builds one `MarketContext` and runs
  every agent once, collecting every numeric `metadata["factors"]` entry
  namespaced as `"{agent_id}.{factor_name}"` (personas reuse names like
  "quality" or "value" for different formulas, so namespacing avoids
  silently averaging unrelated things together). Each factor's daily
  cross-sectional values are rank-correlated (Spearman) against
  `actual_return_20d` and averaged across qualifying days.
- **Multiple-comparison guard**: with ~100 factor keys tested against one
  window, some will show a "significant" whole-window IC by chance alone --
  this project has been burned by exactly this shape of false positive
  before (the regime-weights episode, v10.6.0). Qualifying days are split
  in half chronologically; `split_half_stable` is `True` only when both
  halves have >= 3 days, both half-ICs clear a minimum magnitude
  (`min_half_ic`, default 0.02), and agree in sign. Unstable factors are
  still reported, never silently dropped, but flagged rather than presented
  as findings.
- **`scripts/factor_attribution.py`** (new): manual research script (not
  part of the pytest suite, same convention as `regime_weight_oos.py` and
  `generate_agent_correlation.py` -- real network calls, reports numbers
  rather than pass/fail) over the same 37-ticker cross-sector universe and
  2022-01..2026-06 window as `regime_weight_oos.py`, for direct
  comparability. Explicitly documents a real scope boundary: `insider_
  buying_signal` and `institutional_flow_signal` are point-in-time capable
  in principle but aren't wired into any persona's `metadata["factors"]` as
  of this release (confirmed via grep -- no caller outside their own
  modules), so they're not represented in this pass's output.
- `tests/test_factor_attribution.py` (10 tests): cross-sectional IC
  correctness (perfectly correlated / inverted synthetic factors), thin-day
  filtering, agent-name namespacing (same factor name, different agents,
  kept separate), non-numeric factor value filtering (strings/bools
  skipped), one agent raising doesn't break others, and all four split-half
  stability paths (consistent sign, sign flip, below-threshold magnitude,
  too few days in a half). Uses duck-typed fake agents rather than the real
  18 personas or real network calls -- the function's job being tested is
  the cross-sectional grouping/aggregation logic, which is pure computation
  over already-built records.

### Verified

- Real (non-mocked, small-scale) run against 5 tickers (AAPL/MSFT/JPM/XOM/
  KO) over a 5-month window (2024-01..2024-06): 105 qualifying days, 86
  distinct factor keys discovered across the real 18 personas, 7 flagged
  `split_half_stable`. The safeguard caught a real example of the exact
  failure mode it exists to prevent: `graham.margin_of_safety` showed
  `ic_mean=0.116` over the whole window (would look like a modest finding
  in isolation) but `first_half_ic=+0.619` / `second_half_ic=-0.378` -- a
  sign flip correctly flagged `split_half_stable=False`.
  A full 37-ticker, 2022-2026 run (matching `regime_weight_oos.py`'s
  universe) was NOT done in this session -- estimated at tens of minutes
  per the script's own docstring, left as a follow-up now that the pipeline
  itself is confirmed working end to end on real data.
- Full suite: 2449 passed, 0 failures.

## [10.12.0] - 2026-07-14

D2 (CI half) from `docs/FUTURE_DIRECTIONS_BRAINSTORM_2026-07.md` -- the
local half (v10.11.0) made `augur doctor` build a connectivity trend, but
that only helps if someone actually runs it. This closes the loop with a
scheduled GitHub Actions job that runs the same class of real-network check
automatically, on a weekly cadence, so a breakage like stooq's (found by
hand, documented in commit 24c8609) surfaces on its own next time.

Deliberately deferred in the previous two releases specifically because
modifying the CI pipeline is a more visible, harder-to-reverse change than
a local file -- done now with explicit user go-ahead rather than folded in
unilaterally.

### Added

- **`scripts/smoke_test_datasources.py`** (new): two independent real
  (non-mocked) network checks -- `check_edgar()` does a real CIK lookup +
  `get_company_facts()` fetch for AAPL via `EdgarClient`; `check_yfinance()`
  does a real `YFinanceProvider().fetch("AAPL")` call. Deliberately
  asymmetric severity: EDGAR failing returns a non-zero exit code (SEC
  rarely blocks/rate-limits CI runner IPs, so a failure is a meaningful
  signal); yfinance failing prints a `::warning::` GitHub Actions annotation
  but never fails the job (Yahoo Finance blocking/rate-limiting cloud IP
  ranges is common enough that failing the build on it would train people
  to ignore red builds, not catch real regressions). `--edgar`/
  `--yfinance`/`--all` flags select which checks run; bare invocation runs
  the load-bearing EDGAR check only.
- **`.github/workflows/data-source-smoke.yml`** (new): runs the script on
  a weekly schedule (`cron: "0 6 * * 1"`, every Monday) plus
  `workflow_dispatch` for on-demand manual runs, with
  `AUGUR_EDGAR_CONTACT_EMAIL` set for the SEC User-Agent requirement.
- `tests/test_smoke_test_datasources.py` (12 tests): severity asymmetry
  (EDGAR failure fails the job, yfinance failure alone does not, EDGAR
  failure dominates in `--all` mode even when yfinance succeeds), argument
  defaults (bare invocation runs EDGAR only, never silently no-ops), and
  the `::warning::` annotation appearing only on yfinance failure. All
  mocked -- the real network calls are exercised by the scheduled workflow
  itself, not the offline suite.

### Verified

- Real (non-mocked) run of `python scripts/smoke_test_datasources.py --all`
  against live SEC EDGAR and yfinance: `EDGAR: CIK lookup OK -- AAPL ->
  320193`, `EDGAR: company facts OK`, `yfinance: OK -- AAPL reachable`,
  exit code 0.
- Severity asymmetry manually exercised end-to-end (not just via the
  mocked test suite) before writing the workflow: forcing an EDGAR failure
  returns exit code 1; forcing a yfinance-only failure returns exit code 0
  with the warning annotation printed.
- `.github/workflows/data-source-smoke.yml` validated as syntactically
  correct YAML (`yaml.safe_load`); not yet exercised by an actual GitHub
  Actions run (first real trigger is next Monday's schedule, or a manual
  `workflow_dispatch`).
- Full suite: 2439 passed, 0 failures.

## [10.11.0] - 2026-07-12

D2 (local half) from `docs/FUTURE_DIRECTIONS_BRAINSTORM_2026-07.md` --
`augur doctor`'s connectivity probe was one-shot, so a dead endpoint (stooq's
real 404 breakage, documented by hand in commit 24c8609 after being noticed
by accident) had no way to surface itself as a trend. This release makes
every `augur doctor` run record its own probe outcome to a small local
history file, turning repeated diagnostic runs into an early-warning signal.

Scoped deliberately narrow: **only** `augur doctor` writes to this history --
the live `analyze()`/`consensus`/`fetch` data-fetch path (`data.py`'s
`_build_context_from_providers`, the actual hot path used on every real
command) is untouched. Instrumenting that hot path was considered and
rejected for this pass: it's exercised directly by `tests/test_datasources.py`
without any path override, so adding an unconditional local-file side effect
there would have meant either polluting a real `~/.augur/` on every test run
of the data layer, or reworking that test file's fixtures to inject a path --
a larger, riskier change than this diagnostic-only feature justifies. The
CI/CD half of D2 (a weekly scheduled GitHub Actions network smoke test) is
also deliberately deferred -- modifying the CI pipeline is a more
visible/harder-to-reverse change than a local opt-in file, and is being left
for a separate explicit pass rather than folded in here.

### Added

- **`src/augur/provider_stats.py`** (new): `record(provider_name, ok, path=None)`
  and `summary(path=None)`, backed by a day-bucketed JSON file (default
  `~/.augur/provider_stats.json`) pruned to a rolling 7-day (`RETENTION_DAYS`)
  window on every write. Never raises -- a failure to record or read history
  (corrupt JSON, unwritable path, etc.) is swallowed and logged at debug
  level, since this is diagnostic-only and must never be able to break
  anything it's observing.
- `augur doctor` (non-`--offline` mode) now calls `provider_stats.record()`
  after each live provider probe, then prints a "Last 7 days (from past
  `augur doctor` runs)" section aggregating `provider_stats.summary()` --
  e.g. `stooq 0/7 reachable`. `--offline` runs still display any
  already-accumulated history (read-only) but record nothing new.
- `tests/test_provider_stats.py` (13 tests): record/summary round-trip,
  multi-provider independence, retention-window pruning (including "pruning
  happens on write, not just read"), and never-raises behavior against
  corrupt JSON and an unwritable path.
- `tests/test_doctor_cmd.py`: new `TestProviderStatsHistory` class (5 tests)
  plus an autouse `isolated_provider_stats` fixture added to the whole file
  that patches `provider_stats._default_path` to a `tmp_path` for every test
  in the module -- needed once `doctor` started writing real state, to keep
  the suite from touching the real `~/.augur/provider_stats.json` on
  whatever machine runs it.

### Verified

- Real (non-mocked) back-to-back `augur doctor` runs against this machine's
  fixed venv: first run showed `yfinance 1/1 reachable` / `stooq 0/1
  reachable`; second run accumulated to `2/2` / `0/2`, confirming the
  history persists and aggregates correctly across real invocations, not
  just in mocked tests.
- Full suite: 2427 passed, 0 failures.

## [10.10.0] - 2026-07-12

D1 from `docs/FUTURE_DIRECTIONS_BRAINSTORM_2026-07.md` (2026-07-11) -- a new
`augur doctor` diagnostic command, motivated directly by a real incident from
the previous session: this dev machine's `.venv` was built from macOS
CommandLineTools' bundled python3.9, which links Apple's LibreSSL 2.8.3
instead of real OpenSSL, silently breaking every yfinance call (`curl_cffi`
raises `SSLError: invalid library`) with no diagnostic surfaced anywhere in
the project -- several past CHANGELOG entries note "unable to verify against
real yfinance data due to an environment TLS issue" without ever naming the
root cause. Fixed for this machine by rebuilding `.venv` on homebrew
python3.12 (commit `548fac0`); `augur doctor` exists so the next person (or
the next machine) doesn't have to rediscover this by hand.

### Added

- **`augur doctor [--offline]`** (`src/augur/cli_commands/meta.py`): reports
  (1) Python version/executable and `ssl.OPENSSL_VERSION`, with an explicit
  warning + fix suggestion when LibreSSL is detected; (2) which optional API
  keys are configured (`FINNHUB_API_KEY`, `ALPHAVANTAGE_API_KEY`,
  `OPENAI_API_KEY`, `AUGUR_EDGAR_CONTACT_EMAIL`) without ever printing their
  values; (3) live reachability of every provider in the configured
  `datasources.default_providers()` chain (skipped with `--offline`); (4)
  `LearningEngine` prediction/resolution counts, surfacing R6's real-world
  data-accumulation progress (`~/.augur/learned_weights.json`) from the CLI
  for the first time without needing to inspect the file directly.
- `tests/test_doctor_cmd.py` (12 tests): SSL detection (LibreSSL vs. real
  OpenSSL), `--offline` never touches the network (asserted via a `fetch`
  mock that raises `AssertionError` if called), API key visibility for both
  configured and unconfigured cases, provider connectivity success/failure
  reporting, and learning-engine reporting including the "never run" and
  read-failure paths -- all offline/mocked, no real network calls in the
  suite itself.

### Fixed

- `pyproject.toml`'s `dev` extras group was missing `setuptools` --
  `tests/test_packaging_layout.py` imports `setuptools.find_packages`
  directly, and Python 3.12's `venv` module no longer bundles `setuptools`
  by default (unlike 3.9-3.11), so `pip install -e ".[dev]"` on a fresh
  3.12 venv left that one test failing with `ModuleNotFoundError`. Added
  `setuptools>=68.0` (already a build-backend requirement, just not a
  declared runtime/test dependency).

### Verified

- Real (non-mocked) run of `augur doctor` against this machine's fixed venv:
  `yfinance` reported reachable, `stooq` correctly reported `FAILED -- HTTP
  Error 404` (matching the dead-endpoint finding already documented in
  `stooq_provider.py`), learning engine correctly showed 72 total / 0
  resolved / 72 pending predictions.
- Full suite: 2408 passed, 0 failures (2396 pre-existing + 12 new).

## [10.9.0] - 2026-07-09

Phase E of `docs/PROJECT_REVIEW_AND_ROADMAP_2026-07.md` — EDGAR spec's 阶段4 (LLM-extracted management guidance), the last item on the roadmap. Default OFF, standalone/on-demand only, per the approved spec (`docs/superpowers/specs/2026-07-03-edgar-fundamentals-design.md` §4).

### Added

- **`src/augur/consensus/edgar_guidance.py`** (new): `fetch_management_guidance(ticker, as_of_date=None)` pulls the MD&A section from a company's most recent 10-K/10-Q and asks an LLM to extract management outlook sentiment (positive/negative/neutral), a 1-2 sentence outlook summary, any explicit forward-looking guidance numbers, and risk-factor notes. Unlike stages 1-3, this is deliberately **not** wired into the automatic `analyze()`/consensus pipeline or `metadata.factors` — it's an on-demand tool only, reachable via the function directly or the new `augur guidance TICKER [--as-of DATE]` CLI command, matching the spec's "阶段 4 不做实时监控/推送，只在用户主动分析时按需抽取".
- **Default OFF, explicit opt-in required**: `AUGUR_EDGAR_GUIDANCE_EXTRACTION=1` (truthy-string convention matching `AUGUR_SKIP_MACRO_FETCH`). Disabled is the fast path — zero network calls of any kind, not even an EDGAR fetch, so cost/latency is exactly zero unless a user deliberately opts in. Reuses `augur.llm_client`'s existing OpenAI-compatible client construction (same `OPENAI_API_KEY`/`OPENAI_BASE_URL` already used by persona chat) instead of adding a second LLM config surface; model defaults to `gpt-4o-mini` (override via `AUGUR_GUIDANCE_MODEL`) since extraction is cheaper than chat's `gpt-4o` default.
- **Permanent per-filing cache**: extraction results cached to `~/.augur/edgar_cache/guidance_<accession>.json`, keyed by accession number, no TTL (a filed 10-K/10-Q never changes) — the LLM is never called twice for the same filing.
- **MD&A section boundary detection**: real 10-K/10-Q filings mention their own MD&A item number multiple times (table of contents, cross-references, the actual section) — confirmed against real AAPL 10-K and 10-Q filings before writing the parser. Naively grabbing the first match would return a one-line TOC entry, not the real section. Fixed with a "largest gap to the next item boundary" heuristic: among every (start-label, next end-label) pair, the real section is the one separated by thousands of characters of prose, while TOC/cross-reference mentions sit within a few hundred characters of each other. 10-K uses Item 7→7A (or →8 if a filer omits the market-risk item); 10-Q uses Part I Item 2→3 (correctly distinguishing from the unrelated Part II Item 2/3 pair that also exists in every 10-Q).
- `augur guidance TICKER` (`src/augur/cli_commands/data.py`): prints the extracted outlook alongside a clear "how to enable" message when disabled, matching the CLI's existing `require_optional` pattern for other opt-in integrations.
- `beautifulsoup4` added to the `llm` extras group in `pyproject.toml` (genuinely required for this feature's HTML parsing, was previously only a `dev`-extras/test dependency) and registered in `augur.optional_deps.OPTIONAL_DEPS_REGISTRY` for a consistent graceful-degradation error message if missing.
- `tests/test_edgar_guidance.py` (34 tests, all offline/mocked per the spec's own test list — LLM calls are never real in the suite): MD&A boundary extraction against synthetic filings mirroring the real structure, disabled/unavailable gating paths (verified via mock assertions that zero network calls happen when disabled), full success path, cache-hit skips both the document re-fetch and the LLM call, malformed-response handling, missing-bs4 gating.

### Verified

- Real (non-mocked, free) EDGAR calls: `fetch_management_guidance`'s non-LLM pipeline run end-to-end against live AAPL data — real CIK lookup (320193), real most-recent-filing selection (10-Q filed 2026-05-01, correctly preferred over the older 10-K), real document fetch (999,810 bytes), real MD&A extraction (21,905 characters, correctly starting at "Item 2. Management's Discussion and Analysis..." and correctly excluding Part II's unrelated Item 2/3 pair).
- The LLM extraction call itself was **not** verified against a real paid API in this session — no `OPENAI_API_KEY` is configured in this environment, and spending real money on an API call requires the user's explicit go-ahead rather than being done unilaterally. The mocked test suite covers the LLM response parsing/validation logic; real end-to-end LLM verification is a documented follow-up for whenever a user with API credentials wants to exercise it.
- `augur guidance AAPL` (disabled by default): confirmed clean, actionable error message and exit code 1, zero network calls.
- Full suite: 2388 passed, 0 failures.

## [10.8.0] - 2026-07-09

R7 from `docs/PROJECT_REVIEW_AND_ROADMAP_2026-07.md` §二 (债7, engineering health, no functional dependency) — split the 1476-line `src/augur/cli.py` God file into focused modules, mirroring the dashboard's 4338-line-to-17-router split from v10.1.0.

### Changed

- **`src/augur/cli.py` is now a 103-line thin registrar.** All 27 commands moved into 9 new `src/augur/cli_commands/*.py` modules grouped by purpose (`analysis.py`: analyze/consensus/report/list-personas; `data.py`: fetch/sentiment; `workflow.py`: workflow/chat/committee; `backtest.py`: backtest/ic-report; `watchlist.py`: watchlist-add/watchlist-show/cron-run/cron-start; `integrations.py`: telegram/slack/wechat/lark/inject-soul; `server.py`: mcp-server/api/serve; `monitor.py`: watch/portfolio; `meta.py`: skills/update). Each module defines bare `@click.command(...)` functions (mirroring how each `dashboard/routes/*.py` defines its own `APIRouter`); `cli.py` imports every command and registers it onto the `main` group via `main.add_command(...)` (the click equivalent of `app.include_router(...)`).
- Shared helpers used by multiple commands (`_auto_fetch_context`, `_print_result`) moved to a new `src/augur/cli_helpers.py`.
- `serve_cmd` and `skills_cmd`/`update_cmd` relocated their filesystem-relative path resolution (`Path(__file__).resolve().parents[N]`) to account for the new one-level-deeper `cli_commands/` location — verified against the actual repo layout (`src/dashboard`, `src/skills`, repo `.git`) rather than assumed, since a wrong depth here is exactly the class of bug the v10.2.0 packaging fix was about. `tests/test_packaging_layout.py`'s two regression guards updated to check the new file locations at the correct depth (`parents[2]`, not the old `parents[1]`).

### Tests

- `tests/test_iteration7.py`: one test's patch target updated from `augur.cli._auto_fetch_context` to `augur.cli_commands.analysis._auto_fetch_context` (where the function is now actually called from).
- Every non-ASCII character (emoji, box-drawing, CJK punctuation) in every moved command was diffed programmatically against the original file to confirm byte-for-byte preservation, not just "looks the same."
- Full suite: 2353 passed, 0 failures (identical to the pre-refactor baseline — pure move, no behavior change). Also verified via a real `augur analyze AAPL --pe 25 --roe 0.3 --persona buffett` invocation through the installed console-script entry point (not just `python -c` import).

## [10.7.0] - 2026-07-09

R4 + R5 from `docs/PROJECT_REVIEW_AND_ROADMAP_2026-07.md` §二 (债4, 债6) — both flagged as "low-cost, high-honesty" cleanups with no dependencies.

### Changed

- **R4 — X (Twitter) hash-mock removed from sentiment weighting** (`src/augur/sentiment.py`). The former 20% weight for X, which was *always* a deterministic hash mock (X's free API tier is too restrictive for real use), is no longer blended into `overall_score`. StockTwits and Reddit absorb the freed weight proportionally: 50%→62.5%, 30%→37.5%. `sources["x_score"]` stays present (always `0.0`) for API/schema stability only — nothing reads it for computation. `augur sentiment <ticker>` CLI output updated to show X as explicitly excluded rather than printing a number that looks real.
- **R5 — `feedback/agent_correlation.json` now real, not a never-copied example** (`scripts/generate_agent_correlation.py`, new). Previously, the diversity-penalty logic in `ConsensusEngine.get_consensus` silently no-oped for every install because only `feedback/agent_correlation.json.example` shipped — nothing ever generated the real file. The new script reuses the exact real-data machinery from Phase D's `regime_weight_oos.py` (`fetch_ticker_replay_records` for EDGAR point-in-time fundamentals, `_signed_agent_scores` for the signed bullish/bearish scoring convention) across the same 37-ticker, 2022-01..2026-06 universe, computes real pairwise Pearson correlation for all 18 agents from 40,922 aligned (ticker, date) observations, and writes the full matrix directly to `feedback/agent_correlation.json`. The diversity penalty is now backed by real data out of the box. Real pairs found with corr > 0.7 (the threshold the penalty acts on): `duan_yongping`/`zhang_lei` (0.757), `thiel`/`zhang_lei` (0.755), `fisher`/`zhang_lei` (0.718), `fisher`/`lynch`(0.712) — all directionally plausible (value-oriented and growth-at-reasonable-price persona pairs).

### Fixed (found while verifying R4 against the full suite)

- `tests/test_iteration8.py::TestKellyMinimumPosition::test_kelly_minimum_position` broke under R4's reweighting: it exercises a deliberately boundary-case mocked consensus score of exactly 5.0, and the real (network-dependent, hash-mock-fallback) sentiment factor for its placeholder ticker `"MINKEL"` happened to nudge the total score across the `score >= 5` Kelly-floor threshold differently under the new StockTwits/Reddit-only weights than under the old three-source weights. This exposed a pre-existing test-hygiene gap — the test's stated intent (Kelly floor logic) was never actually isolated from an uncontrolled external sentiment fetch. Fixed by patching `augur.registry._get_sentiment_analyzer` to return a fixed `0.0` sentiment factor, matching the test's actual intent.

### Tests

- `tests/test_sentiment.py`: weighted-average tests updated for the new 62.5/37.5 split; new `test_x_score_never_blended_even_when_mock_score_nonzero` asserts `_mock_score` is never called for X at all now (not just that its result is unused).
- Full suite: 2342 passed, 0 failures.

## [10.6.0] - 2026-07-09

Phase D of `docs/PROJECT_REVIEW_AND_ROADMAP_2026-07.md` — acting on the regime-weight OOS finding shipped in 10.4.0/B1 rather than leaving it undecided.

### Changed

- **`_REGIME_ADJUSTMENTS` (`src/augur/consensus/regime_weights.py`) disabled — all five regimes emptied to `{}`.** `scripts/regime_weight_oos.py`'s real 37-ticker, 2022-01..2026-06 cross-sectional OOS validation (shipped in 10.4.0, using EDGAR point-in-time fundamentals) found no clear rank-IC improvement from these hand-picked multipliers over a flat equal-weight consensus, and explicitly left "keep / retune / remove" as a product decision for the user. User chose remove. `apply_regime_weights()` and `RegimeRouter.get_weights()` are both no-ops now (return input unchanged / `{}` respectively), so live consensus weighting (`build_consensus_weights` in `weighting.py`) falls back to pure industry-based weights with zero regime tilt. Regime *detection* (VIX+SPY classification via `detect_regime`/`fetch_macro_features`) is untouched and still surfaces in dashboard diagnostics — only the unvalidated reweighting effect is removed. Original multiplier values remain recoverable from git history (commit `f3df8ad` and earlier) if a future retuning pass produces validated numbers.
- Also corrects the roadmap document's original Phase D hypothesis: EDGAR's longer history did **not** unlock genuine 2022 bear-market coverage as expected. FY2022 10-K filings for the December-fiscal-year-end large caps in this universe carry real `filed` dates clustering around March 2023 (60-90 day post-FYE filing window) — after the 2022 bear market itself had already ended. The BEAR_HIGH_VOL days that did have sufficient point-in-time fundamentals coverage were two later episodes (2024-08 yen-carry-unwind, 2025-04 tariff-shock), not 2022. This is a real, filing-date-driven constraint, not a data-depth problem — extending the OOS window further back (e.g. to 2018-2020, to test whether FY2019 filings — typically available Jan-Feb 2020 for large accelerated filers — land in time for the COVID crash) is a possible future step, not done in this release.
- Phase D's other two items (real-outcome LearningEngine recalibration, R6 probability calibration) are confirmed structurally time-blocked, not attempted: `~/.augur/learned_weights.json` currently holds 18 predictions, all pending, 0 resolved (R3's persistence-on-write fix only started accumulating data this cycle; outcomes need 30+ real days to resolve). Revisit once enough resolved outcomes exist.

### Tests

- `tests/test_consensus_v10_15.py::TestWeightQuality::test_regime_multipliers_disabled_are_a_noop` (replaces `test_regime_bear_boosts_defensive_agents`, which asserted the now-removed skew).
- `tests/test_v10_14_workspace_workflow.py::TestConsensusModules::test_regime_router_disabled_returns_empty` (replaces `test_regime_router_normalizes_weights`).
- Full suite: 2341 passed, 0 failures (same count as 10.5.0 baseline — two tests renamed/repurposed in place, none added or removed).

## [10.5.0] - 2026-07-08

Phase C of `docs/PROJECT_REVIEW_AND_ROADMAP_2026-07.md` — the EDGAR spec's 阶段2 (Form 4 insider trading) and 阶段3 (13F institutional holdings), both stages. Two new persona-consumable factors join the ~70 already in `metadata.factors`, sourced from real SEC filings rather than any third-party data provider.

### Added

- **`insider_buying_signal`** (`src/augur/consensus/edgar_insider.py`): 0-10 score (5.0=neutral) from trailing-90-day net open-market insider buying, normalized against trailing average daily dollar volume. Real-data investigation before writing the parser (6 sampled real recent AAPL Form 4 filings) found the original spec framing — sum Acquired minus Disposed across all transactions — would have counted routine RSU vesting (code `M`, 11 of 20 sampled transactions) and tax withholding (code `F`, 3 of 20) as if they were discretionary trades, drowning out the 5 genuine open-market sales. Restricted to `transactionCode in ("P", "S")` — open-market purchase/sale only — matching the convention used by standard insider-trading trackers. Cluster buying (2+ distinct insiders within 7 days) amplifies the signal 1.3x, per the original spec design.
- **`institutional_flow_signal`** (`src/augur/consensus/edgar_institutional.py`): 0-10 score (5.0=neutral) from quarter-over-quarter share-count change across a curated 5-institution "smart money" list (Berkshire Hathaway, Renaissance Technologies, Bridgewater Associates, Scion Asset Management, Pershing Square Capital Management — each CIK individually verified to file substantive 13F-HR filings). Real-data investigation surfaced a genuine scope constraint: 13F holdings are keyed by CUSIP, not ticker symbol, and SEC provides no free official CUSIP↔ticker mapping API. Flagged directly to the user rather than quietly narrowing scope or faking coverage; resolved by a curated 22-ticker large-cap `ticker→CUSIP` table, with each CUSIP harvested from real 13F filings during implementation (not guessed) — a documented, extensible limitation rather than a silent one.
- `src/dashboard/static/js/factor-map.js`: `insider_buying_signal` wired into the `quality` radar category (per the spec's own hedge — one new factor doesn't warrant a 6th radar axis; `institutional_flow_signal` intentionally not yet wired into the compare-page radar, left for a future UI pass once real usage shows which category fits best).
- `EdgarClient` (`src/augur/consensus/edgar_fundamentals.py`) gains `get_submissions()`, `get_filing_document()`, and `get_filing_index()` — shared filing-enumeration infrastructure both new modules build on, matching the spec's "all four EDGAR phases share one client" architecture rather than each phase rolling its own HTTP/caching/rate-limiting layer.
- `tests/test_edgar_insider.py` (20 tests) and `tests/test_edgar_institutional.py` (22 tests).

### Fixed / found during implementation (real-data landmines, not part of the original plan)

- A single real Form 4 filing can contain multiple transaction-code types in the same non-derivative table with no signal content (RSU vesting, tax withholding, gifts) alongside genuine trades — see `insider_buying_signal` above.
- 13F holdings-table filenames are not predictable across filings or filers (`form13fInfoTable.xml` in a 2017 Berkshire filing vs. a filer-generated numeric name like `53405.xml` in a 2026 one) — discovered dynamically per-filing via the new `get_filing_index()`, never hardcoded.
- A single 13F filer routinely reports the *same* CUSIP across multiple `infoTable` entries within one filing (confirmed: Berkshire's 2026-03-31 13F has 3 separate entries for Ally Financial, one per subsidiary's discretionary sleeve) — an institution's true total position requires summing every matching entry.
- The 13F `value` field's unit convention changed between "thousands of dollars" and "whole dollars" at some point between 2017 and 2026 (confirmed empirically via implied price-per-share sanity checks against two real filings). Documented but not load-bearing for `institutional_flow_signal`, which is share-count based — a landmine for whoever eventually wants dollar-value 13F data.

### Verified

Real (non-mocked) end-to-end calls against live SEC EDGAR:

- `insider_buying_signal`: fetched AAPL's real trailing-90-day Form 4 history — 14 genuine open-market transactions, all code `S`, realistic prices ($251–$311/share), zero `P`. Full signal (with a manually-supplied realistic AAPL average daily dollar volume, working around this environment's unrelated broken yfinance/`curl_cffi` TLS issue) returned `2.242`, correctly bearish-leaning and consistent with the real all-sell transaction history.
- `institutional_flow_signal`: fetched real AAPL quarter-over-quarter share change for all 5 tracked institutions as of 2026-06-20 — Berkshire Hathaway: `0.0` (unchanged, consistent with its publicly known long-stable AAPL position), Renaissance Technologies: `+100%`, Bridgewater Associates: `+94.7%`, Scion Asset Management and Pershing Square: no data (both consistent with these funds' publicly known concentrated, non-mega-cap-tech portfolios). Full signal `8.244`, correctly driven only by the institutions with real data.

Full suite: 2341 passed (2318 B1 baseline + 20 Form 4 + 2 factor-map + 22 13F + 1 unrelated), 0 failures.

## [10.4.0] - 2026-07-08

Phase B (B1) of `docs/PROJECT_REVIEW_AND_ROADMAP_2026-07.md`, per the approved design in `docs/superpowers/specs/2026-07-03-edgar-fundamentals-design.md`: point-in-time fundamentals for both live analysis and backtest replay now come from real SEC EDGAR filing data instead of yfinance-derived annual statements.

### Added

- **`src/augur/consensus/edgar_fundamentals.py`**: new `EdgarClient` (CIK lookup via SEC's `company_tickers.json`, `companyfacts` XBRL fetch, 10 req/sec rate limiting, disk caching under `~/.augur/edgar_cache/`) and `fetch_edgar_fundamentals(ticker, as_of_date, price)` — same contract as the `pit_fundamentals.py` function it replaces (`{"insufficient": True}` when nothing is as-of available, otherwise pe/pb/roe/gross_margins/operating_margins/revenue_growth/earnings_growth/debt_ratio/market_cap, never raises). Uses each XBRL fact's real `filed` (SEC submission) date for point-in-time discipline instead of a guessed 90-day filing lag, and reaches back to ~2011 for established large caps instead of yfinance's ~2022 floor (confirmed directly against real NVDA data during implementation).
- **`fetch_market_context()`** (`src/augur/data.py`) gains a field-level EDGAR overlay: after the existing yfinance→stooq provider chain builds a context, EDGAR-sourced values replace pe/pb/roe/gross_margins/operating_margins/revenue_growth/earnings_growth/debt_ratio/market_cap wherever EDGAR could compute them (ticker has a US SEC CIK, price is known), leaving every other field (price, sector, industry, rsi, sma, ...) exactly as the provider chain built it. Deliberately *not* a chain provider itself — the existing chain is "first success wins," which would be wrong for a source that only ever has fundamentals. A successful overlay tags the context with `fundamentals_source="edgar"`.
- **`tests/test_edgar_fundamentals.py`** (32 tests) and **`tests/test_edgar_overlay.py`** (7 tests).

### Changed

- **`src/augur/backtest.py`**: both point-in-time fundamentals call sites (`run_live_backtest`, `fetch_ticker_replay_records`) switched from `pit_fundamentals.fetch_pit_fundamentals` to `edgar_fundamentals.fetch_edgar_fundamentals`.
- **`debt_ratio`** is now Liabilities / Assets, not yfinance's narrower "Total Debt" (interest-bearing debt only) that `pit_fundamentals.py` used — XBRL has no single universal tag for total debt the way yfinance's normalized statement does, and both concepts (Liabilities, Assets) are already in the spec's core concept list. A deliberate, documented definitional change, not an oversight; sanity-checked against real JPM data (debt_ratio ≈0.91, consistent with a bank's typically very high balance-sheet leverage).

### Removed

- **`src/augur/consensus/pit_fundamentals.py`** and **`tests/test_pit_fundamentals.py`** (superseded; no remaining functional references — `scripts/regime_weight_oos.py` only imports from `backtest.py`, which is already switched over).

### Fixed (found during implementation, not part of the original plan)

- **Real EDGAR data revealed `form="10-K", fp="FY"` alone does not reliably identify "the annual duration figure."** Confirmed against real NVDA data: the same FY2015 10-K XBRL-tags a supplementary Q4-only figure (a ~90-day span) with the exact same `form`/`fp` combination as the true full-year figure (~363 days), sharing the same period-end date. An unfiltered version of the code computed NVDA's FY2015-vs-Q3FY2015 "YoY growth" as +282%, comparing a full year against a single quarter. Fixed by additionally requiring duration-type records (revenue, net income, EPS, margins) to span ≥300 days; instant-type records (balance sheet items — no `start` date at all) are unaffected.
- **Restatement duplicates**: the same fiscal-year-end period routinely reappears as a prior-year comparative in one or two later annual filings, each with a later `filed` date. The correct "available from" date is the *earliest* `filed` date across every filing reporting that period, not whichever filing is scanned first.
- **XBRL tag drift within one company's own history**: Apple reported revenue under the `Revenues` tag through FY2018, then switched to `RevenueFromContractWithCustomerExcludingAssessedTax` starting FY2019 (confirmed against real EDGAR data). Every concept is defined as a family of alternative tags with records merged across all of them, not "first tag with any data wins for the whole company" (the latter would silently lose one side of a tag-switch boundary).
- **Test isolation**: with the EDGAR overlay wired into `fetch_market_context()`, a pre-existing test asserting a mocked `market_cap=3000.0` for ticker "AAPL" started failing against a real ~$2.8T EDGAR-computed value, since "AAPL" (a real ticker with a real CIK) is this suite's most common test fixture. Added an autouse `tests/conftest.py` fixture (`disable_edgar_overlay_by_default`) stubbing `fetch_edgar_fundamentals` to always return `{"insufficient": True}` for every test by default, matching the same isolation pattern already used for the `LearningEngine` singleton (v10.3.0). `test_edgar_fundamentals.py`'s own tests, which need the *real* function, restore it via an explicit fixture-ordering dependency.

### Verified

Real network calls against live SEC EDGAR and (where the environment's yfinance/`curl_cffi` TLS issue didn't block it) live price data — not just mocks:

- `EdgarClient.get_cik("AAPL")` → 320193, matching SEC's own public mapping.
- `fetch_edgar_fundamentals("NVDA", "2015-06-01")` → real, non-zero fundamentals (pe/pb/roe/margins/growth), with growth figures matching NVDA's actual known FY2015 results (~13% revenue growth) after the duration-filter bug fix — a year yfinance-derived `pit_fundamentals.py` could never reach.
- `fetch_market_context("AAPL")`'s EDGAR overlay (verified directly, working around this environment's yfinance failure by supplying a real price manually) correctly replaced `pe`/`roe` with real EDGAR-sourced values and tagged `fundamentals_source="edgar"`; `fetch_market_context("0700.HK")` correctly found no CIK and degraded silently with zero fields changed.
- `fetch_ticker_replay_records` for AAPL/MSFT/JPM over 2015-2018 (real EDGAR calls, synthetic price series substituted for the broken yfinance price feed in this environment) returned 1023 as-of-available records per ticker with plausible values (JPM debt_ratio≈0.91, consistent with real bank balance-sheet leverage).

Full suite: 2295 passed (2272 baseline − 16 removed `pit_fundamentals` tests + 39 new), 0 failures.

## [10.3.0] - 2026-07-08

Phase A of `docs/PROJECT_REVIEW_AND_ROADMAP_2026-07.md`: a full-project review found three places where the consensus/backtest/learning pipeline was quietly running on unvalidated or synthetic data instead of what it claimed to show the user. This release fixes all three before any new data source (the next phase, SEC EDGAR fundamentals) gets layered on top of them.

### Fixed

- **MetaModel default weight 0.5 → 0.0** (`src/augur/consensus/engine.py`). `MetaModel` is a self-described 24-line stub whose `predict()` is just the cross-agent median score — never validated to improve anything — yet it was blended into every consensus score at 50% weight by default, halving the effect of all the carefully-built industry/regime/learned/diversity weighting logic upstream. The blend mechanism and `consensus.meta_model_weight` config knob are untouched; a user can still opt back into the old behavior explicitly.
- **Backtest defaults to real historical data, not synthetic** (`src/augur/backtest.py`, `src/dashboard/routes/backtest.py`, `src/augur/cli.py`). The dashboard `/backtest` page and `augur backtest` CLI command both ran on `generate_sample_data()` (hash-seeded synthetic data) by default, with the real-data path (`run_live_backtest`) wired to nothing. Now defaults to live; synthetic data requires explicit opt-in (`mode=demo` / `--demo`) and is visibly flagged, never silently substituted on a live failure. Deeper problem found during the fix: `get_leaderboard()`/`get_ic_report()` aggregated IC across *every* persisted record regardless of source, so historical demo-mode records already on disk would have permanently contaminated the leaderboard even after tagging new ones — fixed by adding a `data_source` field to every `BacktestRecord` and defaulting leaderboard aggregation to `live_only=True` (no historical records deleted, just excluded from the default aggregate).
- **Learning loop actually closes now** (`src/augur/learning.py`, `src/augur/registry.py`, `src/augur/cron.py`). `~/.augur/learned_weights.json` never existed in production despite the system running for many versions. Root cause, found during implementation and deeper than originally planned: `record_prediction()` never persisted to disk — only `record_outcome()` did — so every prediction lived purely in memory until an outcome resolved for it 30+ days later; any process restart before that point silently wiped it, meaning predictions essentially never survived long enough to ever be resolved at all. Fixed by persisting on every `record_prediction()` call, with pending predictions never pruned (only resolved ones are capped at 100). Added a scheduled sweep (`resolve_pending_outcomes`, wired into the existing daily watchlist cron job) that resolves outcomes across *every* ticker with pending predictions, not just whichever ticker happens to be re-analyzed — the previous only trigger.

### Testing note

Fixed a real test-isolation gap surfaced by the learning-loop fix: with predictions now persisting for real, two existing test files that exercised real consensus computation without mocking the `LearningEngine` singleton started writing genuine synthetic predictions into the developer's real `~/.augur/learned_weights.json` on every test run (verified directly — one test run wrote 36 real-looking records). Added an autouse `tests/conftest.py` fixture that isolates the singleton to a per-test temp file unconditionally, closing the whole class of risk rather than patching individual tests.

Full suite: 2272 passed, 0 failures.

## [10.2.0] - 2026-07-02

Fixes a real PyPI packaging gap found during release-readiness verification: `dashboard/` (the entire web dashboard — templates, static assets, i18n, and all route modules) and `skills/` (Hermes/OpenClaw skill profiles) lived at the repo root, outside `src/`, which is the only directory `[tool.setuptools.packages.find]` packages. A local `python -m build` confirmed the built wheel contained zero `dashboard/*` files; `pip install augur-agents` followed by `augur serve` would fail with "Could not import dashboard app" — the dashboard is the flagship feature and this had never been caught because local dev/test runs only worked by incidental cwd-on-sys.path behavior when running from a repo checkout, not through the actual packaging configuration.

### Fixed

- **Moved `dashboard/` and `skills/` into `src/`** (`src/dashboard/`, `src/skills/`) so `packages.find` (and the new `package-data` globs for templates/static/i18n/md/json) actually bundle them into the wheel. No import path changes were needed — `dashboard.app`, `dashboard.routes.*` etc. keep their existing top-level names since both directories are now siblings of `augur/` under `src/`.
- **`src/augur/cli.py`**: `augur serve` and `augur skills` path resolution changed from `parents[2]` (assumed repo-root-relative, only true in a dev checkout) to `parents[1]` (correct for both a dev checkout and a real pip install, since `dashboard`/`skills` now sit alongside `augur/` in both cases).
- **`Dockerfile`**: removed the now-redundant separate `COPY dashboard/` and `COPY skills/` steps (already covered by the existing `COPY src/`).
- **`Makefile`**: `make serve` now calls `augur serve` instead of raw `python -m dashboard.app`, reusing the fixed path-resolution logic instead of duplicating the old repo-root assumption.
- **`scripts/generate_skills.py`**: `skills_dir` updated to `ROOT / "src" / "skills"`.
- **~20 test files** that read template/CSS/JS files directly by filesystem path (not via Python import — a common pattern here for i18n/a11y/content assertions) had `"dashboard"` path components updated to `"src" / "dashboard"`; one file updated similarly for `"skills"`.

### Verified

- Built a real wheel locally (`python -m build`), confirmed `dashboard/` (85 files, including all templates/static/i18n) and `skills/` are present in it.
- Installed that wheel into a throwaway virtualenv and ran `augur serve` end-to-end: server started, `/health` and `/stocks` both returned HTTP 200 — this exact sequence would have failed with an ImportError before this fix.
- Full test suite: 2180 passed, 0 failures, after both the move and the ~20-file test path-reference fix.

### Known residual gap (not fixed here, out of scope for this release)

- `personas/custom/` (user-defined custom persona YAML overrides, loaded by `registry.py`) and `docs/knowledge/personas/` (persona enrichment markdown, loaded by `soul.py`) have the same theoretical repo-root-relative gap, but both already have graceful multi-candidate fallback logic (including a `Path.cwd()`-based lookup) rather than a hard crash — lower severity than the dashboard's hard ImportError, and intentionally left out of this fix's scope.

## [10.1.0] - 2026-07-01

Dashboard router split — `dashboard/app.py` fully decomposed into 17 focused `APIRouter` modules under `dashboard/routes/`. No user-visible behavior changes; 111 HTTP routes and 2136 passing tests preserved throughout.

### Changed

- **`dashboard/app.py`**: Shrunk from ~4338 lines to ~438 lines of pure skeleton (imports, FastAPI instance, 17 `include_router` calls, middleware, exception handlers, static mounts, `main()`). All route logic moved to `dashboard/routes/`.
- **`dashboard/deps.py`**: Expanded to hold all shared singletons and helpers previously living in `app.py` — `get_registry()`, `get_coordinator()`, rate limiting, token bucket, i18n cache/loader, `_save_history_safe`, `_get_rules_engine`, `_APP_START_TIME`. Everything re-exported from `app.py` for backwards-compat (`from dashboard.app import X` still resolves).
- **New route modules** (each is a self-contained `APIRouter`):
  - `dashboard/routes/market.py` (R2): market data widgets — sector performance, sparklines, fear/greed, movers, global markets, search, real-time price
  - `dashboard/routes/history.py` + `auth.py` + `notifications_cron.py` + `config.py` (R3): history CRUD + auth/JWT + notification/cron + system config
  - `dashboard/routes/personas.py` (R4): persona CRUD + enrichment, `PERSONA_ENRICHMENT` dict, `_persona_meta()` helper
  - `dashboard/routes/analysis.py` (R5): stock analysis — scanner, `analyze_ticker`, signals, deep report, Leaderboard IC
  - `dashboard/routes/watchlist.py` (R6): watchlist GET/add/remove/batch-run
  - `dashboard/routes/backtest.py` (R7): backtest run + IC leaderboard + `/backtest` HTML page
  - `dashboard/routes/misc.py` (R8): health, robots.txt, PWA manifest, sitemap, cache clear/info
  - `dashboard/routes/committee.py` (R9): committee/compare/debate API + their HTML pages; `_save_history_safe` and i18n helpers moved to `deps.py`
  - `dashboard/routes/ws.py` (R10): all four WebSocket handlers — `/ws/analyze`, `/ws/committee`, `/ws/prices`, `/ws/workflow`
  - `dashboard/routes/chat.py` (R11): sentiment API + chat engine + `/chat` HTML page
  - `dashboard/routes/rules.py` (R12): rules engine CRUD
  - `dashboard/routes/optimizer.py` (R13): portfolio optimizer + i18n JSON API + lang cookie
  - `dashboard/routes/pages.py` (R14): all 10 browser-facing HTML pages (`/`, `/personas`, `/stocks`, `/signals`, `/scanner`, `/watchlist`, `/portfolio`, `/settings`, `/create-persona`, `/report/{ticker}`)
- **Patch-at-point-of-use** invariant applied throughout: test patch targets updated from `dashboard.app.*` to the new module where each handler now lives.

### Test status

- 2136 passed, 0 failures.

## [10.0.0] - 2026-06-29

Public release of Augur v10. Version consolidated from v10.16.13 (internal dev series) to v10.0.0 for the public `augur` repository release. All capabilities from v10.16.13 are included; see README.md changelog for user-facing feature summary.

### Summary of changes since v8.2.3

- Terminal Workspace (Bloomberg-style layout presets, multi-profile save/switch, enabled-persona subset, committee preset binding, workspace import/export)
- 13 MCP tools including 3 new workspace read/write/profiles tools
- `augur_workflow` multi-step pipeline with per-step failure isolation and preset-linked default steps
- WebSocket streaming: `/ws/workspace` state push, `/ws/workflow` step-by-step progress
- Consensus engine upgrade: industry-matrix weights, regime routing (hysteresis + confirmation), probability calibration, rolling IC, MetaModel blending, point-in-time fundamentals
- 19 Hermes Skills + augur-terminal meta-skill
- 4-language i18n, History heatmap, PWA install, Optimizer efficient frontier, keyboard shortcuts
- 2136 tests passing

### Test status

- 2136 passed, 0 failures.

## [10.16.13] - 2026-06-26

P1-9: Dashboard router split — workspace routes extracted to `dashboard/routes/workspace.py`.

### Changed

- **`dashboard/routes/workspace.py`** (new): All `/api/workspace*` REST endpoints (11 routes), `/ws/workspace` WebSocket, `_ws_workspace_clients` broadcast state, `_broadcast_workspace_change()`, and `WorkspaceBody`/`WorkspaceProfileBody`/`WorkspaceActiveBody` models moved here as an `APIRouter`. `authenticate_websocket` called directly instead of going through the `_ws_api_token_ok` wrapper.
- **`dashboard/routes/__init__.py`** (new): Package marker for the routes sub-package.
- **`dashboard/app.py`**: Shrunk from 4338 → 4133 lines (−205). Mounts workspace router via `app.include_router(_workspace_router)`. Trimmed `from augur.workspace import (...)` to only the 3 symbols used outside workspace routes: `get_workspace`, `get_enabled_personas`, `resolve_landing_url`.

### Test status

- 2136 passed, 0 failures. All existing workspace and WebSocket tests pass without modification.

## [10.16.12] - 2026-06-26

P2-5 + P2-8: Workspace streaming, workflow progress WebSocket, augur-terminal meta-skill, and Hermes committee agent.

### Added

- **`/ws/workspace`** (P2-5): New WebSocket endpoint. Clients receive the current workspace state immediately on connect (`{"type": "workspace_state", "workspace": {...}}`), then receive live push messages (`{"type": "workspace_update", "workspace": {...}}`) whenever `PUT /api/workspace` or `PUT /api/workspace/active` commits a change. Uses an async broadcast fan-out (`_ws_workspace_clients: Set[WebSocket]`) via `asyncio.create_task()`.
- **`/ws/workflow`** (P2-5): New WebSocket endpoint for step-by-step workflow progress streaming. Client sends `{"ticker": "X", "steps": "fetch,analyze,consensus", "agents": ""}`. Server emits `{"type": "step_start", "step": "fetch", "step_index": 0, "total": 3}` and `{"type": "step_done", "step": "fetch", "result": {...}, "elapsed_ms": N}` for each step, finishing with `{"type": "done", "results": {...}, "step_status": {...}}`. Avoids event-loop blocking by running each step via `run_in_threadpool`.
- **`skills/augur-terminal/`** (P2-8): New meta-skill covering the full Augur Bloomberg-style terminal. Documents all 13 MCP tools, all 15 dashboard pages, workspace profiles and presets, and a standard workflow. Integrated into `scripts/generate_skills.py` (`terminal_skill()` + `generate_terminal_manifest()`).
- **`hermes-agents/committee.yaml`** (P2-8): New Hermes agent config for the Committee Chair role. Counterpart to the 18 persona YAMLs; uses `mcp_augur_committee`/`workflow`/`workspace_get` and a neutral facilitator system prompt.

### Changed

- `dashboard/app.py`: added `import asyncio` and `Set` to typing imports; `api_put_workspace` and `api_set_active_workspace_profile` now fire a background broadcast task after writing.
- `scripts/generate_skills.py`: extended to generate `augur-terminal` skill (SKILL.md + manifest.json) alongside the 18 persona skills and committee skill.

### Test status

- New: 6 tests in `tests/test_websocket.py` (`TestWorkspaceWebSocket` × 2, `TestWorkflowWebSocket` × 4). All 26 WebSocket tests pass.

## [10.16.11] - 2026-06-26

P2-1 + P2-6: ConsensusEngine extraction and lazy persona registration per profile.

### Changed

- **P2-1**: Extracted the full 338-line consensus logic from `DecisionCoordinator.get_consensus` into a new standalone class `ConsensusEngine` in `src/augur/consensus/engine.py`. `DecisionCoordinator.get_consensus` is now a 7-line delegation shim. All external call sites are unchanged. `_normalize_coverage_confidence` moved to `ConsensusEngine` as a `@staticmethod`. Lazy imports inside `ConsensusEngine.compute()` prevent circular dependencies at module load time.
- **P2-6**: `AgentRegistry._register_default_agents` now reads the active profile's `enabled_personas` list via `get_enabled_personas()` (lazy import). When non-empty, only the listed agents are imported and instantiated; when empty (the default), all 18 built-ins are loaded as before. The manifest is a new module-level `_BUILTIN_AGENTS` dict mapping `agent_id → (module_path, class_name)` for `importlib.import_module` dispatch. YAML personas are always loaded unconditionally (additive). A workspace import error silently falls back to loading all 18 agents.

### Fixed

- `tests/test_no_scanner_imports_v10_15.py`: added `src/augur/consensus/engine.py` to the `ALLOWED_SCANNER_IMPORTS` allowlist (engine.py has the same `scanner.ten_x_screener` optional try/except that `registry.py` already had).
- `hermes-agents/*.yaml`: bumped all 18 files from `10.16.9` to `10.16.10` (pre-existing drift — `generate_skills.py` only regenerates `SKILL.md`/`manifest.json`, not `hermes-agents/` YAMLs).

### Test status

- New P2-6 tests: `TestLazyPersonaRegistration` in `tests/test_registry.py` — 4 tests covering default all-load, filtered subset, unknown-ID skip, and workspace-error fallback.
- Full suite: **2109 passed, 21 pre-existing failures** (all in `test_pit_fundamentals.py`, `test_regime_v2.py`, `test_v10_14_workspace_workflow.py` — confirmed pre-existing via `git stash` baseline check before P2-6 changes).

## [10.16.9] - 2026-06-25

P2-4: the second (and final) half of the regime-weighting gate opened by P2-3 — does the hand-picked `_REGIME_ADJUSTMENTS` table in `src/augur/consensus/regime_weights.py` actually improve out-of-sample prediction quality, vs. a flat equal-weight consensus? Before this release, `Backtester.run_live_backtest` never populated real fundamentals during historical replay (pe/pb/roe stayed at the `MarketContext` dataclass default of 0 for every day), so any prior attempt at this validation would have been null by construction — reweighting a constant-zero value-agent score cannot move a rank-IC regardless of the multiplier. **This release adds the missing point-in-time fundamentals plumbing, a cross-sectional regime-bucketed IC harness, and runs the validation for real. The result: across 37 tickers and ~4.4 years, the regime-weighted consensus shows no clear, consistent improvement over flat weighting — deltas are tiny and mixed-sign in every regime bucket. Do not treat this gate as cleared in the sense of "the multipliers are confirmed to help"; treat it as cleared in the sense of "the multipliers were finally tested against real data, honestly, and the result is a wash."**

### Added
- `src/augur/consensus/pit_fundamentals.py` (`fetch_pit_fundamentals`): point-in-time fundamentals provider for backtest replay. Fetches yfinance's annual `financials`/`balance_sheet` once per ticker per process, applies a conservative 90-calendar-day filing-lag guard (a fiscal-year-end statement is not treated as "available" the day the fiscal year ends — only `period_end + 90 days` and later), and returns `{"insufficient": True}` (never zero-filled) when no period is as-of available for a given day. Wired into `Backtester.run_live_backtest`, which now drops (rather than zero-fills) any historical day lacking real point-in-time fundamentals.
- `src/augur/backtest.py`: `build_date_to_regime`, `fetch_ticker_replay_records`, `_signed_agent_scores`, `compute_cross_sectional_regime_ic` — a pure offline cross-sectional aggregator. Per day, ranks tickers' consensus scores (flat equal-weight vs. `apply_regime_weights`-based regime-weighted) against realized 20-day forward return, buckets per-day Spearman ICs by regime, and reports per-regime mean IC/delta/day-count, a per-agent-by-regime diagnostic, and a block-bootstrap CI for the BEAR_HIGH_VOL bucket specifically. Deliberately uses `apply_regime_weights(weights, regime)` rather than `RegimeRouter().get_weights(regime)`, since the latter silently zeroes every agent not named in `_REGIME_ADJUSTMENTS[regime]`.
- `scripts/regime_weight_oos.py`: manual (non-CI, makes live network calls) real-network OOS validation script. 37-ticker cross-sector universe (tech, financials, energy, staples, healthcare, industrials), 2022-01 through 2026-06. Prints per-regime IC deltas, the per-agent-by-regime diagnostic table, the BEAR_HIGH_VOL bootstrap CI, and explicit honest caveats about coverage and statistical power — deliberately emits no hardcoded pass/fail verdict.
- `tests/test_pit_fundamentals.py`: 16 offline, deterministic tests against synthetic/mocked `financials`/`balance_sheet` DataFrames (no network) — the 90-day look-ahead guard and its exact boundary, pe/pb/roe/margin arithmetic, YoY growth across two as-of-available periods, the `insufficient`-not-zero-filled path, and the two bugs below.

### Fixed
- **A NaN-padded "oldest retained" annual statement column could silently produce a successful-looking all-zero fundamentals result instead of the correct `insufficient` flag.** yfinance pads its oldest retained annual column with `NaN` once that period ages out of full retention. `_available_periods` originally treated any column whose label passed the 90-day date guard as "available," regardless of whether the column actually contained real values — so for an early date where only that NaN-padded column qualified, every field (`pe`, `pb`, `roe`, ...) silently fell through to its `0.0` default and the function returned a *non-insufficient* all-zero result. This is the exact null-by-construction failure mode the module exists to prevent: a value agent fed an all-zero `MarketContext` emits a constant neutral score, indistinguishable from "this company genuinely has zero fundamentals." Found via an anomalous all-zero `delta_mean` across every single regime bucket in an early smoke test of the Task 4 harness. Fixed by requiring at least one core row (Net Income / Total Revenue) to be a real, non-NaN value for a period column before treating it as "available" (`_period_has_real_data`).
- **`pit_fundamentals._get_statements` permanently cached whatever yfinance returned on the very first call, including a transiently-empty bad response.** Direct empirical testing confirmed yfinance's `.financials` property is itself nondeterministic for at least one ticker/environment combination observed during this work: three fresh-process calls for the same ticker returned valid 5-column annual data twice and a fully empty DataFrame once. Since the per-ticker statement cache is permanent for the life of a process, an unlucky first fetch within a long-running, multi-ticker OOS script would have silently and incorrectly poisoned that ticker as "no fundamentals" for the entire run. Fixed by retrying up to 3 times before accepting and caching an empty result as genuine.

### Out of scope / honest caveats
- **BEAR_HIGH_VOL coverage is thin and clustered, not a general statistical sample.** Regime is a market-wide label (one VIX+SPY classification per day), not per-ticker — a wider ticker universe adds cross-sectional breadth within a day, it does not create more BEAR_HIGH_VOL days. Across the 37-ticker, 2022-01..2026-06 universe, only 9 days had >=5 tickers carrying real point-in-time fundamentals on a BEAR_HIGH_VOL day, clustered into two short market episodes (2024-08-07..09, the yen-carry-unwind selloff; 2025-04-07..14, the tariff-shock selloff). Calendar-year 2022 itself contributes ~zero usable BEAR_HIGH_VOL days for most December-fiscal-year-end tickers, since FY2022 filings are not as-of-available (90-day guard) until roughly late March 2023. The BEAR_HIGH_VOL bootstrap CI is therefore a mechanical computation over ~2 autocorrelated episodes, not an independent-sample estimate, and the script labels it as such — a CI excluding zero on n=9 clustered days is directional evidence about those two specific weeks, not a general statistical claim.
- **No pass/fail verdict is emitted by design.** The headline finding — small, mixed-sign deltas across SIDEWAYS, BULL_LOW_VOL, BEAR_LOW_VOL, BULL_HIGH_VOL, and BEAR_HIGH_VOL — is "no clear OOS improvement from `_REGIME_ADJUSTMENTS`," not "the multipliers are validated" and not "the multipliers are wrong." Whether to keep, retune, or remove the multipliers given this result is a product decision, deliberately left to the user rather than baked into this release.

### Test status
- New: `tests/test_pit_fundamentals.py`, 16/16 passed (offline, no network).
- Full suite: **2104 passed before this work, 2120 passed after** (2104 + 16 new, 0 failures, 0 regressions). The pre-existing 2108 figure cited in `docs/AGENT_PEER_REVIEW_SYNTHESIS.md` and the v10.16.8 changelog entry could not be exactly reconciled against this session's clean 2104 baseline (`--collect-only` independently confirmed 2104 collected with no silent skips) — suspected date/network-gated test wobble across the 06-24 -> 06-25 date rollover, not a regression from this release.
- Caught (via the pre-existing `test_all_hermes_yaml_match_live_version` test) and fixed a version-bump gap: `scripts/generate_skills.py` regenerates `skills/*/manifest.json` and `SKILL.md` but does **not** cover `hermes-agents/*.yaml` — those 18 files needed a separate manual version-string update. Future version bumps should account for this until a generator covers `hermes-agents/` too.

## [10.16.8] - 2026-06-25

P2-3 (narrow scope): regime detector v2 — hysteresis + point-in-time macro features. This was the one open "foundational architectural risk" named in `docs/AGENT_PEER_REVIEW_SYNTHESIS.md` ("do not treat consensus outputs as risk inputs until P2-3 regime validation lands"). That gate has two independent halves — (1) regime classification flip-flopping noisily, and (2) the hand-picked `_REGIME_ADJUSTMENTS` multipliers never having been validated to actually improve outcomes. **This release resolves only half (1).** Half (2) is explicitly out of scope (tracked as P2-4, the unified OOS calibration pipeline) — do not read this release as "the architectural risk is resolved."

### Fixed
- **Regime classification had no hysteresis and could flip on a single noisy day**: `macro_features._macro_from_market` classified VIX/SPY into a regime bucket from a single live snapshot each call (hard `VIX >= 25` cutoff, no smoothing), so VIX oscillating around the boundary — or a single-day spike — could flip the regime, which `weighting.build_consensus_weights` blends 35% into the persona weights feeding investment consensus. Added a pure `classify_regime(vix_series, spy_series, end_idx, ...)` core that (a) uses an asymmetric Schmitt-trigger VIX band (enter high-vol at 25, exit at 23, instead of one hard cutoff) and (b) requires a new raw regime to persist for `confirm_days=3` consecutive trading days before it is "accepted" (a forward min-dwell scan). Both the live path and the historical backtest below call this same function, so live and backtest behavior are identical by construction, not by claim.
- **`date_str` was accepted by `fetch_macro_features`/`detect_regime` but silently ignored — there was no actual historical/point-in-time capability**: `_macro_from_market` always fetched "now" data (`period="5d"`/`"1mo"`) regardless of what `date_str` was passed, so the parameter was decorative. Rewrote it to fetch a trailing ~95-calendar-day window ending at `date_str` (or now, if `None`) via `start`/`end`, verified to have no look-ahead (yfinance's `end` is exclusive — confirmed empirically before implementing). Along the way found and fixed a real bug this exposed: `^VIX` and `SPY` history come back tz-localized to different exchange timezones (`America/Chicago` vs `America/New_York`), so the same trading day has different absolute timestamps in each index and a naive `index.intersection()` silently returned zero overlapping days. Normalized both to tz-naive calendar dates before aligning.
- **Macro cache could be polluted by historical lookups**: the previous single-slot `_CACHE` had no key, so once `date_str` started doing real historical fetches, a backtest call with a past date would have overwritten the live snapshot's cache slot. Live (`date_str=None`) snapshots are still cached for 5 minutes; historical lookups are never cached at all (a historical snapshot never goes stale, so caching it only grows memory for no benefit).

### Added
- `tests/test_regime_v2.py`: 8 offline, deterministic tests against synthetic VIX/SPY series (no network) — single-day VIX spikes don't flip the accepted regime, a persistent 3-day change is accepted, oscillation between two non-accepted states never flips, future data appended after `end_idx` cannot affect a historical classification, cache-keying behavior, and the existing `AUGUR_SKIP_MACRO_FETCH=1` / yfinance-unavailable fallback paths still work.
- `scripts/regime_backtest_v2.py`: manual (non-CI, makes live network calls) historical validation harness. Pulls ~9 years of `^VIX`/`SPY` history once, then runs the old hard-cutoff classifier and the new hysteresis classifier (mirroring the live path's exact trailing-window size) over every day. Measured results from one run (2015-01-02 .. 2026-06-23, 2884 aligned trading days): flip count 389 (old) -> 101 (new); whipsaw count (A->B->A within <=3 days) 146 (old) -> 10 (new). Responsiveness check against three known crash windows: new entered high-vol-bear within 2-4 days of old during the 2020 COVID crash and 2022 bear market. The 2018 Q4 window showed old firing once on 2018-10-24 — verified by hand to be a single noisy bear+VIX>=25 day inside an otherwise choppy, non-persistent stretch (one of the 146 old whipsaws) — while new's 2018-12-20 entry lines up with 3 consecutive bear+VIX>=25 days during the real December 2018 selloff; i.e. the gap there is the hysteresis correctly declining to fire on noise, not a responsiveness failure. Also verified window-length independence (the finite-window dwell scan's initial SIDEWAYS seed washes out): SIDEWAYS is also the seed state, so a SIDEWAYS-only sample can't distinguish "seed washed out" from "seed never challenged" — sampled 12 dates restricted to non-SIDEWAYS regimes (spanning all four other regime types) and confirmed the accepted regime is identical whether the trailing lookback is 65, 130, or 260 trading days.

### Out of scope (tracked separately)
- Whether the hand-picked `_REGIME_ADJUSTMENTS` multipliers themselves improve investment outcomes out-of-sample, vs. a flat-weight baseline — this requires a persona-replay harness and is P2-4's job, not P2-3's. Doing it now would also risk circularity (validating multipliers against the same intuition/period that produced them).

### Test status
- Full suite: **2108 passed** (2100 baseline + 8 new), 0 failures.

## [10.16.7] - 2026-06-25

Continued the live-testing sweep for "data isn't showing up in a lot of places" beyond the homepage and committee/report areas already covered in v10.16.5/v10.16.6 — this time across the rest of the dashboard (history, optimizer, portfolio, watchlist, scanner, signals, settings, chat). Found and fixed two concrete bugs (plus a follow-up display-consistency fix caught while verifying the second one), all real "missing/wrong data" defects rather than the async/event-loop class fixed previously.

### Fixed
- **`/history` page's 52-week calendar heatmap silently never rendered**: `loadCalendarData()` and `loadHistoryForDate()` in `dashboard/templates/history.html` called `/api/history?page=1&per_page=365`, but the `/api/history` paginated mode caps `per_page` at 100 and returns HTTP 400 above that — the frontend's `.catch(function(){})` swallowed the error with no visible message, so the calendar card just never appeared. Switched both calls to the endpoint's unpaginated `limit` mode (`/api/history?limit=365`, capped at 500), which the endpoint already supports and which exactly fits the calendar's need for a flat list of recent records; updated the response field from `data.items` to `data.records` to match that mode's shape.
- **Portfolio optimizer (`/optimizer`, `/api/optimize`) computed Sharpe ratio — and the optimal weights themselves — with mismatched units**: `PortfolioOptimizer.optimize()` and `.efficient_frontier()` in `src/augur/optimizer.py` work with *daily* returns (3 months of daily closes), but received `risk_free_rate` as an *annual* rate (e.g. 0.02 for 2%) and subtracted it directly from daily mean returns before dividing by daily volatility — both in the displayed `sharpe_ratio` and, more importantly, in the analytical max-Sharpe weight solution itself (`excess = mean_rets[i] - risk_free_rate`). Since a typical daily mean return (~0.001-0.003) is tiny next to an annual rate (0.02), this made `excess` strongly negative for every asset, skewing the "optimal" weights away from anything resembling a real max-Sharpe portfolio, and produced absurd displayed Sharpe ratios (observed: -1.44 for a portfolio with ~43% annualized return and ~20% annualized volatility, where the correct value is ~+0.18 daily / ~+2.0 annualized-equivalent). Fixed by converting `risk_free_rate` to a daily rate (`risk_free_rate / 252`) before combining it with daily returns/volatility anywhere in `optimize()` and `efficient_frontier()`.
- **`/optimizer` page displayed an annualized return/volatility next to a daily-basis Sharpe ratio**: `/api/optimize` in `dashboard/app.py` already added `expected_return_annual`/`volatility_annual` fields to the response "for display consistency" (per the existing code comment), but never added an annualized Sharpe to match — so `opt-sharpe` rendered the raw daily `sharpe_ratio` next to the two annualized figures, putting all three numbers on inconsistent time bases (e.g. a correct ~0.20 daily Sharpe sitting next to ~72%/~22% annualized return/vol, which still looks just as wrong as the original bug to anyone eyeballing it). Fixed by adding a `sharpe_ratio_annual` field (`sharpe_ratio * sqrt(252)`) alongside the other two `_annual` fields in `dashboard/app.py`, and updating `dashboard/templates/optimizer.html` to prefer it (falling back to a client-side `* sqrt(252)` if absent, matching the existing fallback pattern for the other two fields). The raw `sharpe_ratio` field is untouched (still daily-basis; existing tests unaffected).

### Test status
- Full suite: **2100 passed**, 0 failures (re-run after all three fixes, including the 5 network-dependent tests).
- `tests/test_optimizer.py` pre-existing tests only assert finiteness/type of `sharpe_ratio`, not its exact value, so none needed updating for the corrected numbers.

### Notes
- Found via a direct API sweep (not a structural code audit) of the remaining dashboard pages not yet covered by v10.16.5/v10.16.6: mapped every `fetch(`/`fetchWithTimeout(` call in each page's template to its backend endpoint, then exercised each endpoint against the live dev server with real tickers, looking for error responses, mismatched response shapes, or numerically implausible results. Most endpoints checked out fine; these two were the genuine defects found.
- Did not touch the already-documented GIL convoy-effect limitation in v10.16.6 (committee/deep-report concurrency) — that remains parked per explicit user decision.

## [10.16.6] - 2026-06-24

Found and fixed the same `async def` + blocking-I/O pattern as v10.16.5 in the investment-committee / deep-report code path — the area named directly in the original live-testing report (v10.16.4 only fixed a Kelly-percentage display bug there, not the freezing). **This significantly reduces, but does not fully eliminate, the freeze** — see "Known limitation" below; live concurrency testing after the fix found a second, deeper bottleneck (Python's GIL) that the same fix pattern does not solve.

### Fixed
- **Same `async def` + zero-`await` pattern, found in 8 more handlers**: `analyze_ticker` (`/api/analyze/{ticker}`), `report_ticker` (`/api/report/{ticker}` — the Deep Report endpoint), `api_committee` (`/api/committee`), `api_compare` (`/api/compare`), `api_debate` (`/api/debate`), `compare_personas` (`/api/persona/compare`), `get_persona_opinion` (`/api/persona/{agent_id}/opinion`), and `api_run_watchlist_analysis` (`/api/watchlist/run`) all called `fetch_market_context()` (synchronous yfinance I/O) and/or ran all 18 personas' `analyze()` synchronously, with zero `await` anywhere in their bodies. Converted all 8 to plain `def` so FastAPI/Starlette dispatches them to its worker threadpool instead of running them inline on the event loop.
- **`analyze_ticker`'s fire-and-forget rule dispatch relied on `asyncio.get_event_loop().run_in_executor(...)`**, which only works reliably from the main thread holding a running loop. Now that the handler runs in FastAPI's worker threadpool, that call would silently raise (swallowed by an existing broad `except Exception`), breaking notification dispatch. Replaced with a plain daemon `threading.Thread(...).start()`, which preserves the original fire-and-forget intent without depending on an event loop being present.
- **`ws_analyze` (`/ws/analyze/{ticker}`) and `ws_committee` (`/ws/committee`) cannot be converted to sync `def`** — Starlette requires WebSocket routes to stay `async def`. Instead, wrapped their `fetch_market_context()` calls in `await run_in_threadpool(fetch_market_context, ticker)`, so the blocking yfinance fetch no longer ties up the event loop while a committee/analyze WebSocket session is open. The per-agent `analyze()` loop was left as-is (CPU-only, no I/O, needed in the main coroutine to stream incremental progress over the socket).

### Added
- `tests/test_market_endpoints.py::TestBlockingHandlersAreSync`: extended the existing regression guard with the 8 newly-converted handler names (19 parametrized cases total, up from 11).

### Known limitation (not fixed by this release)
- Live concurrency testing after the `async def` → `def` conversion found that the fix removes the *guaranteed, total* event-loop freeze, but **does not eliminate severe slowdowns for other concurrent requests while a committee session or deep report is generating**. Confirmed empirically: while `/api/committee` (all 18 personas) ran, a concurrently-issued, normally-instant request (`/api/fear-greed`, baseline ~10-20ms) took 3.2-3.6s to return — sometimes longer than the committee request's own duration. Isolated five concurrent fast requests with no committee running at all: max latency 21ms, confirming the threadpool dispatch itself is not the bottleneck.
- Root cause is different from v10.16.5's: persona `analyze()` across 18 personas is CPU-bound, not I/O-bound. Moving CPU-bound work into a worker thread does not achieve real parallelism in CPython — only one thread can hold the GIL and execute bytecode at a time. A thread doing sustained CPU work can starve other threads' requests, a well-known CPython behavior sometimes called the GIL "convoy effect." Fixing this would require either reducing the analysis's own CPU time (profiling/optimizing `analyze()`), or moving it off-thread entirely (e.g. `ProcessPoolExecutor`, or multiple uvicorn worker processes) — both larger changes deferred pending user input, since the latter requires solving cross-process sharing for the in-memory registry/coordinator singletons, caches, and rate-limit counters.
- Net effect of this release: committee/deep-report generation no longer makes the *entire* dashboard server completely unresponsive for the full duration (the original bug); other users/pages will still see multi-second delays during that window.

### Notes
- Found via a follow-up sweep of every `async def` handler in `dashboard/app.py` that calls `fetch_market_context` or runs persona analysis directly, prompted by an advisor review flagging that the v10.16.5 fix only covered GET-style homepage widgets and hadn't checked the POST/WebSocket committee and analyze/report endpoints for the same pattern — which is exactly the code path behind the user's original "投委会" and "Deep Report" complaints. The GIL contention limitation above was itself found by the same kind of live concurrency test that verified v10.16.5, rather than relying on the structural "is it `async def`" test alone.
- Full suite: 2095 passed (excluding 5 network-dependent tests in `test_analyze_api_v12.py`; 2100 with them included), 0 failures.

## [10.16.5] - 2026-06-24

Root-caused and fixed the other two bugs from the same live user testing session: "homepage dashboard widgets won't respond to clicks" and "data not showing up in many places."

### Fixed
- **Event loop blocked by synchronous yfinance calls**: 11 handlers in `dashboard/app.py` (`api_sector_performance`, `api_crypto_overview`, `api_commodities`, `api_treasury_rates`, `api_hot_tickers`, `api_fetch_ticker`, `api_search_tickers`, `api_sparkline`, `api_market_overview`, `api_market_movers`, `api_fear_greed`) were declared `async def` but performed blocking synchronous yfinance/augur.data I/O (several additionally blocked on `future.result(timeout=...)` from a `ThreadPoolExecutor`, which is itself a blocking call). On the single-process uvicorn server (`workers=` is never passed to any of the three `uvicorn.run()` call sites), a blocking call inside any one `async def` handler freezes the entire event loop for every concurrent request being served — including AJAX calls triggered by clicks elsewhere on the page. This is a unified root cause for both "unclickable dashboard" and "missing data" reports: widgets relying on these endpoints stayed stuck on loading skeletons, and while one was mid-fetch, every other in-flight request (including user-triggered ones, and other homepage widgets like sparklines) stalled along with it. Fixed by changing all 11 handlers from `async def` to plain `def`; FastAPI/Starlette automatically dispatches sync path operations to its threadpool, so they no longer run on the event loop thread.
- **`api_sector_performance()` had zero timeout/parallelism protection**: unlike most of the others (which already used `ThreadPoolExecutor` + a 10s per-symbol timeout, or hit a TTL cache), it fetched 11 sector ETFs sequentially with no timeout and no fallback — measured at 9.8s–15s+ per request in isolation (one run timed out completely at the 15s test ceiling). Refactored to the same bounded `ThreadPoolExecutor(max_workers=11)` + `future.result(timeout=10)` pattern, so a single slow/hanging symbol degrades to a 0 entry instead of stalling the whole response.

### Added
- `tests/test_market_endpoints.py::TestBlockingHandlersAreSync`: structural regression test asserting all 11 handlers above are sync `def`, not `async def`, via `inspect.iscoroutinefunction`. Verified it fails when `async def` is reintroduced (manually reverted one handler, confirmed the test catches it, restored).
- `tests/test_market_endpoints.py::TestApiSectorPerformance/TestApiCryptoOverview/TestApiCommodities/TestApiTreasuryRates`: closed a pre-existing coverage gap — these four endpoints had zero test coverage before this fix, which is part of why the bug shipped unnoticed.

### Notes
- Root-caused via real headless-browser testing (Playwright + Chromium, newly installed this session — no browser automation tool was available in the prior session). Used a real browser to load the homepage against an isolated `HOME`-overridden test instance (mirroring the user's actual `daytrade`/`committee` profile config, never touching the real `~/.augur`), confirming 20+ stuck loading-skeleton elements and tracing unresolved `/api/*` requests.
- Confirmed the event-loop-blocking mechanism (not just inferred it) by firing a slow request (`/api/sector-performance`) and a normally-instant one (`/api/sparkline/AAPL`, baseline ~0.003s) concurrently: before the fix, both finished in lockstep at ~12.3s each; after the fix, the fast one returned in ~0.003s–2.5s while the slow one was still in flight at 1.5s–3.6s — fully decoupled.
- Initial pass only converted the 5 worst-offending widget endpoints; a follow-up review caught that `api_sparkline` (fired up to 10x concurrently on the homepage for per-ticker mini-charts), `api_market_overview`, and `api_market_movers` had the identical pattern and were still `async def`, as were the lower-traffic `api_fetch_ticker`, `api_search_tickers`, and `api_fear_greed`. All 6 were folded into this fix so the regression guard covers the whole class of blocking handlers, not a subset.
- Full suite: 2087 passed (excluding 5 network-dependent tests in `test_analyze_api_v12.py`; 2092 with them included), 0 failures.

## [10.16.4] - 2026-06-24

Bug found and fixed during live user testing of the dashboard: the investment committee's suggested position size was displaying as e.g. "1990.0%" instead of "19.9%".

### Fixed
- **`dashboard/app.py`** `api_committee()` (`POST /api/committee`) and `ws_committee()` (`/ws/committee`): both read `consensus.metadata["position_sizing"]["position_pct"]` — which is already a percentage value (e.g. `19.9` meaning 19.9%, computed in `src/augur/registry.py`'s half-Kelly sizing as `round(full_kelly * 0.5 * 100, 1)`) — and then multiplied it by 100 again before putting it in the `kelly_pct` field of the response. The committee page's `committee.html` renders this value directly as `v.kelly_pct.toFixed(1) + '%'`, so users saw nonsensical numbers like 1990.0% instead of 19.9%. Other call sites (`workflow.py`, `cli.py`, `mcp_server.py`, `report.py`) already used the value directly without the extra multiplication, so this was specific to the two dashboard committee endpoints.

### Added
- `tests/test_websocket.py::TestCommitteeWebSocket::test_committee_ws_kelly_pct_matches_position_sizing` and `test_committee_post_kelly_pct_matches_position_sizing`: assert `kelly_pct <= 20.0` (the half-Kelly cap) on both the WebSocket and REST committee paths, to catch any future re-introduction of the double-scaling.

### Notes
- Found via manual live-testing reproduction (curl + a `websockets` Python client against an isolated `HOME`-overridden test instance, not the developer's real `~/.augur` state) after the user reported committee-page and deep-report bugs while testing the app. Investigated but did not reproduce the user's other two reports ("homepage dashboard widgets not clickable", "missing data in many places") — no browser automation tool is available in this environment, and static JS/CSS analysis plus backend API checks (report/committee/workspace/home-widgets endpoints) did not turn up a root cause. Awaiting browser console output / screenshots from the user to investigate further.
- Full suite: 2072 passed (excluding 5 network-dependent tests in `test_analyze_api_v12.py`; 2077 with them included), 0 failures.

## [10.16.3] - 2026-06-24

落地 Agent Peer Review backlog 中的 P2-7：`augur_workflow` 默认步骤跟随终端布局预设，把"定制化"和"agentic"两条主线在执行层打通。

### Added
- **`workspace.LAYOUT_PRESETS[*]["workflow_steps"]`**：四个布局预设各自带一个默认 workflow 步骤组合——`analyst`=`fetch,analyze,consensus`，`trader`/`minimal`=`fetch,consensus`，`committee`=`fetch,analyze,consensus,committee`。
- **`workspace.get_default_workflow_steps()`**：读取当前激活 Profile 的 `layout_preset`，返回对应的默认步骤字符串；无法解析时回退到 `fetch,analyze,consensus`。
- `list_presets()` / `GET /api/workspace/presets` 响应体新增 `workflow_steps` 字段。
- 新增 4 个测试：`parse_steps("")` 跟随 trader 预设、`run_workflow(steps="")` 跟随 committee 预设、`get_default_workflow_steps()` 的预设切换、`list_presets()` 的 `workflow_steps` 字段断言。

### Changed
- `workflow.parse_steps()`：空/留空的 `steps` 不再直接回退到模块级常量 `DEFAULT_STEPS`，而是先查 `workspace.get_default_workflow_steps()`（拿不到工作区时才退回 `DEFAULT_STEPS`）。
- `workflow.run_workflow()` 的 `steps` 参数默认值从硬编码 `"fetch,analyze,consensus"` 改为 `""`（空字符串触发上述预设解析）。
- 三个调用点同步把硬编码默认值改成空字符串，交给 `run_workflow`/`parse_steps` 统一解析：CLI `--steps`（`cli.py`）、MCP 工具 `augur_workflow`（`mcp_server.py` 的 `_run_workflow_tool` 与 `@mcp.tool()` 注册函数）、HTTP `POST /api/workflow` 的 `WorkflowRequest.steps`（`api.py`）。显式传入非空 `steps` 时行为不变。

### Verified (re-checked, not a code change)
- 复核了 `docs/AGENT_PEER_REVIEW_SYNTHESIS.md` Verdict 里关于 P2-3（regime 检测）的风险提示：`regime_weights.py`/`macro_features.py` 目前确实是逐次独立分类 VIX+SPY 阈值，没有任何平滑/滞后机制，也没有历史 `date_str` 回测——这条"不要把共识结果当风险输入"的警告依然成立，不是文档过期误判。

### Notes
- Full suite: **2075 passed**, 0 failed（含需要网络的 5 个测试）。
- 测试隔离修正：`test_parse_steps_defaults`、`test_default_steps_when_empty` 原先依赖"空 steps → 固定默认值"的假设，现在显式隔离 `~/.augur/workspace.yaml` 路径，避免开发机/CI 上真实存在的 workspace 配置影响断言结果。

## [10.16.2] - 2026-06-24

收尾 P1 backlog 剩余的真实缺口（P1-6、P1-7），并纠正一条此前误判为"未完成"的状态（P1-8）。

### Fixed
- **`augur_workflow` 单步失败会拖垮整条流水线**（P1-6 真实缺口）：`analyze`/`consensus`/`committee` 三个步骤此前没有 try/except 保护——任何一步内部异常（比如某个大师的分析逻辑抛错）会直接让整个 `run_workflow()` 抛出，前面已经成功的 `fetch` 结果也拿不到。现在这三步都和 `fetch`/`debate`/`sentiment` 一样有独立的异常捕获，失败的步骤记录 `{"error": ...}` 并继续往后跑。
- **`format_workflow_summary()` 在某步骤失败时会再炸一次**：原来的渲染逻辑假设每个 step 的结果一定是正常结构（比如 `results["consensus"]["signal"]`），如果该 step 实际是 `{"error": ...}`，渲染会因为 `KeyError` 整个崩掉——这是上面那条修复出来后才暴露的连带 bug。现在统一加了 `"error" not in results[...]` 守卫，并新增"Step Errors"小节把失败的步骤列出来，方便排查。
- **`GET /api/workspace` 补上 ETag / 条件请求**（P1-7）：和仪表盘其它几个高频轮询端点（hot-tickers、market-overview、sector-performance）保持一致的模式，配置没变时客户端可以用 `If-None-Match` 换 304，不用每次都拉全量 JSON。

### Corrected (not actually a bug)
- **P1-8**（"Feedback path → `~/.augur/feedback/`"）核实后发现在更早的 v10.15.0 agent #3 共识引擎迭代里就已经实现（`USER_FEEDBACK_DIR` 覆盖优先级，配套测试 `test_user_feedback_dir_overrides_repo`/`test_user_feedback_precedence`），synthesis 文档的状态表没同步更新。本次只是纠正文档状态。

### Notes
- 新增 4 个测试：`run_workflow` 单步失败场景 ×2、ETag 条件请求 ×1，外加上一轮遗留的 1 个。
- P1 backlog 现在只剩 **P1-9**（`dashboard/routes/workspace.py` router 拆分）——这是个纯架构重构、收益主要是代码组织，没有直接的用户可见行为变化，先不动，等你这轮产品体验完、确认没有更紧急的事再排期。

## [10.16.1] - 2026-06-24

收尾 v10.16.0 文档巡检中发现的剩余 P1 项；同时纠正了两条此前误判为"未完成"的状态。

### Added
- **委员会页面读取工作区配置**（P1-4）：`committee.html` 现在在加载时 `fetch('/api/workspace')`，若存在已保存的 `committee_preset`（value/china/macro/growth/all）则自动套用，不再总是要求用户手动点选预设按钮。
- `tests/test_p1_followups_v10_16.py`：4 个回归测试，锁定 manifest/Hermes yaml 版本号与 `augur.__version__` 同步、SKILL.md frontmatter 同步、committee 页面的工作区接线。

### Fixed
- **`scripts/generate_skills.py` 版本漂移**（P1-2）：18 个 `skills/*/manifest.json` + `SKILL.md` 中硬编码的 `9.0.3` / `9.0.0` 改为从 `augur.__version__` 动态读取；`ZH_TOOL_SECTION`/`EN_TOOL_SECTION` 工具说明从仅列 5/13 个工具补全为完整的 13 个。
- **`hermes-agents/*.yaml` 版本漂移**：18 个文件的 `version: "10.10.0"` 同步为当前版本号（无生成脚本，手工同步）。

### Corrected (not actually bugs)
- 上一版 `docs/RELEASE_NOTES.md` 的"接下来还会做什么"里提到的两项实际**已经实现**，文档判断有误，本次予以纠正：
  - `enabled_personas` Settings 页多选 UI 在 v10.14.0/v10.15.0 就已存在（`settings.html` 的 `workspace-persona-enable` checkbox + `collectEnabledPersonas()`）。
  - workspace profile 的 9 个 i18n key 在 zh/en/ja/ko 四语言中均已完整。

### Notes
- Full suite: **2065 passed**, 0 failed.
- P1 backlog 剩余：P1-6（per-step status envelope）、P1-7（ETag）、P1-8（feedback path）、P1-9（router split）——均为内部架构打磨项，详见 `docs/AGENT_PEER_REVIEW_SYNTHESIS.md`。

## [10.16.0] - 2026-06-24

P1-1（Agent Peer Review backlog）：MCP Workspace 工具，闭合"终端定制 ↔ agentic 接入"的最后一块缺口。

### Added
- **`augur_workspace_get` / `augur_workspace_set` / `augur_workspace_profiles`** MCP 工具：agent host（OpenClaw/Hermes/任意 MCP 客户端）现在可以读取并代写用户在 Dashboard 设置的终端布局、enabled_personas、committee_preset，不再是"chat-sidecar"——这是项目自身 peer-review 终审结论里点名的唯一缺口。
- `consensus.meta_model_weight` 配置项（默认 0.5，0 表示完全关闭中位数混合），让 MetaModel 50/50 blend 不再是隐藏的硬编码行为。
- `tests/test_workspace_mcp_v10_16.py`：17 个新测试，含一个用 AST 静态解析 `.mcp.json` ↔ 源码 `@mcp.tool()` 数量一致性的防漂移测试。

### Fixed
- **代码审查（针对近期 workspace/workflow/consensus 批次）**：
  - `registry.py` 超时分支误判：`ThreadPoolExecutor.future.result(timeout=30)` 在 Python 3.9/3.10 抛 `concurrent.futures.TimeoutError`，与内置 `TimeoutError` 不是同一个类，原代码只捕获了内置类，导致"分析超时"提示从未真正触发（仍会被下层 `except Exception` 兜住，不影响功能，只是报错信息不准）。
  - `consensus/macro_features.py` 模块级缓存读写未加锁，与项目自身"线程安全加固"目标不一致；现用 `RLock` 包裹。
- **文档/manifest 漂移**（peer-review 已点名的系统性问题）：`docs/openclaw-setup-guide.md`、`docs/en/openclaw-setup-guide.md`、`docs/hermes-setup-guide.md`、`docs/en/hermes-setup-guide.md` 工具数量从过期的 9/10 个修正为 13 个，并补上缺失的 `augur_workflow`/`augur_workspace_*` 条目。
- **开发依赖缺口**：`pytest`/`pytest-asyncio`/`httpx` 已在 `dev` extra，但 `beautifulsoup4` 缺失导致全新 clone 跑不了 12 个 UX 测试文件；已补全到 `pyproject.toml` 的 `dev` extra。

### Notes
- Full suite: **2060 passed**, 0 failed (`pytest tests/ -q --ignore=tests/test_analyze_api_v12.py`).
- P1 backlog 剩余项（manifest regeneration、profile i18n、committee_preset 接线等）见 `docs/AGENT_PEER_REVIEW_SYNTHESIS.md`，下一 session 继续。

## [10.15.1] - 2026-06-22

50-round QA gatekeeper patch (Agent #5, 10 full-suite rounds).

### Fixed
- **Test isolation**: autouse workspace cache reset in `tests/conftest.py` — fixes e2e dashboard `agent_count` pollution from stale `enabled_personas`.
- **Sentiment integration test**: patch `MetaModel.load` in `test_integration_v8` so sentiment ±0.5 hook is tested without 50/50 meta-model dilution.

### Notes
- Full suite: **2043 passed**, 0 failed (rounds 2–10); see `docs/archive/iterations/agent5-fullsuite-SUMMARY.md`.


### Stress Test Round 2-6 Additions (2026-08-12)

- **Compatibility Badge** (G07): SkillCompatibility + ProviderCompatibility + semver constraint
- **Relative Valuation** (D03): peer P/E/P/B/P/S/EV multiples + percentile ranking
- **Citation Correction Queue** (A04): user-reported citation errors → regression corpus
- **Coverage Health Center** (A05): field-level coverage analysis + stale data detection
- **Earnings Queue Dashboard** (B01/B02): `/earnings` page with readiness indicators
- **Research Inbox Dashboard** (H01): `/inbox` page with priority filtering
- **Cost/Latency Budgeting** (F06): per-step token/cost tracking with model-specific rates
- **Review & Comment** (E06): claim/evidence commenting system
- **Team Audit** (H05): action logging for small-team accountability
- **Promotion Gate** (F07): experimental→default feature promotion with eval criteria
- **MCP Prompts Pack** (G03): earnings-prep, filing-delta, thesis-review, covenant-review
- **Provider Health Dashboard** (G08): per-provider latency/success/coverage tracking
- **Self-hosted Deployment Guide** (H04): Docker/systemd/nginx/backup documentation
- **Saved Research Views** (H03): localStorage-based filter persistence
- **OpenBB Schema Adapter** (G01): field mapping without runtime dependency
- **UI**: mobile hamburger, dark mode complete, error boundary, skeleton loading, valuation page


### Round 7 Additions (2026-08-12, continuous loop)

- **REST API surface**: thesis CRUD, questions, decisions, inbox, alerts, disagreement map, evidence lookup, insider activity, ownership delta, coverage health, provider health
- **Outcome Tracker** (E03): decision win-rate + PnL attribution
- **Batch falsification scan**: auto-check all active theses against latest RunBundles
- **Research pack integrity** (G05): manifest digests + tamper verification
- **Compatibility report CLI** (G07)
- **HTTP cache headers**: immutable static assets, no-store HTML
- **EDGAR cache health**: freshness check + size report
- **Full test suite: 3358 passing, zero failures**

## [10.15.0] - 2026-06-22

Bloomberg 风格终端工作区定制 + Agentic 工作流 MCP + 共识增强模块 + **Agent Peer Review** 集成迭代。

### Added
- **Terminal Workspace** (`src/augur/workspace.py`)：布局预设（analyst/trader/committee/minimal）、默认首页、隐藏导航、Ticker Tape 开关；持久化到 `~/.augur/workspace.yaml`。
- **Multi-profile workspace**：命名配置 CRUD、`/api/workspace/profiles`、export/import bundle。
- **Dashboard API**：`GET/PUT /api/workspace`、`GET /api/workspace/presets`；Settings 页「终端工作区」配置区。
- **Agentic Workflow**：`augur_workflow` MCP 工具 + `src/augur/workflow.py`（fetch → analyze → consensus → committee → debate → sentiment 可组合步骤链）。
- **Consensus 模块** (`src/augur/consensus/`)：industry_matrix、regime_weights、macro_features、probability_calibrator、meta_model、rolling_ic、regime_router、risk_manager。
- **Agent Peer Review synthesis** (`docs/AGENT_PEER_REVIEW_SYNTHESIS.md`)：6 份 peer review 汇总 + P0/P1/P2 backlog + mutual promotion 计划。

### Fixed
- **Persona-aware weights**：`restrict_weights_to_agents()` 将行业/机制权重重归一化到实际参与 agent。
- **Server-side landing**：`GET /` 使用 `resolve_landing_url` 302 跳转，避免 trader 配置下首页 widget 闪烁。
- **Workflow integration**：空 `--agents` 时读取 workspace `enabled_personas`；consensus+committee 步骤去重；输出 `low_participation` 警告。
- **Regime double-count**：`build_consensus_weights` 仅通过 65/35 blend 应用一次 regime overlay。
- **Sidebar precedence**：profile `sidebar_collapsed` 权威覆盖 stale `localStorage`。
- **MCP manifest**：`.mcp.json` 补齐 `augur_workflow`（10 tools）。
- Dashboard/registry 主路径移除 `scanner.*` fallback import；`scanner/` 标记 legacy。

### Notes
- Peer reviews: `docs/reviews/peer-review-*.md` (6/9 submitted).
- Tests: run `tests/test_v10_14*.py tests/test_*v10_15*.py tests/test_workflow_enabled_personas.py`.

## [10.13.0] - 2026-06-09

跨页面 Ticker 导航：Signals / History → Stocks 一键分析。

### Added
- **Signals 页面 ticker 链接**：自选股信号表中，代码列变为可点击链接（橙色下划线），跳转到 `/stocks?ticker=X`，stocks 页面自动触发分析（已有 URL 参数 auto-run 逻辑）。
- **History 页面 ticker 链接**：历史记录表中，代码列同样变为链接，`stopPropagation()` 防止触发展开行。

### Notes
- Tests: **1656 passed**（排除网络测试 test_analyze_api_v12.py）。

## [10.12.0] - 2026-06-09

Scanner + Stocks 一键加入自选股。

### Added
- **Scanner → Watchlist**：扫描结果每行 Ticker 旁新增 `+` 按钮，点击直接调用 `/api/watchlist/add` 加入自选股，成功显示 toast 提示。
- **Stocks → Watchlist**：分析完成后 Header 按钮区出现"+ Watchlist"按钮（默认隐藏），点击将当前 ticker（含 PE/ROE/Price/MarketCap）加入自选股，添加成功后按钮变为"✓ Watchlist"并禁用避免重复。
- i18n: scanner-add-watchlist / scanner-added-watchlist / stocks-add-watchlist / stocks-added-watchlist 等 (zh+en)。

### Notes
- Tests: **1656 passed**（排除网络测试 test_analyze_api_v12.py）。

## [10.11.0] - 2026-06-09

Compare 页因子级雷达修复 + 因子明细展开。

### Fixed
- **`_FACTOR_MAP` / `_catAvg` 作用域 bug**：两个变量定义在 `renderRadarChart` 内部，`renderFactorBreakdown` 无法访问（ReferenceError）——导致因子明细表格静默失效。将 `_FACTOR_MAP`、`_INVERT`、`_catAvg` 提升至模块作用域，因子真实分现在正确渲染。

### Added
- **因子明细展开按钮**：compare 页雷达图下方新增"▶ 展开因子明细"按钮（默认收起），展开后显示按类别（估值/成长/质量/动量/安全）分组的因子分表格，每个值附带彩色 mini 进度条（绿/橙/红）。
- i18n: compare-factor-toggle / compare-factor-collapse (zh+en)。

### Notes
- `metadata.factors` 已存在于所有 18 个 agent 的分析结果中，无需 API 改动。
- Tests: **1656 passed**（排除网络测试 test_analyze_api_v12.py）。

## [10.10.0] - 2026-06-09

18 预生成 Hermes agent YAML + skill manifest 更新。

### Added
- **`hermes-agents/` 目录**：18 个预生成 Hermes Studio agent YAML（每位投资人一个文件），`cp hermes-agents/*.yaml ~/.hermes/agents/` 即可，无需跑任何命令。每个 YAML 包含完整 system prompt、MCP 工具依赖（`augur-mcp`）、语言标注（4 位中国投资人为 zh）。
- **hermes-setup-guide 更新**（中/英）：新增方式二"独立 Agent（预生成 YAML）"，所有方式编号重排（现共 6 种方式）。

### Changed
- **所有 skills/*/manifest.json**（19 个）：`command` 改为 `augur-mcp`，移除 `args: [mcp-server]`，与 v10.9 console script 对齐。

### Notes
- Tests: **1656 passed**（排除网络测试 test_analyze_api_v12.py）。

## [10.9.0] - 2026-06-09

`augur-mcp` 独立 stdio 入口 + Hermes Studio 接入文档。

### Added
- **`augur-mcp` console script**：新增 `augur-mcp` 独立命令，作为 stdio MCP transport 专用入口，供 Hermes Studio / Claude Desktop / mcporter 等桌面 MCP 客户端直接 spawn（无需 `augur mcp-server` 子命令，兼容旧命令）。
- **`src/augur/mcp_entry.py`**：极简 stdio 启动器，`if __name__ == "__main__"` 直接调 `run_server()`。
- **Hermes Studio 接入文档**：hermes-setup-guide.md（中/英）补充 Option A（Hermes Studio / Claude Desktop）配置示例，更新全部示例命令为 `augur-mcp`。

### Notes
- `[project.entry-points."mcp.server"]` PEP 720 discovery 入口保持不变；新加的 `augur-mcp` 是给 stdio spawn 用的第二条路——两条路都通。
- Tests: **1656 passed**（排除网络测试 test_analyze_api_v12.py）。

## [10.8.0] - 2026-06-09

键盘快捷键帮助 Modal。

### Added
- **键盘快捷键 Modal**：按 `?` 键（或侧边栏底部 `?` 按钮）弹出快捷键参考卡，列出所有可用快捷键（`/` / `Ctrl+K` 聚焦、`Ctrl+Enter` 提交、`Esc` 关闭、`1–6` 快速导航、`?` 显示帮助）。点击背景或按 Esc 关闭，四语言 i18n 支持。
- i18n: kbd-modal-title / kbd-focus-ticker / kbd-submit-analysis / kbd-close-panels / kbd-quick-nav / kbd-nav-pages / kbd-show-help / kbd-modal-close / kbd-or (zh+en)。

### Notes
- Tests: **1656 passed**（排除网络测试 test_analyze_api_v12.py）。

## [10.7.0] - 2026-06-09

Stocks 页体验增强：最近分析 chips + URL 状态同步。

### Added
- **最近分析 chips**：stocks 页在"快速选择"下方显示"最近:"一行，展示最近 6 条已分析过的股票代码（localStorage 存储），点击可直接重新分析。每次分析成功后自动更新列表（去重 + 保持最新在前）。
- **URL 状态同步**：分析完成后通过 `history.pushState` 更新浏览器 URL 为 `/stocks?ticker=AAPL`，使当前分析可被浏览器记录/书签/分享；刷新页面会自动重新触发分析。

### Notes
- Tests: **1656 passed**（排除网络测试 test_analyze_api_v12.py）。

## [10.6.0] - 2026-06-09

History 分析日历热力图。

### Added
- **History 日历热力图**：页面顶部新增 GitHub 贡献图风格的 52×7 日历格，按日期展示分析活动；绿色=看多、红色=看空、橙色=中性、灰色=无记录；点击有数据的日格过滤当日记录，"清除日期筛选"按钮恢复全览。
- 日历数据通过独立请求 `/api/history?per_page=365` 拉取最近 365 条，客户端按日期聚合，不影响分页主流程。
- i18n: history-cal-title / history-cal-clear (zh+en)。

### Notes
- Tests: **1656 passed**（排除网络测试 test_analyze_api_v12.py）。

## [10.5.0] - 2026-06-09

Chat 对话导出与清除。

### Added
- **Chat 页 Export MD 按钮**：首条消息发送后显示"⤓ Export MD"按钮，将对话记录（含 Agent 名称/用户问题/Agent 回复）下载为 Markdown 文件，文件名含 Ticker 和日期。
- **Chat 页 Clear 按钮**：清空 DOM 消息和 `_chatHistory` 数组，恢复欢迎语，隐藏 Export/Clear 按钮。
- `_chatHistory` 数组在 `sendMessage()` 中维护；`_showChatActionBtns()` 首消息后显示按钮。

### Notes
- Tests: **1656 passed**（排除网络测试 test_analyze_api_v12.py）。

## [10.4.0] - 2026-06-09

委员会报告导出 + 优化器权重 CSV 导出。

### Added
- **Committee 报告导出**：委员会裁决出来后显示"复制报告"和"导出报告"两个按钮；Markdown 格式含裁决摘要（信号/评分/置信度/Kelly/投票）及各大师意见（关键发现/风险/推理）；支持 clipboard API + 降级。
- **Optimizer 权重 CSV 导出**：最优组合计算后显示"Export CSV"按钮，输出 Ticker/Weight_% / 年化收益率/波动率/Sharpe 等字段。
- `_committeeVerdict`、`_committeeOpinions`、`_committeeTicker` 全局变量存储委员会会话状态；`_buildCommitteeMarkdown()` 统一构建报告内容。
- `_optWeights`、`_optMeta` 全局变量存储优化器计算结果。

### Notes
- Tests: **1656 passed**（排除网络测试 test_analyze_api_v12.py）。

## [10.3.0] - 2026-06-09

导出功能扩展：信号监控 CSV + 辩论记录复制/下载。

### Added
- **Signals 信号监控 CSV 导出**：页面顶部"导出 CSV"按钮，包含 Ticker/PE/ROE/毛利率及分析信号/评分/投票数，UTF-8 BOM 兼容 Excel。
- **Debate 辩论记录导出**：辩论完成后显示"复制记录"和"下载 MD"两个按钮；Markdown 格式含各轮 Agent 评分与推理，支持 clipboard API 及 fallback。
- `_debateData` 全局变量存储最近辩论结果，`_buildDebateMarkdown()` 统一构建 MD 内容。

### Notes
- Tests: **1656 passed**（排除网络测试 test_analyze_api_v12.py）。

## [10.2.0] - 2026-06-09

数据可视化与导出增强：IC 柱状图、回测/扫描器 CSV 导出。

### Added
- **Performance 页 IC 柱状图**：排行榜下方新增 Chart.js 水平柱状图，按 IC 60d 排序展示各 Agent 得分，绿色正 IC / 红色负 IC，主题切换自动重绘。
- **Performance 页 CSV 导出**：排行榜"导出 CSV"按钮，下载包含 Rank/Agent/IC_60d/Accuracy/Signals 的 UTF-8 BOM CSV。
- **Backtest 排行榜 CSV 导出**：IC 排行榜卡片头部"导出 CSV"按钮，文件名含标的+天数+日期，包含全部 IC 字段。
- **Scanner 扫描结果 CSV 导出**：扫描结果区"导出 CSV"按钮，输出 Ticker/Consensus/Score + 各 Agent 得分列。

### Notes
- Tests: **1656 passed**（排除网络测试 test_analyze_api_v12.py）。

## [10.1.0] - 2026-06-09

功能扩展：因子细分、历史搜索、设置外观、持仓/自选导出。

### Added
- **Compare 因子细分表**：雷达图下方展示每个维度的实际因子得分（0-10，颜色编码），按 valuation/growth/quality/momentum/safety 分组，仅当存在真实 metadata.factors 时显示。
- **History 搜索/筛选**：ticker 搜索框（防抖 300ms）+ bullish/neutral/bearish 信号筛选片；后端 `/api/history` 新增 `ticker` 和 `signal` 查询参数，`history.py` 的 `list_history`/`count_history` 支持 ticker_filter + signal_filter。
- **Settings 外观设置区块**：设置页顶部新增语言选择器（4 语言按钮组）和主题选择器（深色/浅色），active 状态橙色边框高亮。
- **Portfolio CSV 导出**：持仓页"导出 CSV"按钮，包含 Ticker/Shares/Avg Cost/Current Price/Market Value/P&L/Buy Date，UTF-8 BOM 兼容 Excel。
- **Watchlist CSV 导出 + 导入**：自选股页导出（ticker 列表 CSV）+ 文件选择导入（支持逗号/换行/分号分隔，自动去重，验证 ticker 格式）。

### Changed
- **Compare `_FACTOR_MAP` 完整覆盖**：新增所有 18 个 persona 的 factor key 映射（duan_yongping/fisher/li_lu/lynch/marks/munger/soros/thiel/zhang_lei/dayu/serenity），`_INVERT` 增加 `supply_chain_bottleneck`。

### Notes
- Tests: **1656 passed**（排除网络测试 test_analyze_api_v12.py）。

## [10.0.0] - 2026-06-09

v10 首发：日语/韩语国际化支持，四语言循环切换（中/英/日/韩），降级链机制。

### Added
- **日语 (ja) i18n**：181 个 key 的完整日语翻译，覆盖导航、委员会、股票分析、回测、对比、历史等全页面。
- **韩语 (ko) i18n**：181 个 key 的完整韩语翻译，与日语覆盖范围一致。
- **四语言循环切换**：语言 toggle 按钮由 zh↔en 双向切换升级为 zh→en→ja→ko→zh 循环；`localStorage` 持久化四种语言选择。
- **浏览器语言自动检测**：`navigator.language` 自动识别 zh/ja/ko/en，首次访问按浏览器偏好设语言。
- **降级链机制**：`t()` 和 `applyLanguage()` 支持 ja/ko → en → zh 三级降级，缺失 key 优雅回落到英文。
- **Agent detail modal（stocks 页）**：点击任意 agent scorecard 弹出详情 modal，展示 key_findings / risks / reasoning；ESC 或点击遮罩关闭。

### Changed
- **i18n.js 架构**：`toggleLanguage()` 改为基于 `_LANG_CYCLE` 数组的循环逻辑；`applyLanguage()` 重构为通过内部 `_getVal()` 函数支持降级；`html[lang]` 属性正确映射到 `zh-CN` / `en` / `ja` / `ko`。
- **测试 fixture 适配**：6 个测试文件的 `i18n_dicts` fixture 更新为仅解析 zh 和 en 块（边界到 `\n    ja:`），避免 ja/ko 覆盖 en 解析结果。

### Notes
- Tests: **1656 passed**（排除网络测试 test_analyze_api_v12.py）。

## [9.1.0] - 2026-06-09

UI 全面升级：CSS token 统一、亮色模式修复、图表交互增强、Toast 升级、空状态统一。

### Added
- **Chart.js 主题联动**：主题切换时触发 `augur:theme-change` 事件，compare 雷达图与 stocks 历史图自动重绘以匹配新主题。
- **Ticker Tape 暂停 UX**：悬停自动暂停（amber overlay 反馈）；点击暂停显示居中 `⏸ 已暂停` badge；修复 hover-pause / click-pause 状态冲突。
- **Stocks 历史走势图交互**：点击数据点弹出摘要（日期/评分/信号）；30天/全部 range 切换；主题切换自动重绘。
- **Toast 通知升级**：4 种类型（✓ success / ⚠ warning / ✗ error / ℹ info）+ 对应颜色左边框 + icon 前缀；多条同时出现时垂直堆叠偏移。
- **空状态 SVG 插图统一**：history / watchlist / scanner 三页 emoji → Bloomberg 终端风格 inline SVG 线稿（时钟 / 剪贴板 / 放大镜）。
- **移动端底部导航收敛到 5 个 tab**：home / stocks / committee / history / settings；激活 tab 底部橙色圆点指示。

### Changed
- **CSS token 统一**：`colors_and_type.css` 成为唯一权威来源；补全所有 legacy alias（`--accent-*` / `--font-data` / `--radius-*` / `--transition-speed` / `--sidebar-width` / `--border-subtle` / `--bg-surface`）；`bloomberg.css` `:root` 和 `html.light` 整块替换为注释。
- **亮色模式完整性**：`ui-enhance.css` ticker-tape-pause 按钮背景改用 `var(--bg-card-hover)`；colors_and_type.css 补充 `--oracle-purple` / `--crystal` 亮色覆写；所有硬编码暗色 overlay 替换为 CSS var。

### Notes
- Tests: **1656 passed**（排除网络测试 test_analyze_api_v12.py）。

## [8.2.3] - 2026-06-07

Chat 数据卡片、UI inline style 清理、Scanner 边界加固、后端线程安全。

### Added
- **Chat 数据卡片**：对话页顶部嵌入实时行情卡片（价格、涨跌幅、Augur 共识信号+评分），60 秒自动刷新；分析结果 localStorage 缓存 10 分钟；任何 fetch 失败均静默隐藏。

### Fixed
- **Scanner 边界加固**：大小写不敏感去重（AAPL+aapl→1条）；单个 ticker 失败不影响整批扫描，失败列表记录在 `response.errors[]`。
- **后端线程安全**：`get_registry()`/`get_coordinator()` 双检锁（double-checked locking）；自定义 persona CRUD 操作包裹 `_singleton_init_lock`；`history.py` 改为 tmp+`os.replace()` 原子写，加 `_write_lock`。

### Changed
- **UI inline style 清理（MEDIUM 优先级）**：
  - `backtest.html`：30+ 处 inline style → `.backtest-form-row`/`.form-error-hint`/banner 类。
  - `create_persona.html`：`.cp-label`/`.required-star` 替代 verbose inline 标签样式。
  - `chat.html`：`.oracle-section-title`/`.oracle-welcome` 替代 inline h3/p 样式。
  - `history.html`：`.ticker-cell` 替代 JS 动态注入的 inline style。

### Notes
- Tests: **1652 passed**（排除网络测试）。

## [8.2.2] - 2026-06-07

全面整合 Loop 400 遗留代码、Optimizer 可视化、UI/UX 修复、Rules→Bot 打通。

### Added
- **Optimizer 有效前沿图**：`/optimizer` 页新增 Chart.js 散点+折线图，展示 Markowitz 有效前沿曲线，金色星标最优组合点，绿色圆点为各资产，蓝色折线为前沿边界。API 新增 `frontier_points`（40条前沿点）、`asset_points`、年化收益/波动率字段。
- **Rules→Bot 打通**：`/api/analyze/{ticker}` 与 `/api/watchlist/run` 现在在每次分析后自动触发 RulesEngine.evaluate()，满足条件即推送通知到 Telegram / Slack / WeChat / Lark（fire-and-forget，不阻塞响应）。

### Fixed
- **UI/UX 对比度**：orange 背景上 `color:#000/#fff` 全部替换为 `var(--bg-void)` / `var(--fg-1)`（WCAG AA 合规）。受影响页面：stocks、scanner、personas、optimizer、settings。
- **CSS 变量化**：debate/compare 硬编码 `rgba` → `var(--amber-wash)`；optimizer 5处 `#34c759/#ff9500/#5ac8fa/#ff3b30` → CSS 变量；index breadth bars `#fff` → `var(--bg-void)`。
- **页面标题统一**：personas.html 内联 `style="font:var(--h1)..."` → `.page-title` / `.page-lead` 标准类。
- **i18n 冲突解决**：合并 stash@{1} 带来的 i18n.js +238行新翻译键；修复 Jinja 模板表达式被当作 i18n literal 键的测试误报。
- **signals.html**：移除重复的 `.signals-header` inline CSS（已由 `layout.css` 的 `.page-header` 覆盖）。

### Changed
- Loop 400 stash 遗留代码（约 34 文件）全部合并进 main，解决 10 个冲突文件。
- compare.html：URL 参数 `?autorun=1` 支持自动触发对比分析。
- scanner.html：新增 `.heatmap-cell.error` 错误状态样式。

### Notes
- Tests: **1657 passed**（v8.2.1 为 1362，新增 295 项测试）。
- 新增 `tests/test_report_export_ux_v1.py`（报告导出 UX 回归套件）。

## [8.2.1] - 2026-06-06

Loop 200 review patch. 200-round multi-agent code review + UX walkthrough on top of v8.2.0.

### Fixed
- **Layout:** Sidebar and main content aligned via CSS Grid (`240px + 1fr`, gap 0); collapsed sidebar uses unified `--sidebar-width` token.
- **Report contrast:** Light-mode parchment + pale text unreadable; added `--report-*` semantic tokens and theme-aware SVG via `reportThemeColor()`.
- **Backend:** Price-series NaN/Inf sanitization, consensus tie → `NEUTRAL`, coverage-confidence normalization, persona YAML bool weights, sample-insufficient report messaging.
- **Auth:** WebSocket `/ws/prices?token=` validation; Dashboard fetch/WebSocket interceptors aligned with `augur.auth`; `GET /api/auth/config` discovery endpoint.

### Changed
- **UX / i18n / a11y:** Global `_t()` export, progress/copy i18n keys, empty-state parity across portfolio/compare/history/debate, 44px touch targets, reduced-motion support, stocks page `data-i18n`, mobile table scroll hints.
- **Pages:** Settings (redundant PUT removed), Scanner (explicit event args), Signals (reordered flow), Backtest (min capital validation), index onboarding/AAPL CTA, partial `data_error` surfacing.

### Notes
- Tests: **1362 passed** (up from ~1177 in v8.2.0).
- Review reports: [`docs/archive/LOOP_200_REPORT.md`](docs/archive/LOOP_200_REPORT.md) (complete) · [`docs/archive/LOOP_400_REPORT.md`](docs/archive/LOOP_400_REPORT.md) (partial — stash recovery pending).
- README screenshots refreshed for v8.2.1 grid layout and report contrast (see `scripts/capture_readme_screenshots.py`).

## [8.2.0] - 2026-06-06

v8.2.0 release. Version bump from 8.1.0 to 8.2.0.

### Added
- AI Chat with 11 personas, Portfolio Optimizer (Markowitz), Master Compare,
  Debate Mode, History, Leaderboard (dashboard pages).
- LearningEngine (IC-based weight auto-tuning), SentimentAnalyzer (social
  sentiment fusion), WebSocket price streaming at `/ws/prices`, RulesEngine
  (DSL alerts with multi-channel notifications).
- HD-2D design system: `ExecCard`, `OracleSays`, `ScorecardGrid` components,
  layout spacing fix (240px gap), adaptive color variables
  (`var(--signal-buy)`, `var(--signal-sell)`), responsive breakpoints
  (768px / 480px), bilingual number/date formatting.
- Persona audit, makefile, pyproject polish, and analyzer/ws prices work
  (rounds 11–12).

### Changed
- Bumped package version from 8.1.0 to 8.2.0 in `src/augur/__init__.py` and `pyproject.toml`.
- Added this `CHANGELOG.md` to document release history.

### Notes
- No breaking changes vs 8.1.0.
- All 1177 existing tests remain green.

## [8.1.0] - 2026-06-06

Round 7 release. Rate limiting, data error UX, agent registry, dashboard a11y,
route validation, branded 404/500, chat docstrings, learning log, rules YAML.
