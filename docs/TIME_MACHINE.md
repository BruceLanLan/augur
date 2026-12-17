# 时光机（v15；A 股、港股技术面半面板 v15.1）

`augur timemachine` 回到过去某一天 D：只用 D 当天已经公开的数据（D 及之前的日线、
D 当天或之前申报的最近一份 10-K），让**今天的** 18 条大师规则和**今天的**共识引擎读一遍，
再把 D 之后 1、3、6、12 个月实际发生了什么摆在旁边。

它回答的是“今天的规则作用于当天可得的数据会怎么看”，**不是** augur 当年说过什么。
单个例子不说明规则有效，所以这里没有胜率、IC 或“命中”判定。

## 用法

```
augur timemachine MSFT --date 2024-12-02
augur timemachine MSFT --date 2024-12-02 --compare 2025-12-01
augur timemachine SPY --date 2025-06-02 --json
augur timemachine 600519.SS --date 2025-06-03 --lang en
augur timemachine AAPL --date 2024-12-02 --benchmark QQQ
augur timemachine AAPL --date 2024-01-02 --compare 2025-01-02 --strip
```

| 参数 | 说明 |
|---|---|
| `--date YYYY-MM-DD` | 回到哪一天。不是交易日时取此前最后一个交易日，输出同时给 `requested_date` 和 `as_of` |
| `--compare YYYY-MM-DD` | 对比日。缺省时对比“今天（时点口径）”：用同一套回放管线读最新一根 K 线，**不是** `augur analyze` 的实时结果 |
| `--benchmark` | 基准，缺省见下文。与 `--strip` 一起用时（v15.1）在价格旁列出该代码同期的拆股调整收盘价（JSON `benchmark`、`benchmark_prices`，取不到时 `benchmark_error`；REST `?benchmark=`），不算超额收益 |
| `--strip` | （v15.0.1）共识随时间：`--date` 当天和之后每月第一个交易日的共识，到 `--compare`（缺省为最新收盘）为止，与 `GET /api/timemachine/{ticker}/strip` 相同；没有可用行情时退出码 3 |
| `--json` | 输出 `augur.timemachine/1` JSON（加 `--strip` 时为 `augur.timemachine.strip/1`） |
| `--lang zh\|en` | 输出语言；也可用 `augur --lang en timemachine ...` 或 `AUGUR_LANG` |

退出码：0 正常（含“不出结论、只给价格和事后表现”的情形）；1 代码或日期不合法、日期在未来（与其他命令的退出码规则一致，见 [NO_DATA.md](NO_DATA.md)）；
3 当天没有行情，或数据源暂时取不到。

MCP 工具：`augur_timemachine(ticker, date, compare="", benchmark="", lang="", structured=False)`，
返回与 CLI 相同的文本，`structured=True` 时返回 JSON。
REST：`GET /api/timemachine/{ticker}?date=&compare=&benchmark=&lang=`，返回 JSON；
参数不合法（含缺少 `date`）时返回 400，限流时返回 429，两个时光机接口（含 `/strip`）的错误体都是
`{"error": <code>, "detail": <说明>}`（`code` 为 `invalid_ticker` / `invalid_date` /
`future_date` / `rate_limited`）。代码接受 `^GSPC` 这类指数符号；指数和加密资产（`BTC-USD`）
走技术面路径（覆盖 `fund_technical`，标签写明“指数”/“加密资产”），公司类大师不适用，不查 SEC。
A 股、港股个股走“技术面半面板”（覆盖 `technical_half_panel`，v15.1），见下文。

Dashboard：页面 `/timemachine`（侧栏“研究”分组），输入代码、日期和可选的对比日；
支持 `/timemachine?ticker=MSFT&date=2024-12-02&compare=2025-12-01` 直接打开。
页面下方的“共识随时间”来自 `GET /api/timemachine/{ticker}/strip?from=&to=`
（`augur.timemachine.strip/1`，点的字段为 `date`、`coverage`、`consensus_signal`、`consensus_score`、`withheld`）：`from` 当天和之后每月第一个交易日的共识（最多 60 个点，超出按月抽稀），
外加拆股调整后的收盘价序列。每个点与单独查询那一天的结果相同（同一套上下文和默认权重）；
市场环境用一次 VIX/SPY 区间下载、按 `fetch_macro_features` 同样的 95 天窗口逐点计算。
只画共识，不标对错，不出现任何汇总命中率。不出结论的标的（没有 10-K 的美股外国发行人等）只显示价格、原因和事后表现。
美国以外的市场（A 股、港股，以及东京、法兰克福等其他非美上市和非美指数）不使用美股 VIX/SPY 市场环境（v15.1），时间条下方写明。

## 输出包括什么

1. D 当天的**实际成交价**（未复权、未做拆股调整）；
2. 覆盖范围标签（见下表）、所用 10-K 的期末日和首次申报日；
3. 共识和 18 位大师的信号、分数；每位大师列出“少看了”哪些字段（当天没有数据、而它的规则会读的字段）；
4. “当天看不到的数据”清单；
5. 事后表现：1、3、6、12 个月的个股收益、基准收益和超额收益，未到期的写“YYYY-MM-DD 后揭晓”；
6. 对比栏：从 D 到对比日，哪些大师的信号变了、分数变了多少；
7. 固定脚注：今天的规则作用于当天可得的数据，不是 augur 当年的输出。

## 覆盖范围

| 代码 | 条件 | 显示 |
|---|---|---|
| `full` | 个股，D 当天已有 10-K | 完整面板 |
| `partial` | 有 10-K，但 pe、市值、ROE、毛利率至少一项算不出 | 照常显示，标出缺哪些字段；读这些字段的大师标“读数不完整” |
| `fund_technical` | ETF / 基金（含 A 股、港股 ETF，如 510300.SS、2800.HK）、指数、加密资产 | 适用的 4 位大师 + 基金共识（不足 3 位不给） |
| `technical_half_panel` | A 股、港股个股（v15.1），如 600519.SS、000001.SZ、0700.HK | 技术面半面板（无时点财报）：4 位技术面大师投票，14 位公司类大师标“弃权：没有时点财报” |
| `withheld_type_unknown` | 港股代码，行情源没有给出品种类型（v15.1；港股 ETF 没有代码规则，无法判断是基金还是公司） | **只**显示价格和事后表现，不显示任何大师读数 |
| `withheld_no_pit_fundamentals` | 美股代码，D 当天没有可核对的 10-K：20-F/40-F 外国发行人、还没有首份 10-K 的新股 | **只**显示价格和事后表现，不显示任何大师读数 |
| `fetch_failed` | SEC 或行情暂时取不到 | 稍后重试，退出码 3 |
| `withheld_no_data` | 取不到 D 当天或之前的行情（代码不存在、D 早于上市） | 退出码 3 |

A 股、港股没有 SEC 申报，不会发任何 SEC 请求。已退市或改名的代码不在支持范围内。

## A 股、港股：技术面半面板（v15.1）

A 股、港股没有像 SEC companyfacts 那样能按申报日查询的免费财报源，所以 v15 只给价格和事后表现。
v15.1 先做诚实的一半：

- **只读 D 当天已知的日线**。arps、dalio、marks、soros 四位只看技术面和行情的大师投票（与加密资产、指数路径相同）；
  其余 14 位公司类大师**弃权**，原因“没有时点财报”。弃权不是中性：JSON 里它们的 `signal` 为 `"abstain"`，
  `score` / `confidence` 为 `null`，`abstain_reason` 为 `no_pit_filings`；CLI、MCP、页面都写“弃权：没有时点财报”。
- 共识只算这 4 位，等权（按各自的数据覆盖度缩放），不用行业分类、不加新闻情绪、不给仓位；适用的少于 3 位时不出结论
  （例如上市不足 200 个交易日，没有 200 日均线，3 位技术面大师因“技术指标不足”弃权）。
- **不取行业分类**：今天的分类不是当时的，dalio 的规则会读它，所以干脆不取；“少看了”一栏如实写 `sector`。
- **不使用市场环境**：线上的市场环境来自美股 VIX 和 SPY。它们 D 当天的收盘晚于上海、香港收盘（用了会是前视），
  也不描述 A 股、港股，所以 A 股、港股（个股、ETF、指数都一样）一律不用；其他非美上市（如 7203.T、SAP.DE）
  和非美指数（如 ^N225）同样不用。`consensus.regime` 为 `null`、
  `regime_not_applied` 为 `true`，文本写“不使用”。在技术面路径上市场环境本来就不影响分数
  （等权；它只进说明文字和仓位，而回放不给仓位），`tests/test_timemachine_cn_hk.py` 用四组不同的市场环境验证分数逐位相同。
- 无前视：测试把 D 之后的日线改成任意值或截掉，读数不变。
- A 股、港股 ETF（510300.SS、2800.HK）和指数（000001.SS）本来就走基金/指数技术面路径（`fund_technical`），v15.1 不改它们的分数，
  只是同样不再使用美股市场环境。
- CLI、MCP、REST、时间条和页面用同一套回放，数字一致（同一测试里逐项核对）。

**固定样例**（日期按事先定好的规则选，不挑：2025 年 6 月第一个交易日，按行情里的第一根 K 线定；
对比日 = D + 12 个月；2026-12-17 实跑，数据来自 yfinance，以后重跑可能因数据源修订略有出入）。
A 股 6 月 2 日端午休市，所以茅台是 6 月 3 日；港股 6 月 2 日照常交易，所以腾讯是 6 月 2 日。

```
augur timemachine 600519.SS --date 2025-06-03 --compare 2026-06-03
augur timemachine 0700.HK --date 2025-06-02 --compare 2026-06-02
```

| 代码 | D | 共识（D） | arps / dalio / marks / soros | 12 个月后共识 | 1m / 3m / 6m / 12m 个股收益 | 基准同期 |
|---|---|---|---|---|---|---|
| 600519.SS | 2025-06-03，收盘 1,509.00 CNY | 中性 5.4（置信度 42%） | 6.2 / 5.7 / 5.3 / 4.6，全部中性 | 中性 5.4，没有大师改信号 | −4.3% / +0.0% / −3.4% / −11.9% | 510300.SS：+3.8% / +17.6% / +20.0% / +31.6% |
| 0700.HK | 2025-06-02，收盘 498.40 HKD | 中性 5.4（置信度 50%） | 6.1 / 6.1 / 4.7 / 4.9，全部中性 | 中性 6.7，dalio、marks 转看多 | +0.6% / +20.5% / +23.8% / −2.2% | 2800.HK：+4.9% / +10.9% / +14.1% / +15.3% |

两例 D 当天都是中性，之后一只大幅跑输、一只先跑赢后跑输。单个例子不说明规则有效，这里只是展示输出长什么样。

## 价格和收益的口径

- **只用收盘价**：盘中（当天交易还没收盘）时，行情源返回的最后一根日线是盘中价，不是收盘价。
  时光机按行情元数据里当前交易时段的收盘时间判断，把这根未完成的日线去掉：“今天”取上一个交易日的收盘，
  请求今天时 `as_of` 是上一个交易日，JSON 顶层 `intraday_excluded` 给出被去掉的日期（否则为 `null`），
  文本输出写明“盘中价不算收盘价”。取不到元数据时保留最后一根日线。
- **展示价**：D 当天的收盘成交价。yfinance 的未复权价已做过拆股调整，时光机再乘回 D 之后的所有拆股比例。
- **估值**：传给 SEC 年报计算的也是这个成交价，所以 pe、pb、市值是 D 当天的口径。
- **技术指标**：用含分红复权的日线计算，再整体缩放到 D 当天的成交价。统一缩放不改变 RSI 和各种比值，
  均线和价格处在同一个口径，不会因为混用复权价和成交价造成假突破。
- **事后收益**：含分红的总收益（复权收盘价）。指数（`^GSPC`、`000001.SS`，作为标的或基准）是价格指数，
  它的收益**不含分红**：JSON 的 `return_basis` / `benchmark_basis` 写明 `price return`，`price_only`
  列出这些代码，CLI 与页面都会注明（v15）。目标日 = D + n 个日历月（月末截断，如 1 月 31 日 + 1 个月 = 2 月底），
  不是交易日时取此前最后一根 K 线；个股和基准用同一组目标日。目标日晚于最新一根 K 线时为 pending，
  只给揭晓日期，不给 0，也不给部分收益。超额收益 = 个股收益 − 基准收益。

基准：美股和美股 ETF 用 SPY；A 股（个股或 ETF，沪深都一样）用 510300.SS（沪深 300 ETF，人民币计价，不做汇率换算）；
港股用 2800.HK（盈富基金，跟踪恒生指数），恒生指数 ^HSI 也用 2800.HK、国企指数 ^HSCE 用 2828.HK（v15.1，此前误用 SPY）；
其他非美上市仍用 SPY（没有定义本地基准，结果表写明基准）；标的本身就是基准时不算超额收益。
这两只 ETF 和 A 股、港股个股的收益都是含分红的总收益：2026-12-17 实测 yfinance 的复权收盘价在分红除息日前后确实调整
（510300.SS、2800.HK、600519.SS、0700.HK、000001.SZ 在 2024-01 的复权价与收盘价之比为 0.82–0.97），
所以 `return_basis` / `benchmark_basis` 都是 `total return`。

## as-of 模式做了什么、没做什么

共识引擎的 `as_of` 模式（`ConsensusEngine.compute(..., as_of=True)`）：

- 只用随包附带的**默认权重**：不用训练过的行业矩阵、全局权重、rolling-IC 和学习权重，
  也不用数据目录里用户自己的相关性矩阵；`AUGUR_FORCE_LEARNED` / `AUGUR_FORCE_RIC` 在这里不起作用；
- 不加新闻情绪，不做实时行业抓取，不给仓位建议，不跑 meta-model；
- 不写学习记录，也不结算旧预测；
- 市场环境（VIX/SPY）按 D 当天取。取不到时按默认处理，输出里 `regime` 为空，文本写“取不到”。
  美国以外的市场不使用（v15.1，见上文），`regime_not_applied` 为 `true`。

时光机本身也不写 history、outcome、records。唯一会落盘的是原有的 SEC EDGAR 读缓存
（`edgar_cache/`），与 `augur analyze` 共用。

## 字段可得性

JSON 的 `field_availability` 给出每个字段在 D 当天的状态：

| 状态 | 含义 | 字段 |
|---|---|---|
| `available` | 严格时点可得 | 价格、涨跌、RSI/MACD/均线/ATR/波动率/随机指标、成交量；10-K 算出的 pe、pb、ROE、毛利率、营业利润率、营收和利润增速、负债率、市值 |
| `approx` | 时点可得，口径与实时分析不同 | SMA200、52 周高低（复权日线、最近 252 根）；年报推导的 FCF、流动比率、营收、市销率、ROA、速动比率（v15；没有存货标签时速动比率记为 missing） |
| `current_profile` | 不是时点数据 | 行业：用**当前**的分类，不是当时的分类 |
| `missing` | 当天没有免费的历史数据，或 10-K 里算不出 | 机构/内部人持股、做空比例、beta、最大回撤、公司简介、ETF 概况；以及算不出的年报字段 |

算不出的年报字段在上下文里仍是 0（改成空值会让多数大师的规则报错），但可得性标为 `missing`，
并出现在相应大师的“少看了”一栏。

## 与实时分析的差异

时光机里的“今天”和 `augur analyze` 不放在同一张表里比较：实时分析会用 yfinance 的 TTM 数据补上
SEC 年报算不出的字段，也有持股比例，两者口径不同。要看今天的实时分析，请用 `augur analyze`。

## JSON（`augur.timemachine/1`）

顶层键：`schema`、`augur_version`、`ticker`、`lang`、`currency`、`asset_type`、`requested_date`、
`as_of`、`intraday_excluded`、`coverage`、`coverage_label`、`missing_key_fields`、`price_traded`、`price_basis`、
`rules_note`、`sec_filing`、`sector`、`industry`、`field_availability`、`consensus`
（`signal`、`score`、`confidence`、`withheld`、`withheld_reason`、`regime`、`regime_not_applied`、`weights_basis`、`industry`）、
`personas`（每位：`name`、`signal`、`score`、`confidence`、`applicable`、`fields_missing`、`reading_incomplete`、
`abstain_reason`、`abstain_text`；弃权的大师 `signal` 为 `"abstain"`（v15.1 起；之前是 `"neutral"` 加 `applicable: false`），
`abstain_reason` 为 `no_pit_filings`（没有时点财报）、`fund` / `crypto`（规则不适用于基金/加密资产）或 `fund_data_missing`（技术指标不足））、
`outcomes`（`benchmark`、`benchmark_unavailable`、`return_basis`、`horizons`；某个期限为 `{"status":"pending","available_on":…}`，行情中断时为 `{"status":"no_data","last_bar":…}`）、`compare`（对比日的同一组字段，外加 `kind`、`flips`、`score_delta`）、
`timing`。比例一律是小数（0.05 = 5%）。不出结论时 `consensus` 为 `null`、`personas` 为空。

## 已知限制

- 时光机按申报日过滤重述值，并对 SEC 年报字段做拆股修正（股本用流通股数，不用含库存股的已发行股数）；这些修正在 v14.5.2
  就已进入回放管线，时光机发布时已包含（见 [SPLIT_ADJUSTED_FUNDAMENTALS.md](SPLIT_ADJUSTED_FUNDAMENTALS.md)）。
  取不到拆股历史时，pe、pb、市值不计算（记为 0，可得性标为 `missing`）。
- 首次查询一只美股公司要先下载 SEC 代码表（拿到 CIK）、再下载 companyfacts，后者要用前者的结果，只能先后进行；
  冷启动时间主要取决于到 sec.gov 的网络。v15.1 把 SEC 年报估值要用的拆股历史改为与 SEC 下载同时取
  （原来在 companyfacts 之后串行，约 1 秒），代码表缓存过期（7 天）后先用旧表、后台刷新（代码不在旧表里时才等新表），
  `augur serve` 启动时在后台预热代码表。
  2026-12-17 交错实测（AAPL、MSFT、NVDA 各 5 次，v15.0.1 与 v15.1 轮流跑，每次全新数据目录，`--date 2024-12-02`，
  整个 CLI 进程的墙钟时间，30 次全部为完整面板）：v15.0.1 中位数 7.5 秒（6.2–12.5），v15.1 中位数 6.5 秒（5.2–10.0）；
  同期 curl 到 sec.gov 代码表 1.9–3.9 秒、companyfacts 3.1–4.4 秒。剩下的时间基本是“代码表 → companyfacts”这两段网络请求，
  网络差时仍会超过 8 秒。同一进程再查其他日期通常 0.5 到 1 秒，日期早于此前查过的所有日期时要重新下载行情，约 2 秒。
  基金（如 SPY，按行情里的品种类型判断）不下载 companyfacts，也不等 SEC 代码表（v15.0.1 起，冷启动 1.9–3.2 秒）；
  A 股、港股不发 SEC 请求，也不取美股市场环境。
- A 股、港股只有技术面半面板：没有时点财报，14 位公司类大师不参与；这不是完整读数，不能和美股的完整面板直接比较。
